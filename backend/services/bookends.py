"""Narrated intro and outro: what the voice says, how long the bookends last, and where their audio sits.

The intro follows an optional cold hook with a short channel welcome and lesson title; the outro
recaps the final teaching point, previews the next lesson, and closes with a concise CTA. Both are
spoken by the episode's voice (with its pronunciation dictionary) and timed by measured words.
Bookend lengths here must match renderer/src/timeline.ts exactly.
"""
import json
import math
import re

FPS = 30
LEAD_FRAMES = 9  # the voice starts 0.3 s in, as the logo pops
INTRO_TAIL, OUTRO_TAIL = .6, 1.0  # a breath after the last word before the next part starts
MIN_SECONDS = {'intro': 3, 'outro': 5}
FLAG = {'intro': 'showIntro', 'outro': 'showOutro'}
DEFAULT_CHANNEL = 'VisualForge AI'
TEMPLATE_LIMIT = 400
PLACEHOLDERS = ('channel', 'topic', 'episode', 'series', 'next')


def frames(style, which, fps=FPS):
    """Frames of the intro or outro: the spoken length when narrated, else the silent card's length."""
    if not (style or {}).get(FLAG[which]):
        return 0
    least = math.ceil(MIN_SECONDS[which] * fps)
    voice = style.get(which)
    if not voice:
        return least
    tail = INTRO_TAIL if which == 'intro' else OUTRO_TAIL
    return max(least, math.ceil((LEAD_FRAMES / FPS + voice['duration'] + tail) * fps))


def seconds(style, which):
    return frames(style, which) / FPS


def estimated_seconds(style, texts):
    """Bookend seconds before the voice is recorded, from the words (about 2.6 words a second)."""
    total = 0.0
    for which in ('intro', 'outro'):
        if style.get(FLAG[which]):
            text = texts.get(which)
            spoken = len(text.split()) / 2.6 if text else 0
            total += max(MIN_SECONDS[which], LEAD_FRAMES / FPS + spoken + (INTRO_TAIL if which == 'intro' else OUTRO_TAIL)) if text else MIN_SECONDS[which]
    return total


def spoken_topic(title):
    """A title as it is said aloud: "What Is Machine Learning? Explained Visually" -> "What Is Machine Learning?"."""
    text = re.sub(r'\s*[\(\[][^)\]]*[\)\]]', '', title or '').strip()
    if '?' in text:
        return text[:text.index('?') + 1].strip()
    text = re.split(r'\s*(?::|\||\s[-–—]\s)\s*', text)[0]
    text = re.sub(r'\s+(?:explained(?: visually| simply)?|for (?:absolute )?beginners|in \d+ minutes|a visual guide|step by step)\b.*$', '', text, flags=re.I)
    return text.strip(' .') or (title or '').strip()


def series_name(name):
    base = re.sub(r'\s+(?:series|playlist|course)$', '', (name or '').strip(), flags=re.I)
    return base or name


def fill(template, values):
    """A spoken template with {placeholders}; a sentence whose placeholder has no value is left out."""
    sentences = re.split(r'(?<=[.!?])\s+', template.strip())
    kept = []
    for sentence in sentences:
        names = re.findall(r'\{(\w+)\}', sentence)
        if any(not values.get(name) for name in names):
            continue
        kept.append(re.sub(r'\{(\w+)\}', lambda m: str(values[m[1]]), sentence))
    return ' '.join(kept).strip()


def intro_line(values):
    topic = values['topic']
    if topic.endswith('?'):
        lesson = f"Today, let's answer one big question: {topic}"
    else:
        lesson = f"Today, we'll make {topic} easy to understand with a clear example."
    return f"Welcome to {values['channel']}. {lesson}"


def opening_plan(workspace, project, title, style):
    """A short hook, consistent channel line, and a source-grounded learning promise."""
    workspace = workspace or {}
    topic = spoken_topic(display_title(workspace, project, title))
    scenes = (project.get('document') or {}).get('scenes') or []
    hook = hook_of(project)
    if not hook:
        question = next((part.strip() for part in re.split(r'(?<=[.!?])\s+', scenes[0].get('narration', ''))
                         if part.strip().endswith('?') and 3 <= len(part.strip()) <= 90
                         and len(part.split()) <= 16), None) if scenes else None
        short_topic = ' '.join(topic.rstrip('.?!').split()[:10])[:65].rstrip()
        line = question or (topic if topic.endswith('?') and len(topic) <= 90 else f'How does {short_topic} work?')
        chosen = next((i for i, scene in enumerate(scenes, 1) if scene.get('visual', {}).get('canvas')), 1)
        hook = {'line': line, 'scene': chosen}
    outcomes = ((project.get('source') or {}).get('seo') or {}).get('learning') or []
    if outcomes:
        from backend.services.seo import learning
        outcomes = learning(outcomes)
    else:
        # Older/local scripts use their own headings, never a guessed curriculum.
        for scene in scenes:
            headline = scene.get('headline', '').strip().rstrip('.!?')
            if not headline or len(headline.split()) > 7 or len(headline) > 70:
                continue
            if re.search(r'\b(intro|introduction|overview|recap|summary|outro|subscribe|conclusion)\b', headline, re.I):
                continue
            if headline.casefold() in {topic.rstrip('.!?').casefold(), *(x.casefold() for x in outcomes)}:
                continue
            outcomes.append(headline)
            if len(outcomes) == 2:
                break
    channel = (workspace.get('channel_name') or DEFAULT_CHANNEL).strip()
    welcome = f'Welcome to {channel}, where we make ideas visible.'
    if outcomes:
        joined = outcomes[0] if len(outcomes) == 1 else ', '.join(outcomes[:-1]) + ', and ' + outcomes[-1]
        clause = all(re.match(r'^(how|why|what|when|where)\b', x, re.I) for x in outcomes)
        promise = f"Today: {topic.rstrip('.?!')}. " + ('You\'ll see ' if clause else 'The learning path: ') + joined + '.'
    else:
        promise = "We'll answer that question with a clear, step-by-step explanation." if topic.endswith('?') else f"Today, we'll build a clear picture of {topic.rstrip('.?!')}, step by step."
    return {'hook': hook, 'welcome': welcome, 'promise': promise, 'outcomes': outcomes[:3]}


def takeaway(project):
    """A short spoken recap from the final lesson scene, with safe fallbacks for older projects."""
    scenes = ((project.get('document') or {}).get('scenes') or [])
    if scenes:
        final = scenes[-1]
        headline = (final.get('headline') or '').strip()
        if headline and headline.casefold() not in {'recap', 'summary', 'key takeaway', 'conclusion'}:
            return headline.rstrip('.!?') + '.'
        narration = (final.get('narration') or '').strip()
        if narration:
            first = re.split(r'(?<=[.!?])\s+', narration, maxsplit=1)[0].strip()
            if len(first.split()) <= 24:
                return first
    return "We broke this idea into clear steps."


def outro_line(values):
    text = f"Quick recap: {values['takeaway']}"
    nxt = values.get('next')
    if nxt:
        text += f" Next time, we'll answer: {nxt}" if nxt.endswith('?') else f" Next time, we'll explore {nxt}."
        ask = "Subscribe so you don't miss it."
    else:
        ask = "Subscribe for more clear visual explainers."
    return text + f" Thanks for watching {values['channel']}. If this helped, like and share the video. {ask}"


def display_title(workspace, project, title):
    """The episode's title as a viewer knows it: the recommended YouTube title, else this episode's
    playlist topic, else the video title (which, for pasted scripts, may only be the first sentence)."""
    seo_titles = ((project.get('source') or {}).get('seo') or {}).get('titles') or []
    if seo_titles:
        return seo_titles[0]
    workspace = workspace or {}
    episodes, topics = workspace.get('episodes') or [], workspace.get('topics') or []
    if workspace.get('kind') == 'series' and project.get('id') in episodes and episodes.index(project['id']) < len(topics):
        return topics[episodes.index(project['id'])]
    return title or project.get('topic') or ''


def texts(workspace, project, title, style):
    """{'intro': text, 'outro': text} for the bookends this video shows, or {} when narration is off."""
    workspace = workspace or {}
    if workspace.get('narrated_bookends') is False:
        return {}
    values = {'channel': (workspace.get('channel_name') or DEFAULT_CHANNEL).strip(),
              'topic': None, 'next': None, 'episode': None, 'series': None}
    if style.get('nextTopic'):
        values['next'] = spoken_topic(style['nextTopic'])
    if workspace.get('kind') == 'series' and project.get('id') in workspace.get('episodes', []):
        values['episode'] = workspace['episodes'].index(project['id']) + 1
        values['series'] = series_name(workspace.get('name'))
    values['topic'] = spoken_topic(display_title(workspace, project, title))
    values['takeaway'] = takeaway(project)
    result = {}
    for which, default in (('intro', intro_line), ('outro', outro_line)):
        if style.get(FLAG[which]) and values['topic']:
            custom = workspace.get(f'{which}_script')
            if which == 'intro' and not custom:
                opening = opening_plan(workspace, project, title, style)
                text = f"{opening['welcome']} {opening['promise']}"
            else:
                text = fill(custom, values) if custom else default(values)
            if text:
                result[which] = text
    check = quiz_of(project, style)
    if check and 'outro' in result:
        # The quick check comes first in the outro: a question, a moment to guess, the answer.
        result['outro'] = f"{check['text']} {result['outro']}"
    cold = (hook_of(project) if workspace.get('intro_script') else opening_plan(workspace, project, title, style)['hook']) if 'intro' in result else None
    if cold and 'intro' in result:
        # Keep the hook as a cold open, then let the branded intro welcome viewers into the lesson.
        result['intro'] = f"{cold['line']} {result['intro']}"
    return result


def quiz_of(project, style):
    """The outro's quick check, when the workspace wants it and the episode defines enough to ask."""
    if not style.get('quiz') or not project.get('document'):
        return None
    from backend.services.quiz import build
    return build(project['document'])


def hook_of(project):
    """The publish block's hook ({'line', 'scene'}), if the script has one."""
    return ((project.get('source') or {}).get('seo') or {}).get('hook')


def validate_template(value, which):
    if value in (None, ''):
        return ''
    if not isinstance(value, str) or len(value) > TEMPLATE_LIMIT or any(ord(c) < 32 and c not in '\n\r' for c in value):
        raise ValueError(f'The {which} script must be at most {TEMPLATE_LIMIT} characters.')
    unknown = set(re.findall(r'\{(\w+)\}', value)) - set(PLACEHOLDERS)
    if unknown:
        raise ValueError(f'Unknown placeholder {{{sorted(unknown)[0]}}} in the {which} script; use ' + ', '.join('{' + p + '}' for p in PLACEHOLDERS))
    return re.sub(r'\s+', ' ', value).strip()


def narrate(jobs, project, data, folder, py):
    """Record the bookend voices (cached like scene narration) and attach them to the video's style."""
    style = data['style']
    find = getattr(jobs.workspaces, 'for_project', None)
    workspace = find(project['id']) if find else None
    context = getattr(jobs, 'bookend_context', lambda p: p)(project)
    title = context.get('bookend_title', data.get('title'))
    lines = texts(workspace, context, title, style)
    if not lines:
        return
    order = [which for which in ('intro', 'outro') if which in lines]
    source, output = folder/'bookend-source.json', folder/'bookend-speech.json'
    from backend.services.script_generator import write_json_atomic
    write_json_atomic(source, {'title': data.get('title') or 'Bookends', 'scenes': [
        {'id': i, 'headline': which.title(), 'body': '', 'narration': lines[which]} for i, which in enumerate(order, 1)]})
    lexicon = folder/'pronunciations.json'
    write_json_atomic(lexicon, jobs.lexicon(project['id']))
    py('audio', 'generate_audio.py', ['--input', source, '--output', output, '--incremental', '--directed',
                                      '--voice', jobs.voice(project['id']), '--lexicon', lexicon])
    spoken = json.loads(output.read_text(encoding='utf-8'))['scenes']
    for which, scene in zip(order, spoken):
        style[which] = {'text': scene['narration'], 'audio': scene['audio'], 'duration': scene['duration'], 'beats': scene['beats']}
    check = quiz_of(context, style)
    if check and 'outro' in style:
        from backend.services.quiz import timed as timed_quiz
        shown = timed_quiz(check, style['outro']['beats'])
        if shown:
            style['outro']['quiz'] = shown
    if 'intro' in style:
        # The intro shows the same title the voice announces.
        style['intro']['title'] = display_title(workspace, context, title)[:120]
        opening = opening_plan(workspace, context, title, style)
        cold = hook_of(context) if (workspace or {}).get('intro_script') else opening['hook']
        if cold:
            style['intro']['hook'] = {'line': cold['line'], 'scene': min(cold['scene'], len(data['scenes']))}
        if not (workspace or {}).get('intro_script'):
            from backend.services.director import sentences
            parts = sentences(opening['hook']['line'] + ' ' + opening['welcome'])
            beats = style['intro']['beats']
            welcome_at = LEAD_FRAMES / FPS + (beats[len(sentences(opening['hook']['line']))]['start'] if len(beats) > len(sentences(opening['hook']['line'])) else 0)
            promise_at = LEAD_FRAMES / FPS + (beats[len(parts)]['start'] if len(beats) > len(parts) else style['intro']['duration'])
            style['intro']['opening'] = {'channel': (workspace or {}).get('channel_name') or DEFAULT_CHANNEL,
                                        'welcomeAt': welcome_at, 'promiseAt': promise_at, 'outcomes': opening['outcomes']}


def hook_end(style):
    """Seconds into the intro when the hook gives way to the welcome (when "Welcome" is spoken), or 0."""
    intro = style.get('intro') or {}
    if not intro.get('hook'):
        return 0.0
    if intro.get('opening'):
        return intro['opening']['welcomeAt']
    for beat in intro['beats']:
        for word in beat.get('words') or []:
            if ''.join(c for c in word['text'] if c.isalpha()).casefold() == 'welcome':
                return LEAD_FRAMES / FPS + word['start']
    return LEAD_FRAMES / FPS + intro['beats'][0]['end']


def pcm(root, style, which, rate=24000):
    """A bookend's whole 16-bit mono track (lead, voice, then silence) at exactly its frame length."""
    import wave
    total = frames(style, which) * rate // FPS
    voice = style.get(which)
    if not voice:
        return b'\0\0' * total
    with wave.open(str(root/'renderer/public'/voice['audio']), 'rb') as source:
        if (source.getnchannels(), source.getsampwidth(), source.getframerate()) != (1, 2, rate):
            raise ValueError('Expected 24 kHz mono narration.')
        samples = source.readframes(source.getnframes())
    lead = b'\0\0' * (LEAD_FRAMES * rate // FPS)
    body = (lead + samples)[:total * 2]
    return body + b'\0\0' * (total - len(body) // 2)


def voices(style, timeline):
    """(start seconds, audio path) of each recorded bookend voice in the finished video."""
    placed = []
    if style.get('intro') and timeline.get('introFrames'):
        placed.append((LEAD_FRAMES / FPS, style['intro']['audio']))
    if style.get('outro') and timeline.get('outroFrames'):
        placed.append(((timeline['outroFrom'] + LEAD_FRAMES) / FPS, style['outro']['audio']))
    return placed
