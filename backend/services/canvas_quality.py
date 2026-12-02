"""Editorial review of authored canvas animation; findings never rewrite or block a script."""
import re

PROCESS = re.compile(
    r'\b(?:split\w*|convert\w*|transform\w*|retriev\w*|search\w*|'
    r'passes?|passing|flows?|flowing|moves?|moving|travels?|traveling|travelling|'
    r'fills?|filling|removes?|removing|updates?|updating)\b', re.I)


def demonstrates_change(row):
    """Distinguish actual operations from entry effects, typing, a static dot, or camera motion."""
    kind = row.get('type')
    move = row.get('moveTo') or {}
    if move and any(move.get(axis, row.get(axis)) != row.get(axis) for axis in ('x', 'y')):
        return True
    if kind == 'mover':
        return row.get('from') != row.get('to')
    if kind == 'dot':
        return len({tuple(p) for p in row.get('path', [])}) > 1
    if kind == 'curve':
        return bool(row.get('start')) and row.get('start') != row.get('data')
    if kind in {'clusters', 'descent', 'neuron', 'rnn', 'attention', 'denoise', 'folds'}:
        return True
    return bool(kind == 'network' and row.get('flow') or
                kind == 'tree' and row.get('trace') or
                kind == 'grid' and (row.get('window') or row.get('reveal')))


def composition(spec):
    """A label-independent arrangement, so identical diagrams can be compared across scenes."""
    return tuple(sorted((row['type'], *(round(row.get(k, 0) / 80) for k in ('x', 'y', 'w', 'h')))
                        for row in spec.get('elements', [])
                        if row['type'] in {'box', 'bubble', 'pill', 'plot', 'table', 'compare', 'grid', 'network'}))


def issues(spec, sentences, number, previous=()):
    """Warnings for a validated, untimed canvas; `previous` contains consecutive canvas specs."""
    rows = spec.get('elements', [])
    narration = ' '.join(sentences)
    seconds = len(narration.split()) / 135 * 60
    operation = any(demonstrates_change(row) for row in rows)
    found = []

    def add(code, message):
        found.append({'scene': number, 'code': code, 'severity': 'warning', 'message': message})

    if seconds >= 15 and PROCESS.search(narration) and not operation:
        add('canvas_static_process',
            'The narration describes a process, but this canvas only reveals or highlights its objects. '
            'Show the named action with a moving packet, object transformation, or computed demonstration '
            'on its spoken sentence. Camera motion and typing alone do not demonstrate the process.')
    signature = composition(spec)
    if (not operation and sum(row['type'] == 'box' for row in rows) >= 3 and
            not any(row['type'] == 'compare' for row in rows) and len(previous) >= 2 and
            all(composition(prior) == signature and not any(demonstrates_change(r) for r in prior.get('elements', []))
                for prior in previous[-2:])):
        add('canvas_repeated_composition',
            'Three consecutive canvases repeat the same static arrangement. Continue the example with '
            'a visible operation, or choose a diagram that better demonstrates this teaching point.')
    return found
