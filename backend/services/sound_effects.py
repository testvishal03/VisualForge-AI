"""Quiet sound effects timed to what appears on screen: pops, whooshes, stamps and ticks.

The sounds are synthesised here (no sample files, no licences), mixed into one track for the whole
video and kept well under the narration. Each hand-designed element makes its sound when it appears;
the outro's Like, Share and Subscribe buttons pop on their words, and the intro logo pops as it lands.
"""
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from backend.services import bookends

RATE = 24000
FPS = 30
SCENE_END_PADDING = .5
GAIN = .055          # peak level of an effect; narration peaks near 0.7
MIN_GAP = .14        # effects closer than this merge into one
VERSION = 'sfx-v1'

SOUND = {
    'box': 'pop', 'pill': 'pop', 'bubble': 'pop', 'icon': 'pop', 'ring': 'pop', 'bar': 'pop', 'check': 'ding',
    'cross': 'thud', 'stamp': 'stamp', 'arrow': 'whoosh', 'mover': 'whoosh', 'curve': 'whoosh', 'line': 'whoosh',
    'table': 'tick', 'tree': 'pop', 'folds': 'tick', 'network': 'pop', 'counter': 'tick', 'plot': 'whoosh',
    'headline': 'whoosh', 'points': 'tick', 'clusters': 'tick', 'dot': 'pop', 'grid': 'tick',
    'neuron': 'pop', 'descent': 'tick', 'rnn': 'tick', 'attention': 'whoosh', 'denoise': 'whoosh',
}


def _envelope(n, attack, decay):
    t = np.arange(n) / RATE
    return np.minimum(1, t / max(attack, 1e-4)) * np.exp(-t / decay)


def synth(kind):
    """One effect as float samples in -1..1 (deterministic: same sound on every render)."""
    rng = np.random.default_rng(7)
    if kind == 'pop':
        n = int(.09 * RATE); t = np.arange(n) / RATE
        freq = 900 - 500 * t / t[-1]
        return np.sin(2 * math.pi * np.cumsum(freq) / RATE) * _envelope(n, .002, .025)
    if kind == 'ding':
        n = int(.35 * RATE); t = np.arange(n) / RATE
        return (np.sin(2 * math.pi * 1320 * t) + .5 * np.sin(2 * math.pi * 1980 * t)) / 1.5 * _envelope(n, .003, .09)
    if kind == 'thud':
        n = int(.18 * RATE); t = np.arange(n) / RATE
        return np.sin(2 * math.pi * (140 - 60 * t / t[-1]) * t) * _envelope(n, .003, .05)
    if kind == 'stamp':
        n = int(.3 * RATE); t = np.arange(n) / RATE
        body = np.sin(2 * math.pi * (110 - 50 * t / t[-1]) * t) * _envelope(n, .002, .08)
        hit = rng.standard_normal(n) * _envelope(n, .001, .02) * .6
        return np.clip(body + hit, -1, 1)
    if kind == 'whoosh':
        n = int(.32 * RATE)
        noise = rng.standard_normal(n)
        # A sweep of band-passed noise: smoothing that opens up, under a rise-and-fall envelope.
        out, state, t = np.zeros(n), 0.0, np.arange(n) / n
        for i in range(n):
            a = .02 + .25 * t[i]
            state += a * (noise[i] - state)
            out[i] = state
        return out / (np.max(np.abs(out)) or 1) * np.sin(math.pi * t) ** 2
    if kind == 'tick':
        n = int(.04 * RATE); t = np.arange(n) / RATE
        return np.sin(2 * math.pi * 2000 * t) * _envelope(n, .001, .008)
    raise ValueError(kind)


def _word_time(beats, pattern, after=0.0):
    for beat in beats:
        for word in beat.get('words') or []:
            clean = ''.join(c for c in word['text'] if c.isalnum()).casefold()
            if word['start'] >= after and clean == pattern:
                return word['start']
    return None


def events(data):
    """[(seconds, sound)] for the whole video, earliest first."""
    style = data.get('style') or {}
    found = []
    intro = bookends.frames(style, 'intro')
    if intro:
        cold = bookends.hook_end(style)
        if cold:
            found.append((.05, 'whoosh'))  # the cold open sweeps in
        found.append((cold + .05, 'pop'))  # the logo lands
    cursor = intro
    for scene in data['scenes']:
        offset = cursor / FPS
        for element in (scene.get('canvas') or {}).get('elements', []):
            sound = SOUND.get(element['type'])
            if sound and element.get('t') is not None and element['t'] <= scene['duration'] + .5:
                found.append((offset + element['t'], sound))
            if element['type'] == 'tree' and element.get('trace'):
                found.append((offset + element['trace']['t'], 'ding'))
            if element.get('flow'):
                found.append((offset + element['flow']['t'], 'whoosh'))
            if element.get('window'):
                window = element['window']
                found.extend((offset + window['t'] + i * window['step'], 'tick') for i in range(len(window['path'])))
        cursor += math.ceil((scene['duration'] + SCENE_END_PADDING) * FPS)
    outro = style.get('outro')
    if outro and bookends.frames(style, 'outro'):
        lead = (cursor + bookends.LEAD_FRAMES) / FPS
        thanks = _word_time(outro['beats'], 'thanks') or 0
        for word, sound in (('like', 'pop'), ('share', 'pop'), ('subscribe', 'ding')):
            at = _word_time(outro['beats'], word, thanks)
            if at is not None:
                found.append((lead + at, sound))
    found.sort()
    merged = []
    for at, sound in found:
        if not merged or at - merged[-1][0] >= MIN_GAP:
            merged.append((at, sound))
    return merged


def track(data, root: Path):
    """Write the effects track for this video into renderer/public/audio/sfx/ and return its public path, or None."""
    placed = events(data)
    if not placed:
        return None
    key = hashlib.sha256(json.dumps([VERSION, placed], sort_keys=True).encode()).hexdigest()[:20]
    relative = f'audio/sfx/{key}.wav'
    target = root/'renderer/public'/relative
    if target.is_file():
        return relative
    import soundfile as sf
    sounds = {name: synth(name) for name in {s for _, s in placed}}
    length = int((placed[-1][0] + 1) * RATE)
    mix = np.zeros(length)
    for at, sound in placed:
        clip = sounds[sound] * GAIN
        start = int(at * RATE)
        mix[start:start + len(clip)] += clip[:max(0, length - start)]
    target.parent.mkdir(parents=True, exist_ok=True)
    pending = target.with_suffix('.pending.wav')
    sf.write(str(pending), np.clip(mix, -1, 1), RATE, subtype='PCM_16')
    pending.replace(target)
    return relative
