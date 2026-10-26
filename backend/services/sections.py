"""The parts of an episode ("The idea → How it works → Example → Recap"), named for its YouTube chapters.

A script's publish block can name them ("parts": [{"title": "How it works", "from": 3}, ...]).
Otherwise they are worked out from the scenes (see plan). Every part is a run of whole consecutive scenes.
"""
import re

MIN_SCENES = 4          # shorter videos need no map
MAX_PARTS = 6  # the prompt asks for 3-5; one more is accepted rather than failing the whole publish block
TITLE_CHARACTERS = 24
ROLES = [  # checked in order on a scene's headline and first sentence
    ('recap', re.compile(r'\b(?:recap|summary|sum up|in short|to wrap up|key takeaways?)\b', re.I), 'Recap'),
    ('mixups', re.compile(r'\b(?:mistakes?|myths?|confus\w*|wrong|traps?|pitfalls?|misconceptions?|versus|vs)\b', re.I), 'Common mix-ups'),
    ('uses', re.compile(r'\b(?:real[- ]world|in real life|everywhere|used (?:by|in|for)|in practice|apps?|industr\w*|companies)\b', re.I), 'Real-world uses'),
    ('example', re.compile(r'\b(?:example|imagine|picture this|let\'s (?:use|try|take|say)|for instance|walk ?through|step by step|worked)\b', re.I), 'Example'),
]
NAMES = {'opening': 'The big idea'}


def validate(parts, scenes):
    """Clean parts from a publish block: 2 to 5 parts, the first from scene 1, starts increasing."""
    if not isinstance(parts, list) or not 2 <= len(parts) <= MAX_PARTS:
        raise ValueError(f'parts lists 2 to {MAX_PARTS} parts')
    clean = []
    for index, part in enumerate(parts, 1):
        if not isinstance(part, dict) or set(part) != {'title', 'from'} or not isinstance(part['title'], str) or type(part['from']) is not int:
            raise ValueError(f'part {index} is {{"title": "How it works", "from": 3}}')
        title = re.sub(r'\s+', ' ', part['title']).strip()
        if not 1 <= len(title) <= TITLE_CHARACTERS:
            raise ValueError(f'part {index}: title must be 1 to {TITLE_CHARACTERS} characters')
        clean.append({'title': title, 'from': part['from']})
    starts = [p['from'] for p in clean]
    if starts[0] != 1 or starts != sorted(set(starts)) or scenes is not None and starts[-1] > scenes:
        raise ValueError('parts must start at scene 1 and each start at a later scene')
    return clean


def role(scene, number, total):
    from backend.services.director import sentences
    first = (sentences(scene.get('narration') or '') or [''])[0]
    text = f"{scene.get('headline') or ''} {first}"
    for name, pattern, _ in ROLES:
        if pattern.search(text) and (name != 'recap' or number >= total - 1):
            return name
    return 'opening' if number == 1 else 'explain'


def _title(term):
    words = term if term.isupper() else term[:1].upper() + term[1:]
    return words[:TITLE_CHARACTERS]


def plan(scenes, topic=''):
    """[{title, from, to}] (scene numbers, inclusive) worked out from the scenes, or [] when too short.

    The opening is the first scene (two in longer videos) and the recap runs from the recap scene to
    the end (the next-episode teaser included). The scenes between are split into two or three
    parts of similar length, each named after the first new technical term it teaches, or
    "Example" when its scenes are mostly examples."""
    from backend.services.clarity import mentions
    from backend.services.director import sentences
    total = len(scenes)
    if total < MIN_SCENES:
        return []
    roles = [role(s, n, total) for n, s in enumerate(scenes, 1)]
    opening = 2 if total >= 8 else 1
    recap = next((n for n in range(max(opening + 1, total - 2), total + 1) if roles[n - 1] == 'recap'), None)
    end = (recap - 1) if recap else total
    middle = list(range(opening + 1, end + 1))
    count = 0 if not middle else 1 if len(middle) < 4 else 2 if len(middle) < 10 else 3
    # Balanced by narration length, so parts take similar time on screen.
    sizes = [max(1, len((scenes[n - 1].get('narration') or '').split())) for n in middle]
    chunks, start = [], 0
    for k in range(1, count + 1):
        target = sum(sizes) * k / count
        stop = start + 1
        while stop < len(middle) - (count - k) and sum(sizes[:stop]) < target:
            stop += 1
        chunks.append(middle[start:stop if k < count else len(middle)])
        start = stop
    # Terms the episode defines, by the scene that defines them (quotes, callbacks and teasers excluded).
    from backend.services.clarity import review
    split = [sentences(s.get('narration') or '') for s in scenes]
    defined = review(split, topic)[1]['definitions']
    defined_in = {term: next(n for n, parts in enumerate(split, 1) if sentence in parts) for term, sentence in defined.items()}
    about = set(mentions(topic or ''))
    generic = iter(['How it works', 'Going deeper', 'Putting it together'])
    parts = [{'title': NAMES['opening'], 'from': 1, 'to': opening}]
    for chunk in chunks:
        if not chunk:
            continue
        kinds = [roles[n - 1] for n in chunk]
        taught = sorted((n, t) for t, n in defined_in.items() if n in chunk and t not in about)
        title = 'Example' if kinds.count('example') * 2 > len(kinds) else _title(taught[0][1]) if taught else None
        if not title or any(p['title'].casefold() == title.casefold() for p in parts):
            title = next(generic, f'Part {len(parts) + 1}')
        parts.append({'title': title, 'from': chunk[0], 'to': chunk[-1]})
    if recap:
        parts.append({'title': 'Recap', 'from': recap, 'to': total})
    else:
        parts[-1]['to'] = total
    return parts if len(parts) >= 2 else []


def for_document(document, seo=None):
    """The episode's parts: the script's own when given, else worked out; [] for no section bar."""
    scenes = document.get('scenes') or []
    given = (seo or {}).get('parts')
    if given and given[-1]['from'] <= len(scenes):
        return [{'title': p['title'], 'from': p['from'], 'to': (given[i + 1]['from'] - 1 if i + 1 < len(given) else len(scenes))}
                for i, p in enumerate(given)]
    return plan(scenes, document.get('topic') or document.get('title') or '')
