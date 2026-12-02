"""Scene canvases: a hand-designed 2D animation for each scene, written alongside the script.

A script may follow any narration paragraph with a fenced block that describes what the scene
shows, for example

    Without guardrails, one bad answer can lead to real damage for a company.

    ```visual
    {"elements": [
      {"id": "model", "type": "box", "x": 960, "y": 240, "w": 360, "h": 140, "text": "AI MODEL", "color": "yellow", "at": 0},
      {"id": "facts", "type": "box", "x": 480, "y": 520, "text": "Made-up facts", "color": "red", "at": 1},
      {"type": "arrow", "from": "model", "to": "facts", "color": "red", "at": 1, "delay": 0.2}
    ]}
    ```

The block is never narrated. Coordinates are on a 1920x1080 frame (the caption sits below
y=960). `at` is the sentence (0-based) whose start reveals the element, `delay` adds seconds,
and `word` lands it on a spoken word in that sentence instead. Everything is validated before
rendering; an invalid block is reported with its scene and the scene keeps the normal visuals.
"""
import json
import math
import re

from backend.utils.word_timing import cue_time

COLORS = {'yellow', 'cyan', 'pink', 'green', 'red', 'muted', 'white', 'line', 'purple', 'orange'}
SIZES = {'title', 'h2', 'body', 'small'}
TYPES = {
    # type: (required fields, optional fields)
    'box': ({'x', 'y'}, {'w', 'h', 'text', 'sub', 'color', 'fill', 'icon'}),
    'arrow': ({'from', 'to'}, {'color', 'dashed', 'label', 'curve'}),
    'bubble': ({'x', 'y', 'text'}, {'w', 'color', 'mono', 'side'}),
    'pill': ({'x', 'y', 'text'}, {'color'}),
    'check': ({'x', 'y'}, {'r', 'color'}),
    'cross': ({'x', 'y'}, {'r', 'color'}),
    'stamp': ({'x', 'y', 'text'}, {'color'}),
    'text': ({'x', 'y', 'text'}, {'size', 'color', 'align'}),
    'headline': ({'text'}, {'color', 'y'}),
    'bracket': ({'x1', 'x2', 'y'}, {'color', 'label'}),
    'ring': ({'x', 'y', 'r'}, {'color', 'text'}),
    'bar': ({'x', 'y', 'w', 'h'}, {'color', 'text'}),
    'icon': ({'x', 'y', 'name'}, {'size', 'color'}),
    'mover': ({'from', 'to'}, {'text', 'color', 'dur'}),
    'line': ({'points'}, {'color', 'dashed'}),
    # Machine-learning visuals. Elements that name a "plot" use that plot's data coordinates.
    'plot': ({'x', 'y', 'w', 'h'}, {'xRange', 'yRange', 'xLabel', 'yLabel', 'grid', 'color'}),
    'points': ({'plot', 'data'}, {'classes', 'r', 'stagger'}),
    'curve': ({'plot'}, {'data', 'shape', 'start', 'color', 'dashed', 'dur'}),
    'dot': (set(), {'plot', 'x', 'y', 'path', 'color', 'r', 'label', 'dur'}),
    'segments': ({'plot', 'segments'}, {'color', 'dashed'}),
    'region': ({'plot', 'polygon'}, {'color'}),
    'table': ({'x', 'y', 'rows'}, {'colWidth', 'rowHeight', 'header', 'highlight', 'color', 'stagger'}),
    'network': ({'x', 'y', 'w', 'h', 'layers'}, {'color', 'labels', 'flow', 'weights'}),
    'counter': ({'x', 'y', 'value'}, {'begin', 'prefix', 'suffix', 'decimals', 'size', 'color', 'dur'}),
    # A decision tree that grows level by level; "trace" later lights up one decision path.
    'tree': ({'x', 'y', 'root'}, {'w', 'h', 'color', 'stagger', 'trace'}),
    # K-means on a plot: computed here, animated as points recolouring and centroids moving.
    'clusters': ({'plot', 'data'}, {'k', 'init', 'iterations', 'classes', 'r', 'dur'}),
    # Cross-validation: k rounds, each holding out a different fold for testing.
    'folds': ({'x', 'y', 'w'}, {'k', 'h', 'scores', 'color', 'stagger'}),
    # A matrix or heatmap (an image, weights, attention): a "window" slides across it (convolution) and
    # "reveal" shows cells one by one in step with it (the output feature map).
    'grid': ({'x', 'y', 'rows'}, {'cell', 'heat', 'color', 'rowLabels', 'colLabels', 'highlight', 'window', 'reveal', 'decimals'}),
    # One artificial neuron, computed: inputs x weights, plus bias, through an activation, to the output.
    'neuron': ({'x', 'y', 'inputs', 'weights'}, {'bias', 'activation', 'labels', 'step', 'color'}),
    # Gradient descent on a bowl-shaped loss: contour rings, and a ball stepping downhill (computed).
    'descent': ({'plot', 'center', 'origin'}, {'scale', 'rate', 'moves', 'step', 'color'}),
    # A recurrent network unrolled over a sequence: one cell per token, the hidden state carried along.
    'rnn': ({'x', 'y', 'w', 'tokens'}, {'unit', 'outputs', 'step', 'color'}),
    # Attention from one token to the others: arcs as thick as the attention weight.
    'attention': ({'x', 'y', 'w', 'tokens', 'focus', 'weights'}, {'step', 'color'}),
    # Diffusion: a pixel picture that emerges from noise over a few denoising steps.
    'denoise': ({'x', 'y', 'image'}, {'cell', 'stages', 'step', 'color'}),
    # Two labelled panels side by side (wrong vs right, before vs after); other elements are placed inside them.
    # An optional "verdict" marks one side wrong and the other right when its sentence is spoken.
    'compare': ({'left', 'right'}, {'x', 'y', 'w', 'h', 'verdict'}),
}
COMMON = {'id', 'type', 'at', 'delay', 'word', 'out', 'pulse', 'moveTo', 'dim', 'typing'}
ML_KEYS = {'xRange', 'yRange', 'xLabel', 'yLabel', 'grid', 'plot', 'data', 'classes', 'stagger', 'shape', 'start', 'path',
           'segments', 'polygon', 'rows', 'colWidth', 'rowHeight', 'header', 'highlight', 'layers', 'labels', 'value', 'begin',
           'prefix', 'suffix', 'decimals', 'root', 'k', 'init', 'iterations', 'scores', 'cell', 'heat', 'rowLabels', 'colLabels', 'weights'}
TIMED = {'trace', 'window', 'reveal', 'flow'}  # nested {"at": sentence, ...} actions, timed like moveTo
MAX_TREE_NODES, MAX_TREE_DEPTH = 15, 4
ML_KEYS |= {'left', 'right', 'inputs', 'bias', 'activation', 'center', 'origin', 'scale', 'rate', 'moves', 'tokens', 'unit', 'outputs', 'focus', 'image', 'stages', 'step'}
ACTIVATIONS = {'relu': lambda z: max(0.0, z), 'sigmoid': lambda z: 1 / (1 + math.exp(-max(-60, min(60, z)))),
               'tanh': math.tanh, 'step': lambda z: 1.0 if z >= 0 else 0.0, 'linear': lambda z: z}
SAMPLES = 60  # points used to draw a curve given by a formula
MAX_ELEMENTS = 40
FENCE = re.compile(r'^```\s*visual\s*\n(.*?)\n```\s*$', re.S | re.M)


class CanvasError(ValueError):
    pass


BARE = re.compile(r'^[ \t]*visual[ \t]*\n(?=[ \t]*\{)', re.I | re.M)


# What chat apps put where the ``` fence was: Gemini's copy button writes "Code snippet", others
# "JSON", "Copy code" or nothing at all.
CHAT_LABEL = re.compile(r'^[ \t]*(?:code snippet|snippet|code|json|javascript|js|copy code|copy)[ \t]*$', re.I)
ANY_FENCE = re.compile(r'^```[^\n]*\n.*?^```[ \t]*$', re.S | re.M)


def normalize_blocks(text):
    """Visual and publish blocks however a chat app pasted them: a JSON object with "elements" is a
    visual block and one with "titles" is the publish block, whether fenced as ```json, fenced with no
    name, unfenced, or under a "Code snippet" / "JSON" label. Anything else is left exactly as it is."""
    text = text.replace('\r\n', '\n')
    decoder = json.JSONDecoder()

    def kind(raw):
        try:
            value, end = decoder.raw_decode(raw.strip())
        except ValueError:
            return None
        if not isinstance(value, dict) or raw.strip()[end:].strip():
            return None
        return 'visual' if isinstance(value.get('elements'), list) else 'publish' if 'titles' in value else None

    # 1. Fences named json/js/nothing that hold a block get the right name.
    def rename(match):
        head, body = match[0].split('\n', 1)
        name = head[3:].strip().lower()
        if name in ('visual', 'publish'):
            return match[0]
        inner = body.rsplit('```', 1)[0]
        found = kind(inner) if name in ('', 'json', 'js', 'javascript', 'code') else None
        return f'```{found}\n{inner.strip()}\n```' if found else match[0]
    text = ANY_FENCE.sub(rename, text)
    # 2. Unfenced JSON objects outside any fence, with an optional chat label on the line above.
    fenced = [m.span() for m in ANY_FENCE.finditer(text)]
    out, position = [], 0
    for match in re.finditer(r'^[ \t]*\{', text, re.M):
        start = match.start()
        if start < position or any(a <= start < b for a, b in fenced):
            continue
        try:
            value, end = decoder.raw_decode(text, match.end() - 1)
            found = kind(text[match.end() - 1:end])
        except ValueError:
            # Broken JSON that is plainly a block ("elements" or "titles" near its start): fence it up to its
            # closing brace line, or to the end when the AI's answer was cut off, so the error names the scene.
            opening = text[match.end() - 1:match.end() + 300]
            found = 'visual' if '"elements"' in opening else 'publish' if '"titles"' in opening else None
            if not found:
                continue
            closing = re.compile(r'^\}[ \t]*$', re.M).search(text, match.end())
            end = closing.end() if closing else len(text)
        if not found:
            continue
        head = text[position:start]
        lines = head.rstrip('\n').split('\n')
        while lines and not lines[-1].strip():
            lines.pop()
        if lines and (CHAT_LABEL.match(lines[-1]) or lines[-1].strip().lower() in ('visual', 'publish')):
            lines.pop()  # the "Code snippet" / "visual" label line goes; the block is fenced instead
        head = '\n'.join(lines)
        out.append(f"{head.rstrip()}\n\n```{found}\n{text[match.end() - 1:end].strip()}\n```\n")
        position = end
    # 3. With every block fenced, what the chat app added around the narration can go safely. Text with no
    # blocks is left as written: Markdown notes are converted by their headings (page_script).
    text = ''.join(out) + text[position:]
    return clean_chat_text(text) if re.search(r'^```(?:visual|publish)\s*$', text, re.M) else text


OPENING = re.compile(r"^(?:sure|certainly|of course|absolutely|great|okay|ok|here(?:'s| is| are)|below is|i(?:'ve| have) (?:written|created|prepared))\b.*$", re.I)
CLOSING = re.compile(r"^(?:let me know|i hope|hope (?:this|that|it)|feel free|would you like|if you(?:'d| would) like|happy to|want me to|shall i)\b.*$", re.I)
LABEL_LINE = re.compile(r"^(?:#{1,6}\s.*|\*\*[^*\n]{1,80}\*\*:?|__[^_\n]{1,80}__:?|(?:scene|paragraph|part|section)\s*\d+\b[^.!?\n]{0,60}:?|"
                        r"(?:narration|voice ?over|script|visual(?: block)?|publish(?: block)?)\s*:?|[-*_]{3,})$", re.I)
SOURCES = re.compile(r'^\W*(?:sources|references|citations|further reading)\W*$', re.I)
CITATION = re.compile(r'\s?\[(?:\d+(?:\s*[,–-]\s*\d+)*|\^\d+)\]')


def clean_chat_text(text):
    """The narration as a chat app wrote it, without what it adds around the script: an opening line
    ("Sure! Here's your script:"), a closing offer ("Let me know if…"), Markdown headings and bold
    labels ("**Scene 3**"), separator lines, citation markers ([1]) and a trailing Sources list.
    Fenced blocks are never touched."""
    pieces = re.split(r'(^```[^\n]*\n.*?^```[ \t]*$)', text, flags=re.S | re.M)
    last_block = max((i for i, piece in enumerate(pieces) if piece.startswith('```')), default=-1)
    first_block = min((i for i, piece in enumerate(pieces) if piece.startswith('```')), default=len(pieces))
    for i, piece in enumerate(pieces):
        if piece.startswith('```'):
            continue
        lines = piece.split('\n')
        if i > last_block or last_block == -1:
            # A Sources / References list and the closing offer come after the script.
            cut = next((n for n, line in enumerate(lines) if SOURCES.match(line.strip())), None)
            lines = lines[:cut] if cut is not None and last_block != -1 else lines
            while lines and (not lines[-1].strip() or CLOSING.match(lines[-1].strip())):
                lines.pop()
        if i <= first_block:
            # "Sure! Here's your script:" is chat; "Here's the thing: models…" is narration.
            def preamble(line):
                line = line.strip()
                return bool(OPENING.match(line)) and len(line) < 200 and (
                    line.endswith(':') or line.endswith('!') and len(line) < 80 or 'script' in line.lower())
            while lines and (not lines[0].strip() or preamble(lines[0])):
                lines.pop(0)
        kept = []
        for line in lines:
            if LABEL_LINE.match(line.strip()):
                continue  # a heading or label of its own, not narration
            line = CITATION.sub('', line)
            line = re.sub(r'\*\*([^*\n]+)\*\*|__([^_\n]+)__', lambda m: m[1] or m[2], line)
            line = re.sub(r'(?<![\w*])\*([^*\n]+)\*(?![\w*])', r'\1', line)
            line = re.sub(r'^(?:narration|voice ?over)\s*:\s*', '', line, flags=re.I)
            kept.append(line)
        pieces[i] = '\n'.join(kept)
    cleaned = ''.join(pieces)
    return cleaned + '\n' if text.endswith('\n') and not cleaned.endswith('\n') else cleaned


def fence_bare_blocks(text):
    """Copying from a chat window drops the ``` lines and leaves the word "visual" above the JSON;
    such blocks are fenced again so both forms work."""
    out, position = [], 0
    decoder = json.JSONDecoder()
    for match in BARE.finditer(text):
        if match.start() < position:
            continue
        start = match.end() + (len(text[match.end():]) - len(text[match.end():].lstrip(' \t')))
        try:
            _, end = decoder.raw_decode(text, start)
        except ValueError:
            # Unreadable JSON: fence it up to the closing brace line, so the error names the scene.
            closing = re.compile(r'^\}\s*$', re.M).search(text, start)
            end = closing.end() if closing else len(text)
        out.append(text[position:match.start()] + '```visual\n' + text[start:end].strip() + '\n```')
        position = end
    return ''.join(out) + text[position:]


def extract(text):
    """Split a script into narration and per-paragraph canvas blocks.

    Returns (narration, specs, errors): narration has the blocks removed, `specs[i]` is the parsed
    block for narration paragraph i (or None), and `errors` lists unparseable blocks as
    (paragraph number, message). Text without blocks returns specs == [].
    """
    text = fence_bare_blocks(normalize_blocks(text))
    if not FENCE.search(text):
        return text, [], []
    paragraphs, specs, errors = [], [], []
    position = 0
    for match in FENCE.finditer(text):
        before = [p.strip() for p in re.split(r'\n\s*\n', text[position:match.start()]) if p.strip()]
        for paragraph in before:
            paragraphs.append(paragraph)
            specs.append(None)
        if not paragraphs:
            errors.append((1, 'A visual block must follow the paragraph it illustrates.'))
        else:
            try:
                specs[-1] = json.loads(match[1])
            except ValueError as exc:
                if not match[1].rstrip().endswith('}') and not text[match.end():].strip():
                    errors.append((len(paragraphs), "This visual block is cut off: the AI's answer stopped in the middle of it. "
                                                    'Ask the AI to "continue the script and the publish block", then paste the whole answer again.'))
                else:
                    errors.append((len(paragraphs), f'The visual block is not valid JSON ({exc.msg} at line {exc.lineno}). '
                                                    'Copy fix prompt for AI below asks the AI to repair it.'))
        position = match.end()
    for paragraph in [p.strip() for p in re.split(r'\n\s*\n', text[position:]) if p.strip()]:
        paragraphs.append(paragraph)
        specs.append(None)
    return '\n\n'.join(paragraphs), specs, errors


def _number(value, low, high, name):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise CanvasError(f'{name} must be a number from {low} to {high}')
    return value


def _text(value, name, limit=140):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise CanvasError(f'{name} must be text of at most {limit} characters')
    return value


def _point(value, ids, name):
    if isinstance(value, str):
        if value not in ids:
            raise CanvasError(f'{name} refers to unknown element "{value}"')
        return value
    if isinstance(value, list) and len(value) == 2:
        return [_number(value[0], 0, 1920, f'{name} x'), _number(value[1], 0, 1080, f'{name} y')]
    raise CanvasError(f'{name} must be an element id or [x, y]')


def _pairs(value, name, low=2, high=300, width=2):
    """A list of [x, y] (or [x, y, class]) number rows."""
    if not isinstance(value, list) or not low <= len(value) <= high:
        raise CanvasError(f'{name} must list {low} to {high} entries')
    rows = []
    for item in value:
        if not isinstance(item, list) or len(item) not in (width, width + 1) or \
                any(type(v) not in (int, float) or not math.isfinite(v) for v in item):
            raise CanvasError(f'{name} entries must be [x, y]' + (' or [x, y, class]' if width == 2 else ''))
        rows.append(list(item))
    return rows


def _ml_value(key, value, where, element_type):
    """Validate one machine-learning field; plot references and formulas are resolved later."""
    if key in ('xRange', 'yRange'):
        if not isinstance(value, list) or len(value) != 2 or any(type(v) not in (int, float) or not math.isfinite(v) for v in value) or value[0] >= value[1]:
            raise CanvasError(f'{where}: {key} must be [low, high] with low < high')
        return list(value)
    if key in ('xLabel', 'yLabel', 'prefix', 'suffix'):
        return _text(value, f'{where} {key}', 40) if key in ('xLabel', 'yLabel') else (value if isinstance(value, str) and len(value) <= 12 else _text('', f'{where} {key}', 12))
    if key in ('grid', 'header'):
        if type(value) is not bool:
            raise CanvasError(f'{where}: {key} must be true or false')
        return value
    if key == 'plot':
        return _text(value, f'{where} plot', 40)
    if key == 'data':
        return _pairs(value, f'{where} data')
    if key == 'start':
        return _pairs(value, f'{where} start')
    if key == 'path':
        return _pairs(value, f'{where} path', 1, 30)
    if key == 'polygon':
        return _pairs(value, f'{where} polygon', 3, 40)
    if key == 'segments':
        return _pairs(value, f'{where} segments', 1, 120, width=4)
    if key == 'classes':
        if not isinstance(value, list) or not 1 <= len(value) <= 8 or any(c not in COLORS for c in value):
            raise CanvasError(f'{where}: classes must list 1 to 8 colours')
        return value
    if key == 'stagger':
        return _number(value, 0, 1, f'{where} stagger')
    if key == 'shape':
        kinds = {'line': {'slope', 'intercept'}, 'sigmoid': {'k', 'x0'}, 'poly': {'coefficients'}, 'relu': {'slope'}, 'tanh': {'k'}}
        if not isinstance(value, dict) or value.get('type') not in kinds or set(value) - {'type'} - kinds[value['type']]:
            raise CanvasError(f'{where}: shape is {{"type": "line", "slope", "intercept"}}, {{"type": "sigmoid", "k", "x0"}}, {{"type": "relu", "slope" (leaky)}}, {{"type": "tanh", "k"}} or {{"type": "poly", "coefficients": [...]}}')
        for name, number in value.items():
            if name == 'type':
                continue
            numbers = number if name == 'coefficients' else [number]
            if not isinstance(numbers, list) or not 1 <= len(numbers) <= 8 or any(type(v) not in (int, float) or not math.isfinite(v) for v in numbers):
                raise CanvasError(f'{where}: shape {name} must be a number' + (' list' if name == 'coefficients' else ''))
        return dict(value)
    if key == 'rows' and element_type == 'grid':
        if not isinstance(value, list) or not 1 <= len(value) <= 12 or any(not isinstance(r, list) or len(r) != len(value[0]) or not 1 <= len(r) <= 12 for r in value):
            raise CanvasError(f'{where}: grid rows must be 1 to 12 equal rows of 1 to 12 cells')
        if any(not (type(c) in (int, float) and math.isfinite(c) or isinstance(c, str) and len(c) <= 6) for r in value for c in r):
            raise CanvasError(f'{where}: grid cells are numbers or text of at most 6 characters')
        return [list(r) for r in value]
    if key == 'rows':
        if not isinstance(value, list) or not 1 <= len(value) <= 12 or any(not isinstance(r, list) or not 1 <= len(r) <= 8 for r in value):
            raise CanvasError(f'{where}: rows must be 1 to 12 rows of 1 to 8 cells')
        cells = [[str(cell) for cell in row] for row in value]
        if any(len(cell) > 24 for row in cells for cell in row):
            raise CanvasError(f'{where}: table cells are at most 24 characters')
        return cells  # an empty cell is fine (the corner of a confusion matrix)
    if key in ('colWidth', 'rowHeight'):
        return _number(value, 30, 900, f'{where} {key}')
    if key == 'highlight':
        if not isinstance(value, list) or len(value) > 96:
            raise CanvasError(f'{where}: highlight lists [row, column, colour] cells')
        cells = []
        for cell in value:
            if not isinstance(cell, list) or len(cell) != 3 or type(cell[0]) is not int or type(cell[1]) is not int or cell[2] not in COLORS:
                raise CanvasError(f'{where}: highlight cells are [row, column, colour]')
            cells.append(cell)
        return cells
    if key == 'layers':
        if not isinstance(value, list) or not 2 <= len(value) <= 6 or any(type(n) is not int or not 1 <= n <= 8 for n in value):
            raise CanvasError(f'{where}: layers lists 2 to 6 neuron counts from 1 to 8')
        return value
    if key == 'cell':
        return _number(value, 24, 160, f'{where} cell')
    if key in ('left', 'right') and element_type == 'compare':
        if not isinstance(value, dict) or 'title' not in value or set(value) - {'title', 'sub', 'color'}:
            raise CanvasError(f'{where}: {key} is {{"title": "Memorises", "sub": "optional second line", "color": "red"}}')
        side = {'title': _text(value['title'], f'{where} {key} title', 32)}
        if value.get('sub'):
            side['sub'] = _text(value['sub'], f'{where} {key} sub', 60)
        if 'color' in value:
            if value['color'] not in COLORS:
                raise CanvasError(f'{where}: {key} color must be one of {", ".join(sorted(COLORS))}')
            side['color'] = value['color']
        return side
    if key == 'weights' and element_type in ('neuron', 'attention'):
        if not isinstance(value, list) or not 1 <= len(value) <= 8 or any(type(v) not in (int, float) or not math.isfinite(v) for v in value):
            raise CanvasError(f'{where}: weights lists 1 to 8 numbers')
        return list(value)
    if key in ('heat', 'weights'):
        if type(value) is not bool:
            raise CanvasError(f'{where}: {key} must be true or false')
        return value
    if key == 'inputs':
        if not isinstance(value, list) or not 1 <= len(value) <= 5 or any(type(v) not in (int, float) or not math.isfinite(v) for v in value):
            raise CanvasError(f'{where}: inputs lists 1 to 5 numbers')
        return list(value)
    if key in ('bias', 'rate'):
        return _number(value, -1e6 if key == 'bias' else 0.001, 1e6 if key == 'bias' else 2, f'{where} {key}')
    if key == 'activation':
        if value not in ACTIVATIONS:
            raise CanvasError(f'{where}: activation is one of {", ".join(ACTIVATIONS)}')
        return value
    if key in ('center', 'origin', 'scale'):
        if not isinstance(value, list) or len(value) != 2 or any(type(v) not in (int, float) or not math.isfinite(v) for v in value):
            raise CanvasError(f'{where}: {key} is [x, y]')
        if key == 'scale' and any(v <= 0 for v in value):
            raise CanvasError(f'{where}: scale values must be above 0 (how steep the bowl is along x and y)')
        return list(value)
    if key == 'moves':
        if type(value) is not int or not 1 <= value <= 40:
            raise CanvasError(f'{where}: moves must be 1 to 40')
        return value
    if key == 'step':
        return _number(value, .1, 3, f'{where} step')
    if key in ('tokens', 'outputs'):
        if not isinstance(value, list) or not 1 <= len(value) <= 8:
            raise CanvasError(f'{where}: {key} lists 1 to 8 short words')
        return [_text(v, f'{where} {key[:-1]}', 14) for v in value]
    if key == 'unit':
        if value not in ('RNN', 'LSTM', 'GRU'):
            raise CanvasError(f'{where}: unit is RNN, LSTM or GRU')
        return value
    if key == 'focus':
        if type(value) is not int or value < 0:
            raise CanvasError(f'{where}: focus is the index of the token that attends (from 0)')
        return value
    if key == 'image':
        if not isinstance(value, list) or not 2 <= len(value) <= 16 or any(not isinstance(r, list) or len(r) != len(value[0]) or not 2 <= len(r) <= 16 for r in value) \
                or any(type(c) not in (int, float) or not 0 <= c <= 1 for r in value for c in r):
            raise CanvasError(f'{where}: image is 2 to 16 equal rows of brightness values from 0 to 1')
        return [list(r) for r in value]
    if key == 'stages':
        if type(value) is not int or not 2 <= value <= 10:
            raise CanvasError(f'{where}: stages must be 2 to 10')
        return value
    if key in ('rowLabels', 'colLabels'):
        if not isinstance(value, list) or len(value) > 12:
            raise CanvasError(f'{where}: {key} lists one short label per row or column')
        return [_text(v, f'{where} label', 12) for v in value]
    if key == 'labels':
        if not isinstance(value, list) or len(value) > 6:
            raise CanvasError(f'{where}: labels lists one short name per layer')
        return [_text(v, f'{where} label', 24) for v in value]
    if key in ('value', 'begin'):
        return _number(value, -1e9, 1e9, f'{where} {key}')
    if key == 'decimals':
        if type(value) is not int or not 0 <= value <= 4:
            raise CanvasError(f'{where}: decimals must be 0 to 4')
        return value
    if key == 'root':
        count = [0]

        def node(item, depth):
            if not isinstance(item, dict) or 'text' not in item or set(item) - {'text', 'color', 'edge', 'children'}:
                raise CanvasError(f'{where}: tree nodes are {{"text": "Age < 30?", "edge": "yes", "color": "green", "children": [...]}}')
            count[0] += 1
            if count[0] > MAX_TREE_NODES or depth > MAX_TREE_DEPTH:
                raise CanvasError(f'{where}: a tree has at most {MAX_TREE_NODES} nodes and {MAX_TREE_DEPTH} levels')
            clean = {'text': _text(item['text'], f'{where} tree node', 30)}
            if 'edge' in item:
                clean['edge'] = _text(item['edge'], f'{where} tree edge', 16)
            if 'color' in item:
                if item['color'] not in COLORS:
                    raise CanvasError(f'{where}: tree node color must be one of {", ".join(sorted(COLORS))}')
                clean['color'] = item['color']
            children = item.get('children', [])
            if not isinstance(children, list) or len(children) > 3:
                raise CanvasError(f'{where}: a tree node has at most 3 children')
            if children:
                clean['children'] = [node(child, depth + 1) for child in children]
            return clean
        return node(value, 1)
    if key == 'k':
        if type(value) is not int or not 2 <= value <= (6 if element_type == 'clusters' else 10):
            raise CanvasError(f'{where}: k must be a whole number from 2 to ' + ('6' if element_type == 'clusters' else '10'))
        return value
    if key == 'init':
        return _pairs(value, f'{where} init', 2, 6)
    if key == 'iterations':
        if type(value) is not int or not 1 <= value <= 8:
            raise CanvasError(f'{where}: iterations must be 1 to 8')
        return value
    if key == 'scores':
        if not isinstance(value, list) or not 2 <= len(value) <= 10 or any(type(v) not in (int, float) or not 0 <= v <= 100 for v in value):
            raise CanvasError(f'{where}: scores lists one score per fold (0-1 or 0-100)')
        return list(value)
    raise CanvasError(f'{where}: unknown {key}')


def kmeans(points, k=None, init=None, iterations=6):
    """Lloyd's algorithm as the video shows it: [{'centroids', 'labels'}] per step, until it settles.

    Without starting centroids they are spread out farthest-first from the first point (the idea
    behind k-means++, made deterministic so every render shows the same run). Starting points are
    real data points at the groups' edges, so the centroids visibly travel inward to the means.
    """
    if init is None:
        chosen = [points[0]]
        while len(chosen) < k:
            chosen.append(max(points, key=lambda p: min((p[0] - c[0]) ** 2 + (p[1] - c[1]) ** 2 for c in chosen)))
        centroids = [list(c[:2]) for c in chosen]
    else:
        centroids = [list(c) for c in init]
    steps = []
    for _ in range(iterations):
        labels = [min(range(len(centroids)), key=lambda j: (p[0] - centroids[j][0]) ** 2 + (p[1] - centroids[j][1]) ** 2) for p in points]
        steps.append({'centroids': [[round(c[0], 4), round(c[1], 4)] for c in centroids], 'labels': labels})
        moved = []
        for j, c in enumerate(centroids):
            members = [p for p, label in zip(points, labels) if label == j]
            moved.append([sum(p[0] for p in members) / len(members), sum(p[1] for p in members) / len(members)] if members else c)
        if all(abs(a[0] - b[0]) < 1e-9 and abs(a[1] - b[1]) < 1e-9 for a, b in zip(moved, centroids)):
            break
        centroids = moved
    return steps


def _expand(shape, x_range):
    """Points of a formula curve across the plot's x range."""
    low, high = x_range
    xs = [low + (high - low) * i / (SAMPLES - 1) for i in range(SAMPLES)]
    if shape['type'] == 'line':
        return [[x, shape.get('slope', 1) * x + shape.get('intercept', 0)] for x in xs]
    if shape['type'] == 'relu':
        if low < 0 < high:
            xs = sorted(xs + [0.0])  # keep the corner sharp
        leak = shape.get('slope', 0)
        return [[x, x if x > 0 else leak * x] for x in xs]
    if shape['type'] == 'tanh':
        return [[x, math.tanh(shape.get('k', 1) * x)] for x in xs]
    if shape['type'] == 'sigmoid':
        k, x0 = shape.get('k', 1), shape.get('x0', 0)
        return [[x, 1 / (1 + math.exp(max(-60, min(60, -k * (x - x0)))))] for x in xs]
    return [[x, sum(c * x ** n for n, c in enumerate(shape['coefficients']))] for x in xs]


def _resolve_plots(clean):
    """Check plot references, fill default ranges and turn formula curves into points."""
    plots = {row['id']: row for row in clean if row['type'] == 'plot' and 'id' in row}
    for index, row in enumerate(clean, 1):
        if row['type'] == 'plot':
            row.setdefault('xRange', [0, 10])
            row.setdefault('yRange', [0, 10])
        if 'plot' in row:
            if row['plot'] not in plots:
                raise CanvasError(f'element {index}: plot "{row["plot"]}" must be the id of a plot element')
            plot = plots[row['plot']]
            if row['type'] == 'curve':
                if 'shape' in row:
                    row['data'] = _expand(row.pop('shape'), plot.get('xRange', [0, 10]))
                if 'data' not in row:
                    raise CanvasError(f'element {index}: a curve needs data points or a shape')
                if 'start' in row and len(row['start']) != len(row['data']):
                    raise CanvasError(f'element {index}: start must have as many points as the curve')
        elif row['type'] in ('dot',) and ('x' not in row or 'y' not in row) and 'path' not in row:
            raise CanvasError(f'element {index}: a dot needs x and y, or a path')
        if row['type'] == 'dot' and 'plot' in row and ('x' not in row or 'y' not in row) and 'path' not in row:
            raise CanvasError(f'element {index}: a dot needs x and y, or a path')
        if row['type'] == 'clusters':
            if ('k' in row) == ('init' in row):
                raise CanvasError(f'element {index}: clusters needs either k or init (the starting centroids)')
            k = row.get('k') or len(row['init'])
            if len(row['data']) < k:
                raise CanvasError(f'element {index}: clusters needs at least k points')
            row['steps'] = kmeans(row['data'], k, row.get('init'), row.get('iterations', 6))
        if row['type'] == 'tree' and 'trace' in row:
            node = row['root']
            for step in row['trace']['path']:
                if step >= len(node.get('children', [])):
                    raise CanvasError(f'element {index}: trace path {row["trace"]["path"]} leaves the tree')
                node = node['children'][step]
        if row['type'] == 'grid':
            height, width = len(row['rows']), len(row['rows'][0])
            if 'window' in row:
                size = row['window']['size']
                if size[0] > height or size[1] > width:
                    raise CanvasError(f'element {index}: the window is larger than the grid')
                if row['window']['path'] is None:
                    # Without a path the window scans the whole grid, row by row (stride 1).
                    row['window']['path'] = [[r, c] for r in range(height - size[0] + 1) for c in range(width - size[1] + 1)][:40]
                if any(r + size[0] > height or c + size[1] > width for r, c in row['window']['path']):
                    raise CanvasError(f'element {index}: the window path leaves the grid')
            for r, c, _ in row.get('highlight', []):
                if not (0 <= r < height and 0 <= c < width):
                    raise CanvasError(f'element {index}: highlight cell [{r}, {c}] is outside the grid')
            for key, count in (('rowLabels', height), ('colLabels', width)):
                if key in row and len(row[key]) != count:
                    raise CanvasError(f'element {index}: {key} needs one label per ' + ('row' if key == 'rowLabels' else 'column'))
        if row['type'] == 'neuron':
            if len(row['inputs']) != len(row['weights']):
                raise CanvasError(f'element {index}: a neuron needs one weight per input')
            products = [x * w for x, w in zip(row['inputs'], row['weights'])]
            total = sum(products) + row.get('bias', 0)
            row['products'] = [round(v, 4) for v in products]
            row['sum'] = round(total, 4)
            row['output'] = round(ACTIVATIONS[row.get('activation', 'relu')](total), 4)
        if row['type'] == 'descent':
            # The path really follows the gradient of a(x-cx)^2 + b(y-cy)^2, so a large rate overshoots and zig-zags.
            (cx, cy), (a, b), rate = row['center'], row.get('scale', [1, 1]), row.get('rate', .1)
            x, y, path = row['origin'][0], row['origin'][1], []
            for _ in range(row.get('moves', 12) + 1):
                path.append([round(x, 4), round(y, 4), round(a * (x - cx) ** 2 + b * (y - cy) ** 2, 4)])
                x, y = x - rate * 2 * a * (x - cx), y - rate * 2 * b * (y - cy)
                if abs(x) > 1e6 or abs(y) > 1e6:
                    break
            row['path'] = path
        if row['type'] == 'attention':
            if len(row['weights']) != len(row['tokens']):
                raise CanvasError(f'element {index}: attention needs one weight per token')
            if row['focus'] >= len(row['tokens']):
                raise CanvasError(f'element {index}: focus must be one of the tokens (0 to {len(row["tokens"]) - 1})')
        if row['type'] == 'rnn' and 'outputs' in row and len(row['outputs']) != len(row['tokens']):
            raise CanvasError(f'element {index}: rnn outputs needs one word per token')
        if row['type'] == 'folds' and 'scores' in row and len(row['scores']) != row.get('k', 5):
            raise CanvasError(f'element {index}: folds needs one score per fold (k = {row.get("k", 5)})')
        if row['type'] == 'table':
            columns = max(len(r) for r in row['rows'])
            for r, c, _ in row.get('highlight', []):
                if not (0 <= r < len(row['rows']) and 0 <= c < columns):
                    raise CanvasError(f'element {index}: highlight cell [{r}, {c}] is outside the table')


def validate(spec, sentences):
    """A clean copy of a canvas block, or CanvasError naming the first problem."""
    if not isinstance(spec, dict) or not isinstance(spec.get('elements'), list) or set(spec) - {'elements', 'camera'}:
        raise CanvasError('A visual block is {"elements": [...], "camera": [...] (optional)}')
    original_spec = spec
    elements = spec['elements']
    if not 1 <= len(elements) <= MAX_ELEMENTS:
        raise CanvasError(f'Use 1 to {MAX_ELEMENTS} elements')
    ids = {e.get('id') for e in elements if isinstance(e, dict) and isinstance(e.get('id'), str)}
    if len(ids) != sum(isinstance(e, dict) and isinstance(e.get('id'), str) for e in elements):
        raise CanvasError('Element ids must be unique')
    clean = []
    for index, element in enumerate(elements, 1):
        where = f'element {index}'
        if not isinstance(element, dict) or element.get('type') not in TYPES:
            raise CanvasError(f'{where}: type must be one of {", ".join(sorted(TYPES))}')
        required, optional = TYPES[element['type']]
        missing, unknown = required - set(element), set(element) - required - optional - COMMON
        if missing or unknown:
            raise CanvasError(f'{where} ({element["type"]}): ' + (f'missing {", ".join(sorted(missing))}' if missing else f'unknown {", ".join(sorted(unknown))}'))
        row = {'type': element['type']}
        if 'id' in element:
            row['id'] = _text(element['id'], f'{where} id', 40)
        at = element.get('at', 0)
        if type(at) is not int or at < 0:
            raise CanvasError(f'{where}: "at" must be a sentence number from 0')
        row['at'] = min(at, len(sentences) - 1)  # a shortened paragraph keeps its visuals
        row['delay'] = _number(element.get('delay', 0), 0, 10, f'{where} delay')
        if 'word' in element:
            row['word'] = _text(element['word'], f'{where} word', 40)
        if 'out' in element:
            out = element['out']
            if not isinstance(out, dict) or set(out) - {'at', 'delay'} or type(out.get('at', 0)) is not int:
                raise CanvasError(f'{where}: "out" is {{"at": sentence, "delay": seconds}}')
            row['out'] = {'at': min(out.get('at', 0), len(sentences) - 1), 'delay': _number(out.get('delay', 0), 0, 10, f'{where} out delay')}
        if 'pulse' in element:
            row['pulse'] = min(int(_number(element['pulse'], 0, 50, f'{where} pulse')), len(sentences) - 1)
        if 'moveTo' in element:
            move = element['moveTo']
            if not isinstance(move, dict) or set(move) - {'at', 'delay', 'x', 'y', 'dur'} or not {'x', 'y'} <= set(move) or type(move.get('at', 0)) is not int:
                raise CanvasError(f'{where}: "moveTo" is {{"at": sentence, "delay": seconds, "x": X, "y": Y, "dur": seconds}}')
            if 'plot' in element or 'x' not in element or 'y' not in element:
                raise CanvasError(f'{where}: only elements placed with x and y can move')
            row['moveTo'] = {'at': min(move.get('at', 0), len(sentences) - 1), 'delay': _number(move.get('delay', 0), 0, 10, f'{where} moveTo delay'),
                             'x': _number(move['x'], 0, 1920, f'{where} moveTo x'), 'y': _number(move['y'], 0, 1080, f'{where} moveTo y'),
                             'dur': _number(move.get('dur', .9), .2, 6, f'{where} moveTo dur')}
        if 'dim' in element:
            dim = element['dim']
            if not isinstance(dim, dict) or set(dim) - {'at', 'delay'} or type(dim.get('at', 0)) is not int:
                raise CanvasError(f'{where}: "dim" is {{"at": sentence, "delay": seconds}}')
            row['dim'] = {'at': min(dim.get('at', 0), len(sentences) - 1), 'delay': _number(dim.get('delay', 0), 0, 10, f'{where} dim delay')}
        if 'verdict' in element:
            verdict = element['verdict']
            if element['type'] != 'compare' or not isinstance(verdict, dict) or set(verdict) - {'at', 'delay', 'winner', 'left', 'right'} \
                    or verdict.get('winner') not in ('left', 'right') or type(verdict.get('at', 0)) is not int:
                raise CanvasError(f'{where}: "verdict" is {{"at": sentence, "delay": seconds, "winner": "left" or "right", "left": "short label", "right": "short label"}} on a compare')
            row['verdict'] = {'at': min(verdict.get('at', 0), len(sentences) - 1), 'delay': _number(verdict.get('delay', 0), 0, 10, f'{where} verdict delay'),
                              'winner': verdict['winner'], **{k: _text(verdict[k], f'{where} verdict {k}', 24) for k in ('left', 'right') if verdict.get(k)}}
        for action in ('window', 'reveal', 'flow'):
            if action not in element:
                continue
            spec, allowed = element[action], {'window': {'at', 'delay', 'size', 'path', 'step'}, 'reveal': {'at', 'delay', 'step'},
                                              'flow': {'at', 'delay', 'repeat', 'direction'}}[action]
            owner = {'window': 'grid', 'reveal': 'grid', 'flow': 'network'}[action]
            if element['type'] != owner or not isinstance(spec, dict) or set(spec) - allowed or type(spec.get('at', 0)) is not int:
                raise CanvasError(f'{where}: "{action}" is {{' + ', '.join(f'"{k}"' for k in sorted(allowed)) + f'}} on a {owner}')
            timing = {'at': min(spec.get('at', 0), len(sentences) - 1), 'delay': _number(spec.get('delay', 0), 0, 10, f'{where} {action} delay')}
            if action in ('window', 'reveal'):
                timing['step'] = _number(spec.get('step', .6), .15, 3, f'{where} {action} step')
            if action == 'flow':
                repeat = spec.get('repeat', 1)
                if type(repeat) is not int or not 1 <= repeat <= 3:
                    raise CanvasError(f'{where}: flow repeat must be 1 to 3')
                timing['repeat'] = repeat
                direction = spec.get('direction', 'forward')
                if direction not in ('forward', 'backward'):
                    raise CanvasError(f'{where}: flow direction is forward or backward')
                timing['direction'] = direction
            if action == 'window':
                size, path = spec.get('size', [3, 3]), spec.get('path')
                if not isinstance(size, list) or len(size) != 2 or any(type(n) is not int or not 1 <= n <= 6 for n in size):
                    raise CanvasError(f'{where}: window size is [rows, columns], each 1 to 6')
                if path is not None and (not isinstance(path, list) or not 1 <= len(path) <= 40
                                         or any(not isinstance(p, list) or len(p) != 2 or any(type(n) is not int or n < 0 for n in p) for p in path)):
                    raise CanvasError(f'{where}: window path lists 1 to 40 [row, column] positions')
                timing['size'], timing['path'] = size, path
            row[action] = timing
        if 'trace' in element:
            trace = element['trace']
            if element['type'] != 'tree' or not isinstance(trace, dict) or set(trace) - {'at', 'delay', 'path'} or type(trace.get('at', 0)) is not int \
                    or not isinstance(trace.get('path'), list) or any(type(i) is not int or i < 0 for i in trace['path']):
                raise CanvasError(f'{where}: "trace" is {{"at": sentence, "delay": seconds, "path": [child index, ...]}} on a tree')
            row['trace'] = {'at': min(trace.get('at', 0), len(sentences) - 1), 'delay': _number(trace.get('delay', 0), 0, 10, f'{where} trace delay'),
                            'path': list(trace['path'])}
        if 'typing' in element:
            if type(element['typing']) is not bool or element['type'] not in ('bubble', 'text'):
                raise CanvasError(f'{where}: "typing": true works on bubble and text elements')
            row['typing'] = element['typing']
        for key in (required | optional) & set(element):
            value = element[key]
            if key in TIMED or key == 'verdict':
                continue  # checked above
            if key in ML_KEYS:
                row[key] = _ml_value(key, value, where, element['type'])
            elif key in ('x', 'y') and 'plot' in element:
                row[key] = _number(value, -1e9, 1e9, f'{where} {key}')  # data coordinates on its plot
            elif key in ('x', 'x1', 'x2', 'w'):
                row[key] = _number(value, 0, 1920, f'{where} {key}')
            elif key in ('y', 'h', 'r'):
                row[key] = _number(value, 0, 1080, f'{where} {key}')
            elif key in ('size',) and element['type'] == 'icon':
                row[key] = _number(value, 16, 400, f'{where} size')
            elif key == 'size':
                if value not in SIZES:
                    raise CanvasError(f'{where}: size must be one of {", ".join(sorted(SIZES))}')
                row[key] = value
            elif key == 'color':
                if value not in COLORS:
                    raise CanvasError(f'{where}: color must be one of {", ".join(sorted(COLORS))}')
                row[key] = value
            elif key == 'fill':
                if value not in ('panel', 'tint', 'solid', 'none'):
                    raise CanvasError(f'{where}: fill must be panel, tint, solid or none')
                row[key] = value
            elif key == 'align':
                if value not in ('left', 'center', 'right'):
                    raise CanvasError(f'{where}: align must be left, center or right')
                row[key] = value
            elif key == 'side':
                if value not in ('left', 'right'):
                    raise CanvasError(f'{where}: side must be left or right')
                row[key] = value
            elif key in ('mono', 'dashed'):
                if type(value) is not bool:
                    raise CanvasError(f'{where}: {key} must be true or false')
                row[key] = value
            elif key == 'curve':
                row[key] = _number(value, -400, 400, f'{where} curve')
            elif key == 'dur':
                row[key] = _number(value, .2, 10, f'{where} dur')
            elif key in ('from', 'to'):
                row[key] = value  # checked below, once every id is known
            elif key == 'points':
                if not isinstance(value, list) or not 2 <= len(value) <= 12:
                    raise CanvasError(f'{where}: points must list 2 to 12 [x, y] pairs')
                row[key] = [_point(p, set(), f'{where} point') for p in value]
            elif key in ('text', 'sub', 'label'):
                row[key] = _text(value, f'{where} {key}', 160 if element['type'] == 'bubble' else 80)
            elif key in ('name', 'icon'):
                row[key] = _text(value, f'{where} {key}', 40)
        clean.append(row)
    _resolve_plots(clean)
    for index, row in enumerate(clean, 1):
        for key in ('from', 'to'):
            if key in row:
                row[key] = _point(row[key], ids, f'element {index} {key}')
    result = {'elements': clean}
    if 'camera' in original_spec:
        result['camera'] = _camera(original_spec['camera'], sentences)
    return result


def _camera(moves, sentences):
    """Zooms into parts of the stage: [{"at", "delay", "x", "y", "zoom", "dur"}]; zoom 1 shows everything."""
    if not isinstance(moves, list) or not 1 <= len(moves) <= 8:
        raise CanvasError('camera lists 1 to 8 moves')
    clean = []
    for index, move in enumerate(moves, 1):
        where = f'camera move {index}'
        if not isinstance(move, dict) or set(move) - {'at', 'delay', 'x', 'y', 'zoom', 'dur'} or type(move.get('at', 0)) is not int:
            raise CanvasError(f'{where}: a move is {{"at": sentence, "delay": seconds, "x": X, "y": Y, "zoom": 1-3, "dur": seconds}}')
        clean.append({'at': min(move.get('at', 0), len(sentences) - 1), 'delay': _number(move.get('delay', 0), 0, 10, f'{where} delay'),
                      'x': _number(move.get('x', 960), 0, 1920, f'{where} x'), 'y': _number(move.get('y', 540), 0, 1080, f'{where} y'),
                      'zoom': _number(move.get('zoom', 1), 1, 3, f'{where} zoom'), 'dur': _number(move.get('dur', 1.2), .2, 6, f'{where} dur')})
    return clean


# ---- Layout check: estimates of what the renderer draws (renderer/src/canvas.ts uses the same sizes) ----
CHAR = .56                    # average bold character width, as a share of the font size
TEXT_SIZES = {'title': 140, 'h2': 64, 'body': 34, 'small': 28}
CAPTION_TOP = 945             # the caption bar starts here
# Overlays meant to sit on other elements: connectors, data drawn on plots, and small badges.
# Drawn over or under other elements by design, so they never count as overlapping (compare is a backdrop).
OVERLAYS = {'arrow', 'mover', 'line', 'points', 'curve', 'dot', 'segments', 'region', 'clusters', 'descent', 'compare'}
BADGES = {'check', 'cross', 'icon'}


def _lines(text, size, width):
    return max(1, math.ceil(len(text) * size * CHAR / max(1, width)))


def bounds(row):
    """(x0, y0, x1, y1) of a validated element, or None for overlays without a fixed footprint."""
    t, x, y = row['type'], row.get('x', 960), row.get('y', 540)
    if t in OVERLAYS:
        return None
    if t == 'box':
        w = row.get('w') or min(760, max(240, len(row.get('text', '')) * 40 * CHAR + 90))
        lines = _lines(row.get('text', ''), 40, w - 50)
        subs = _lines(row['sub'], 28, w - 50) if row.get('sub') else 0
        h = max(row.get('h') or 120, lines * 48 + (subs * 36.4 + 10 if subs else 0) + (70 if row.get('icon') else 0) + 56)
        return x - w / 2, y - h / 2, x + w / 2, y + h / 2
    if t in ('pill', 'stamp'):
        size = 34 if t == 'pill' else 64
        w, h = len(row['text']) * size * CHAR + (60 if t == 'pill' else 70), (68 if t == 'pill' else 110)
        return x - w / 2, y - h / 2, x + w / 2, y + h / 2
    if t == 'bubble':
        w = row.get('w', 900)
        h = _lines(row['text'], 34, w - 70) * 34 * 1.35 + 60
        return x, y, x + w, y + h
    if t in ('text', 'headline', 'counter'):
        size = TEXT_SIZES['h2' if t == 'headline' else row.get('size', 'h2' if t == 'counter' else 'body')]
        text = row.get('text') or f"{row.get('prefix', '')}{row.get('value', '')}{row.get('suffix', '')}"
        if t == 'headline':
            x, y = 960, row.get('y', 210)
        # Text that would leave the frame is drawn smaller to fit (renderer fitText), as is its estimate here.
        room = {'left': 1880 - x, 'right': x - 40}.get(row.get('align'), 2 * min(x - 40, 1880 - x))
        size = max(16, min(size, room / max(1, len(text) * CHAR)))
        w = len(text) * size * CHAR
        left = {'left': x, 'right': x - w}.get(row.get('align'), x - w / 2)
        return left, y - size / 2, left + w, y + size / 2
    if t in ('check', 'cross', 'ring'):
        r = row.get('r', 36 if t != 'ring' else 100)
        return x - r, y - r, x + r, y + r
    if t == 'icon':
        r = row.get('size', 96) / 2
        return x - r, y - r, x + r, y + r
    if t == 'bar':
        return x, y, x + row['w'], y + row['h']
    if t == 'bracket':
        return row['x1'], row['y'] - 50, row['x2'], row['y'] + (115 if row.get('label') else 0)
    if t == 'table':
        columns = max(len(r) for r in row['rows'])
        return x, y, x + columns * row.get('colWidth', 220), y + len(row['rows']) * row.get('rowHeight', 72)
    if t in ('plot', 'network'):
        w, h = row['w'], row['h']
        return x - w / 2, y - h / 2, x + w / 2, y + h / 2
    if t == 'tree':
        w = row.get('w', 1200)
        return x - w / 2, y, x + w / 2, y + row.get('h', 560)
    if t == 'grid':
        cell, labels = row.get('cell', 72), 90 if row.get('rowLabels') else 0
        return x - labels, y - (44 if row.get('colLabels') else 0), x + len(row['rows'][0]) * cell, y + len(row['rows']) * cell
    if t == 'neuron':
        return x - 520, y - 230, x + 520, y + 230
    if t in ('rnn', 'attention'):
        return x, y - (230 if t == 'attention' else 250), x + row['w'], y + (120 if t == 'attention' else 190)
    if t == 'denoise':
        cell, size = row.get('cell', 40), len(row['image'])
        return x, y, x + len(row['image'][0]) * cell, y + size * cell + 50
    if t == 'folds':
        k = row.get('k', 5)
        return x, y, x + row['w'], y + row.get('h', k * 74) + (70 if row.get('scores') else 0)
    return None


def _name(row):
    return f'{row["type"]} "{row["text"]}"' if row.get('text') else row['type'] + (f' "{row["id"]}"' if row.get('id') else '')


def _shown(rows):
    """(row, footprint, first shown, last shown) for every element with a footprint."""
    shown = []
    for row in rows:
        box = bounds(row)
        if box is None:
            continue
        start = (row['at'], row.get('delay', 0))
        end = (row['out']['at'], row['out'].get('delay', 0)) if 'out' in row else (10**6, 0)
        shown.append((row, box, start, end))
    return shown


def _clash(a, ba, sa, ea, b, bb, sb, eb):
    """True when two elements are on screen together and their footprints overlap for real."""
    if ea <= sb or eb <= sa:
        return False  # never on screen together
    # One fading out as the other fades in, within the same sentence, is a hand-over, not a clash.
    if ea[0] == sb[0] and 0 <= ea[1] - sb[1] < .6 or eb[0] == sa[0] and 0 <= eb[1] - sa[1] < .6:
        return False
    if {a['type'], b['type']} & BADGES or 'plot' in {a['type'], b['type']} and {a['type'], b['type']} & {'text', 'counter', 'pill', 'stamp', 'bubble'}:
        return False  # badges and labels placed on a plot sit on other elements by design
    if ba == bb:
        return False  # the same footprint redrawn, e.g. to recolour a box
    overlap_w, overlap_h = min(ba[2], bb[2]) - max(ba[0], bb[0]), min(ba[3], bb[3]) - max(ba[1], bb[1])
    if overlap_w <= 12 or overlap_h <= 12:
        return False
    inside = lambda p, q: p[0] >= q[0] and p[1] >= q[1] and p[2] <= q[2] and p[3] <= q[3]
    if a['type'] == 'ring' and inside(bb, ba) or b['type'] == 'ring' and inside(ba, bb):
        return False  # a label inside a ring
    return True


def layout_issues(spec):
    """Warnings about elements that collide, leave the frame or sit under the caption bar."""
    shown = _shown(spec['elements'])
    issues = []
    for row, (x0, y0, x1, y1), _, _ in shown:
        if x0 < 0 or x1 > 1920 or y0 < 100:
            issues.append(f'{_name(row)} reaches past the edge of the frame')
        elif y1 > CAPTION_TOP + 10:
            issues.append(f'{_name(row)} reaches under the caption bar (keep it above y {CAPTION_TOP})')
    for i, (a, ba, sa, ea) in enumerate(shown):
        for b, bb, sb, eb in shown[i + 1:]:
            if _clash(a, ba, sa, ea, b, bb, sb, eb):
                issues.append(f'{_name(a)} overlaps {_name(b)}')
    return issues


# Elements tidy() may move: placed by x and y on the stage (not plotted, not headlines, not connectors).
MOVABLE = {'box', 'pill', 'stamp', 'bubble', 'text', 'counter', 'check', 'cross', 'icon', 'ring', 'bar', 'table', 'grid', 'folds', 'denoise'}
SAFE = (40, 130, 1880, CAPTION_TOP)  # where moved elements must stay: inside the frame and above the captions


def tidy(spec):
    """Move overlapping elements apart, keeping each as close to where it was written as possible.

    For each clash the element that appears later (or, at the same moment, the smaller one) moves to the
    nearest free spot inside the frame and above the captions, in steps of 20 px. Arrows and movers that
    name it by id follow, since they connect to its new edge. Returns (spec, notes) with one note per move;
    clashes with no free spot nearby are left for layout_issues to report.
    """
    rows = spec['elements']
    notes = []
    for _ in range(3):  # a move can uncover another clash; a few passes settle it
        moved = False
        shown = _shown(rows)
        for i, (a, ba, sa, ea) in enumerate(shown):
            for b, bb, sb, eb in shown[i + 1:]:
                if not _clash(a, ba, sa, ea, b, bb, sb, eb):
                    continue
                area = lambda box: (box[2] - box[0]) * (box[3] - box[1])
                order = sorted([(a, ba, sa), (b, bb, sb)], key=lambda r: (r[2], -area(r[1])), reverse=True)
                for row, box, _ in order:
                    if row['type'] not in MOVABLE or 'plot' in row or 'x' not in row or 'y' not in row or 'moveTo' in row:
                        continue
                    spot = _free_spot(row, box, rows)
                    if spot:
                        dx, dy = spot
                        row['x'], row['y'] = row['x'] + dx, row['y'] + dy
                        direction = ('down' if dy > 0 else 'up') if abs(dy) >= abs(dx) else ('right' if dx > 0 else 'left')
                        other = b if row is a else a
                        notes.append(f'moved {_name(row)} {round(max(abs(dx), abs(dy)))} px {direction} so it clears {_name(other)}')
                        moved = True
                        break
                if moved:
                    break
            if moved:
                break
        if not moved:
            break
    return spec, notes


def _free_spot(row, box, rows):
    """The smallest (dx, dy) that clears every element shown with this one and stays in the safe area, or None."""
    x0, y0, x1, y1 = box
    for distance in range(20, 421, 20):
        for dx, dy in ((0, distance), (0, -distance), (distance, 0), (-distance, 0)):
            nb = (x0 + dx, y0 + dy, x1 + dx, y1 + dy)
            if nb[0] < SAFE[0] or nb[1] < SAFE[1] or nb[2] > SAFE[2] or nb[3] > SAFE[3]:
                continue
            trial = {**row, 'x': row['x'] + dx, 'y': row['y'] + dy}
            mine = (trial, nb, (row['at'], row.get('delay', 0)), (row['out']['at'], row['out'].get('delay', 0)) if 'out' in row else (10**6, 0))
            if not any(_clash(*mine, other, ob, so, eo) for other, ob, so, eo in _shown([r for r in rows if r is not row])):
                return dx, dy
    return None


# Labels worth pointing at when the narrator says them. Headlines, quotes (bubbles), stamps and moving
# packets already draw the eye on their own; a title-size text is the scene's heading.
SPOKEN_FIELDS = {'box': ('text', 'sub'), 'pill': ('text',), 'ring': ('text',), 'bar': ('text',), 'arrow': ('label',),
                 'bracket': ('label',), 'text': ('text',), 'icon': ('name',)}
FILLER = set('a an the of to in on for and or with by is are be its it this that from as at your you'.split())
SPOKEN_GAP = 2.5        # seconds between two glows of one element
SPOKEN_LIMIT = 3        # glows per element per scene
SPOKEN_SETTLE = 1.0     # an element that has just appeared is already being looked at


def _key_words(label):
    """The words a narrator would say to mean this label ("Learning rate" -> learning, rate), or None."""
    words = [w for w in (re.sub(r'\W', '', w).casefold() for w in re.split(r'[\s/-]+', label)) if w and w not in FILLER]
    return words if 1 <= len(words) <= 3 and not all(w.isdigit() for w in words) else None


def _said(spoken, key):
    """Indexes in the spoken words where `key` is said, allowing a plural or possessive ending."""
    def same(heard, word):
        return heard == word or heard.startswith(word) and heard[len(word):] in ('s', 'es')
    return [i for i in range(len(spoken) - len(key) + 1) if all(same(spoken[i + j], word) for j, word in enumerate(key))]


def spoken_highlights(elements, beats):
    """Times at which each visible element is named in the narration: the moments to make it glow.

    One spoken moment that names more than two elements is ambiguous ("input" with three input
    boxes), so none of them glow for it."""
    words = [w for beat in beats for w in beat.get('words') or []]
    spoken = [re.sub(r'\W', '', w['text']).casefold() for w in words]
    moments = {}   # word index -> elements named there
    for row in elements:
        for field in SPOKEN_FIELDS.get(row['type'], ()):
            key = isinstance(row.get(field), str) and _key_words(row[field])
            if not key or row['type'] == 'text' and row.get('size') == 'title':
                continue
            for i in _said(spoken, key):
                start = words[i]['start']
                if start >= row['t'] + SPOKEN_SETTLE and start < row.get('tOut', math.inf) - .3:
                    moments.setdefault(i, []).append(row)
    for i, named in sorted(moments.items()):
        named = list({id(r): r for r in named}.values())
        if len(named) > 2:
            continue
        for row in named:
            times = row.setdefault('tSpoken', [])
            start = round(max(0, words[i]['start'] - .2), 3)
            if len(times) < SPOKEN_LIMIT and (not times or start - times[-1] >= SPOKEN_GAP) and abs(start - row.get('tPulse', -99)) >= SPOKEN_GAP:
                times.append(start)
    return elements


BREATH, MAX_BREATH = .3, 1.2    # seconds between items that were set to appear together, and the most added


def breathe(elements, beats):
    """Three or more labelled items arriving less than BREATH apart come in BREATH apart instead, so the
    eye can take each in (at most MAX_BREATH later). Arrows and movers wait for the items they join;
    every item keeps at least 0.6 s on screen before its exit or the end of the scene."""
    end = beats[-1]['end'] if beats else math.inf
    labelled = sorted((row for row in elements if row['type'] in ('box', 'pill', 'ring', 'bar', 'text')
                       and str(row.get('text') or '').strip() and row.get('size') != 'title'), key=lambda row: row['t'])
    runs, moved = [], {}
    for row in labelled:  # runs of items each arriving less than BREATH after the one before
        if runs and row['t'] - runs[-1][-1]['t'] < BREATH:
            runs[-1].append(row)
        else:
            runs.append([row])
    for run in runs:
        if len(run) < 3:
            continue
        start = run[0]['t']
        for k, row in enumerate(run[1:], 1):
            latest = min(row.get('tOut', math.inf), end) - .6
            later = min(max(row['t'], start + min(k * BREATH, MAX_BREATH)), latest)
            if later > row['t']:
                row['t'] = round(later, 3)
                if row.get('id'):
                    moved[row['id']] = row['t']
    for row in elements:
        if row['type'] in ('arrow', 'mover'):
            ends = [moved[e] for e in (row.get('from'), row.get('to')) if isinstance(e, str) and e in moved]
            if ends and max(ends) + .1 > row['t']:
                row['t'] = round(min(max(ends) + .1, end - .3), 3)
    return elements


def timed(spec, beats):
    """Replace sentence cues with seconds from the scene start, landing on spoken words when named."""
    def moment(at, delay, word=None):
        beat = beats[min(at, len(beats) - 1)]
        spoken = None
        if word:
            target = re.sub(r'\W', '', word).casefold()
            spoken = next((w['start'] for w in beat.get('words') or [] if re.sub(r'\W', '', w['text']).casefold().startswith(target)), None)
        return round(cue_time(beat, spoken) + delay, 3)
    elements = []
    for row in spec['elements']:
        timed_row = {k: v for k, v in row.items() if k not in ('at', 'delay', 'word', 'out', 'pulse', 'moveTo', 'dim', 'trace', 'window', 'reveal', 'flow', 'verdict')}
        if 'trace' in row:
            timed_row['trace'] = {'t': moment(row['trace']['at'], row['trace']['delay']), 'path': row['trace']['path']}
        if 'verdict' in row:
            timed_row['verdict'] = {**{k: v for k, v in row['verdict'].items() if k not in ('at', 'delay')}, 't': moment(row['verdict']['at'], row['verdict']['delay'])}
        for action in ('window', 'reveal', 'flow'):
            if action in row:
                timed_row[action] = {**{k: v for k, v in row[action].items() if k not in ('at', 'delay')},
                                     't': moment(row[action]['at'], row[action]['delay'])}
        timed_row['t'] = moment(row['at'], row['delay'], row.get('word'))
        if row['type'] == 'clusters':
            # Every K-means step must finish while its sentence is still on screen: shorten the steps to fit.
            points = len(row['data'])
            start = timed_row['t'] + .4 + points * min(.05, 1 / max(1, points)) + .9
            room = beats[-1]['end'] - start - .4
            timed_row['dur'] = round(max(.7, min(row.get('dur', 1.6), room / max(1, len(row['steps'])))), 3)
        if 'out' in row:
            timed_row['tOut'] = moment(row['out']['at'], row['out']['delay'])
        if 'pulse' in row:
            timed_row['tPulse'] = moment(row['pulse'], 0)
        if 'moveTo' in row:
            move = row['moveTo']
            timed_row['move'] = {'t': moment(move['at'], move['delay']), 'x': move['x'], 'y': move['y'], 'dur': move['dur']}
        if 'dim' in row:
            timed_row['tDim'] = moment(row['dim']['at'], row['dim']['delay'])
        elements.append(timed_row)
    result = {'elements': spoken_highlights(breathe(elements, beats), beats)}
    if spec.get('camera'):
        result['camera'] = [{'t': moment(m['at'], m['delay']), 'x': m['x'], 'y': m['y'], 'zoom': m['zoom'], 'dur': m['dur']} for m in spec['camera']]
    return result
