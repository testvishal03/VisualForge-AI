"""Subtitles (SRT) from the measured word timing of the finished video.

Every spoken word already has a start and end time, so cues follow the voice exactly: the intro
line, each scene's narration and the outro line, placed where the renderer's timeline puts them.
Cues hold at most two lines of 42 characters and about six seconds, and break at sentence ends,
which is what YouTube and most players display best.
"""
import math

from backend.services import bookends
from backend.utils.word_timing import estimate_words

FPS = 30
SCENE_END_PADDING = .5  # renderer/src/timeline.ts SCENE_END_PADDING_SECONDS
LINE, MAX_SECONDS, MIN_SECONDS = 42, 6.0, .8


def _beat_words(beat):
    """A beat's words in seconds from the start of its audio (estimated when timing was not measured)."""
    return beat.get('words') or estimate_words(beat['text'], beat['start'], beat['end'])


def spoken_words(data):
    """[(start, end, word)] for everything said in the video, in video seconds."""
    style = data.get('style') or {}
    rows = []

    def add(offset, beats):
        for beat in beats:
            rows.extend((offset + w['start'], offset + w['end'], w['text']) for w in _beat_words(beat))

    intro = bookends.frames(style, 'intro')
    if style.get('intro') and intro:
        add(bookends.LEAD_FRAMES / FPS, style['intro']['beats'])
        # Subtitles keep the hook line: unlike the on-screen captions, a viewer with sound off needs it.
    cursor = intro
    for scene in data['scenes']:
        beats = scene.get('beats') or [{'text': scene['narration'], 'start': 0, 'end': scene['duration']}]
        add(cursor / FPS, beats)
        cursor += math.ceil((scene['duration'] + SCENE_END_PADDING) * FPS)
    if style.get('outro') and bookends.frames(style, 'outro'):
        add((cursor + bookends.LEAD_FRAMES) / FPS, style['outro']['beats'])
    return rows


def _lines(words):
    """Split a cue into at most two balanced lines."""
    text = ' '.join(words)
    if len(text) <= LINE:
        return text
    best = min(range(1, len(words)), key=lambda i: abs(len(' '.join(words[:i])) - len(' '.join(words[i:]))))
    return ' '.join(words[:best]) + '\n' + ' '.join(words[best:])


def cues(data):
    """[(start, end, text)] subtitle cues."""
    result, current = [], []
    words = spoken_words(data)
    for i, (start, end, word) in enumerate(words):
        if current:
            text = ' '.join(w for _, _, w in current + [(start, end, word)])
            too_long = len(text) > 2 * LINE or end - current[0][0] > MAX_SECONDS
            sentence_done = current[-1][2].rstrip('"\'”’)').endswith(('.', '?', '!')) and current[-1][1] - current[0][0] >= MIN_SECONDS
            paused = start - current[-1][1] > .6
            if too_long and not (sentence_done or paused):
                # Break after the last comma when there is one, so no stub of a sentence is left alone.
                comma = max((j for j in range(1, len(current)) if current[j - 1][2].endswith((',', ';', ':'))), default=None)
                comma = comma or (len(current) // 2 if len(current) >= 6 else None)  # else split a long sentence evenly
                if comma:
                    result.append(current[:comma])
                    current = current[comma:]
                    continue_text = ' '.join(w for _, _, w in current + [(start, end, word)])
                    if len(continue_text) <= 2 * LINE and end - current[0][0] <= MAX_SECONDS:
                        current.append((start, end, word))
                        continue
                result.append(current)
                current = []
            elif sentence_done or paused:
                result.append(current)
                current = []
        current.append((start, end, word))
    if current:
        result.append(current)
    out = []
    for group in result:
        start, end = group[0][0], group[-1][1]
        out.append([start, max(end, start + MIN_SECONDS), _lines([w for _, _, w in group])])
    # A cue never runs into the next one.
    for this, following in zip(out, out[1:]):
        this[1] = min(this[1], following[0] - .001)
    return [tuple(c) for c in out]


def stamp(seconds):
    ms = max(0, round(seconds * 1000))
    return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'


def srt(data):
    return ''.join(f'{i}\n{stamp(a)} --> {stamp(b)}\n{text}\n\n' for i, (a, b, text) in enumerate(cues(data), 1))
