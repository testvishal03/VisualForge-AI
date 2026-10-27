"""Where a hand-designed visual itself could confuse: too much on screen, too fast, unexplained or unreadable.

The narration checks (clarity.py) look at what is said; these look at what is shown, using the
validated visual block of one scene and its sentences:
- more than MAX_ON_SCREEN items on screen at once: viewers do not know where to look;
- several items appearing within one second: the eye cannot follow them all;
- a label the narration never mentions: it pulls attention away from what is being said;
- a label too long to read in a glance, or small text full of words (most viewers watch on a phone).
"""
import re

# What a viewer reads as a separate thing on screen. Headlines, lines, arrows and movers connect or frame;
# ticks, crosses, icons and stamps mark other things and are seen as part of them.
THINGS = {'box', 'pill', 'ring', 'bar', 'text', 'bubble', 'counter', 'table',
          'plot', 'network', 'tree', 'grid', 'neuron', 'compare', 'clusters', 'folds', 'descent', 'rnn', 'attention', 'denoise'}
LABELLED = {'box': 'text', 'pill': 'text', 'ring': 'text', 'bar': 'text', 'text': 'text'}
MAX_ON_SCREEN = 9
BURST, BURST_SECONDS = 4, 1.0     # 4 items within one second of each other
LONG_LABEL_WORDS, LONG_LABEL_CHARS = 6, 42
SMALL_TEXT_WORDS = 10
STOP = set('a an the of to in on for and or with by is are be it its this that from as at your you we our not no yes'.split())


def _words(text):
    return [w for w in re.findall(r"[a-z0-9]+", (text or '').lower())]


def _stem(word):
    return re.sub(r'(?:ing|ed|es|s)$', '', word) if len(word) > 4 else word


def _visible(row, sentence):
    """True while the item is on screen during this sentence (cue sentences, ignoring delays)."""
    out = row.get('out')
    return row['at'] <= sentence and (out is None or out['at'] > sentence)


def issues(spec, sentences, number):
    """Visual findings for one validated scene visual (validate() output) and its narration sentences."""
    rows = [r for r in (spec or {}).get('elements') or [] if isinstance(r, dict)]
    found = []

    def add(level, message, excerpt=None):
        row = {'level': level, 'message': 'Visual: ' + message, 'scene': number}
        if excerpt:
            row['excerpt'] = excerpt if len(excerpt) <= 90 else excerpt[:87].rstrip() + '...'
        found.append(row)

    # Unlabelled shapes (a 5 x 5 grid of plain bars) read as one picture; labels and whole diagrams are things.
    # A row of three or more short pills at one height is a sentence split into tokens (or a list of tags):
    # the eye reads it as one picture, built up on purpose, and its words are examples, not labels.
    lines = {}
    for r in rows:
        if r.get('type') == 'pill' and isinstance(r.get('y'), (int, float)) and len(_words(r.get('text'))) <= 2:
            lines.setdefault(round(r['y'] / 20), []).append(r)
    in_row = {id(r) for line in lines.values() if len(line) >= 3 for r in line}
    things = [r for r in rows if r.get('type') in THINGS and id(r) not in in_row
              and (r.get('type') not in LABELLED or str(r.get('text') or '').strip())]
    things += [line[0] for line in lines.values() if len(line) >= 3]  # each row counts once, from its first pill
    busiest = max(range(len(sentences) or 1), key=lambda s: sum(_visible(r, s) for r in things))
    crowd = sum(_visible(r, busiest) for r in things)
    if crowd > MAX_ON_SCREEN:
        add('warning', f'{crowd} items are on screen at once. Viewers do not know where to look: remove some, or take earlier '
                       'ones away ("out") before new ones appear.', sentences[busiest] if busiest < len(sentences) else None)
    # Items cued by delay inside one sentence (a "word" cue lands on the spoken word, so it is paced already).
    for sentence in range(len(sentences) or 1):
        times = sorted(r.get('delay', 0) for r in things if r['at'] == sentence and not r.get('word'))
        for i in range(len(times) - BURST + 1):
            if times[i + BURST - 1] - times[i] < BURST_SECONDS:
                add('info', f'{BURST} or more items appear within one second. Spread them out (a "delay" of 0.6 s or more '
                            'between them, or a "word" cue) so the eye can follow.', sentences[sentence] if sentence < len(sentences) else None)
                break
    spoken = {_stem(w) for w in _words(' '.join(sentences))}
    unsaid, long_labels = [], []
    for row in rows:
        if id(row) in in_row:
            continue
        label = row.get(LABELLED.get(row.get('type'), ''))
        if not isinstance(label, str) or not label.strip():
            continue
        words = _words(label)
        key = [w for w in words if w not in STOP and not w.isdigit() and len(w) > 2]
        # Example data ("3 bedrooms", "Area: Lakeside") belongs to a worked example; titles frame the scene.
        data = re.search(r'\d|:', label) or row.get('type') == 'text' and row.get('size') == 'title'
        if not data and row.get('type') in ('box', 'pill') and key and not any(_stem(w) in spoken for w in key):
            unsaid.append(label)
        if len(words) > LONG_LABEL_WORDS or len(label) > LONG_LABEL_CHARS:
            long_labels.append(label)
        if row.get('type') == 'text' and row.get('size') == 'small' and len(words) > SMALL_TEXT_WORDS:
            long_labels.append(label)
    if len(set(unsaid)) >= 2:  # one summarising label is fine; several unexplained ones compete with the voice
        listed = ', '.join(f'"{l}"' for l in unsaid[:3])
        add('info', f'On screen but never said: {listed}. A label the narration never mentions pulls attention away; '
                    'use the narration\'s words, or remove it.')
    if long_labels:
        listed = ', '.join(f'"{l}"' for l in long_labels[:2])
        add('info', f'Too long to read in a glance: {listed}. Keep labels to 1-5 words (most viewers watch on a phone).')
    return found
