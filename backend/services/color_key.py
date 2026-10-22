"""One colour per idea across a series, and a small key that says what each colour means.

A hand-designed visual colours its boxes by meaning, but a writer (or Claude) can paint "Training
data" cyan in one episode and pink in the next. Viewers then have to decode every scene again. The
series palette is learned from what earlier episodes drew: the first colour an idea (a label such as
"Model" or a technical term inside it) was given stays its colour, in later scenes and later
episodes. Only identity colours are swapped: green and red mark right and wrong, and muted, white
and line are neutral, so those always stay as written.
"""
import copy
import re

IDENTITY = {'yellow', 'cyan', 'pink', 'purple', 'orange'}
# Elements that stand for a thing; arrows, text and stamps carry colours for other reasons.
THINGS = {'box', 'pill', 'ring', 'bar'}
# What each colour means, as the visual prompt teaches it; series can name the roles in their own words.
ROLES = {'yellow': 'The model / main idea', 'cyan': 'Input / data', 'pink': 'Output', 'green': 'Correct / good', 'red': 'Error / risk'}
SERIES_ROLES = {
    'machine-learning': {'yellow': 'The model', 'cyan': 'Data / features', 'pink': 'Prediction', 'green': 'Correct', 'red': 'Error'},
    'deep-learning': {'yellow': 'The network', 'cyan': 'Input', 'pink': 'Output', 'green': 'Correct', 'red': 'Error / loss'},
    'generative-ai': {'yellow': 'The AI model', 'cyan': 'Your input', 'pink': 'Its output', 'green': 'Safe / correct', 'red': 'Risk'},
}
KEY_SECONDS = 6  # how long the key stays after its newest colour appears


def concept(label):
    """The idea a label names, comparable across scenes: a technical term inside it, else its words."""
    if not isinstance(label, str):
        return None
    from backend.services.clarity import mentions
    terms = [t for t in mentions(label) if not t.isupper() or len(t) > 1]
    if terms:
        return terms[0].casefold()
    words = [w for w in re.findall(r'[a-z0-9]+', label.casefold()) if w not in {'a', 'an', 'the', 'your', 'our', 'my'}]
    if not 1 <= len(words) <= 3:
        return None
    words[-1] = re.sub(r'(?<=[a-z]{3})s$', '', words[-1])  # "Models" and "Model" are one idea
    return ' '.join(words)


def _things(canvas):
    elements = (canvas or {}).get('elements') if isinstance(canvas, dict) else None
    for index, element in enumerate(elements if isinstance(elements, list) else []):
        if isinstance(element, dict) and element.get('type') in THINGS and element.get('color') in IDENTITY:
            idea = concept(element.get('text'))
            if idea:
                yield index, idea, element['color']


def _topic(document):
    """The ideas an episode is about: its topic or title, and each technical term inside them."""
    from backend.services.clarity import mentions
    names = [document.get('topic'), document.get('title')]
    return {concept(n) for n in names} | {t.casefold() for n in names if isinstance(n, str) for t in mentions(n)} - {None}


def counts(documents):
    """Idea -> {colour: times drawn} across these documents, colours in the order first used."""
    found = {}
    for document in documents:
        topic = _topic(document or {})  # an episode's own topic is its main idea, drawn as such
        for scene in (document or {}).get('scenes') or []:
            for _, idea, color in _things(scene.get('visual', {}).get('canvas')):
                if idea in topic:
                    continue
                found.setdefault(idea, {})
                found[idea][color] = found[idea].get(color, 0) + 1
    return found


def palette(found):
    """Idea -> its series colour: drawn that way at least twice and in most of its appearances.
    One stray drawing is not a convention, so thinner evidence leaves the writer's colour alone."""
    chosen = {}
    for idea, colors in found.items():
        best = max(colors, key=colors.get)
        if colors[best] >= 2 and colors[best] * 2 > sum(colors.values()):
            chosen[idea] = best
    return chosen


def harmonize(document, series=None):
    """Per scene uid, the element colours to change ({index: colour}), and a note for each change.

    The episode's own topic is its main idea and keeps the colour it is drawn in here."""
    topic = _topic(document)
    # idea -> (colour, the scene that set it, or None for the series' earlier episodes)
    chosen, changes, notes = {k: (v, None) for k, v in (series or {}).items() if k not in topic}, {}, []
    for number, scene in enumerate(document.get('scenes') or [], 1):
        for index, idea, color in _things(scene.get('visual', {}).get('canvas')):
            if idea in topic:
                continue
            if idea not in chosen:
                chosen[idea] = (color, number)
            elif chosen[idea][0] != color:
                wanted, origin = chosen[idea]
                changes.setdefault(scene['uid'], {})[index] = wanted
                label = scene['visual']['canvas']['elements'][index]['text']
                where = 'in earlier episodes of this series' if origin is None else f'in scene {origin}'
                notes.append({'scene': number, 'message': f'"{label}" is drawn {wanted}, as {where} (was {color}).'})
    return changes, notes


def apply(canvas, changes):
    """A copy of a canvas with its colours made consistent."""
    if not changes:
        return canvas
    canvas = copy.deepcopy(canvas)
    for index, color in changes.items():
        canvas['elements'][index]['color'] = color
    return canvas


def first_colors(document, changes):
    """Per scene uid, the meaningful colours that scene shows for the first time in the episode, with the
    index of the first element drawn in each: where the colour key introduces them."""
    seen, firsts = set(), {}
    for scene in document.get('scenes') or []:
        canvas = apply(scene.get('visual', {}).get('canvas'), changes.get(scene['uid']))
        for index, element in enumerate((canvas or {}).get('elements') or []):
            color = element.get('color')
            if element.get('type') in THINGS and color in ROLES and color not in seen:
                seen.add(color)
                firsts.setdefault(scene['uid'], []).append((color, index))
    return firsts


def key(timed_canvas, entries, series_style=None):
    """The colour key entries for one timed scene: [{color, label, t, until}], each shown from the
    moment its first element appears until KEY_SECONDS after the scene's newest entry."""
    roles = SERIES_ROLES.get(series_style or '', ROLES)
    rows = [{'color': color, 'label': roles.get(color, ROLES[color]), 't': timed_canvas['elements'][index]['t']} for color, index in entries]
    until = max((r['t'] for r in rows), default=0) + KEY_SECONDS
    return [{**r, 'until': round(until, 3)} for r in rows]


_PALETTES = {}


def series_palette(store, workspace, project_id=None):
    """The palette of a series' episodes before this project (all of them for a new script)."""
    episodes = (workspace or {}).get('episodes') or []
    if workspace and workspace.get('kind') != 'series':
        return {}
    earlier = episodes[:episodes.index(project_id)] if project_id in episodes else episodes
    documents = []
    for pid in earlier:
        try:
            project = store.load(pid)
        except (OSError, ValueError):
            continue
        key = (pid, project.get('revision'))
        if key not in _PALETTES:
            _PALETTES[key] = counts([project.get('document')])
        documents.append(_PALETTES[key])
    total = {}
    for found in documents:
        for idea, colors in found.items():
            for color, times in colors.items():
                total.setdefault(idea, {})
                total[idea][color] = total[idea].get(color, 0) + times
    return palette(total)
