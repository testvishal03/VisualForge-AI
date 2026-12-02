"""Scene-at-a-time production generation with bounded retries and reusable validated checkpoints."""
import hashlib
import json
from pathlib import Path

from backend.schemas.video_schema import words
from backend.services import canvas, seo
from backend.services.claude_prompt import prompt_layers
from backend.services.director import sentences
from backend.services.json_parser import parse_json_object
from backend.services.prompt_context import PRIORITIES, TEACHING, episode_context, topic_profile
from backend.services.production_validation import validate_production
from backend.services.script_generator import write_json_atomic

LOCAL_TYPES = ['box', 'arrow', 'mover', 'bubble', 'pill', 'text', 'headline', 'compare', 'bracket', 'bar', 'plot', 'dot', 'table']


def scene_response_schema():
    """Project parser capabilities into a generation grammar; validate() remains authoritative."""
    variants = []
    numbers = {'x', 'y', 'w', 'h', 'x1', 'x2', 'r', 'dur', 'curve', 'delay', 'colWidth', 'rowHeight', 'stagger'}
    strings = {'text', 'sub', 'label', 'id', 'word', 'xLabel', 'yLabel'}
    for kind in LOCAL_TYPES:
        required, optional = canvas.TYPES[kind]
        properties = {key: {} for key in required | optional | canvas.COMMON}
        properties['type'] = {'const': kind}
        for key in properties:
            if key in numbers:
                properties[key] = {'type': 'number'}
            elif key in strings:
                properties[key] = {'type': 'string'}
            elif key in {'at', 'pulse'}:
                properties[key] = {'type': 'integer', 'minimum': 0}
            elif key == 'color':
                properties[key] = {'enum': sorted(canvas.COLORS)}
            elif key == 'size' and kind == 'text':
                properties[key] = {'enum': sorted(canvas.SIZES)}
        variants.append({'type': 'object', 'properties': properties,
                         'required': ['type', *sorted(required)], 'additionalProperties': False})
    return {'type': 'object', 'properties': {'narration': {'type': 'string', 'minLength': 1, 'maxLength': 600},
            'visual': {'type': 'object', 'properties': {'elements': {'type': 'array', 'minItems': 1,
                'maxItems': canvas.MAX_ELEMENTS, 'items': {'anyOf': variants}}, 'camera': {'type': 'array'}},
                'required': ['elements'], 'additionalProperties': False}},
            'required': ['narration', 'visual'], 'additionalProperties': False}


def canvas_contract():
    """A compact capability view derived from the actual parser for a 4096-token local context."""
    return ('Canvas is {"elements":[...]}. Each element has "type", zero-based "at", optional "id", '
            '"delay", "word", "out":{"at":sentence}, "pulse":sentence, '
            '"moveTo":{"at":sentence,"x":number,"y":number,"dur":seconds}, "dim":{"at":sentence}. '
            'Use typing:true only on bubble/text. Include referenced endpoints in this block. '
            'Keep objects within x80–1840,y140–930 on a 1920x1080 canvas. '
            'On text elements size is one of ' + ', '.join(sorted(canvas.SIZES)) + ', never a number. '
            'Box x/y is the centre; bubble, bar and table x/y is the top-left. '
            'Arrow/mover from/to is an existing id or [x,y]. Box fill is panel, tint, solid or none. '
            'Colours: ' + ', '.join(sorted(canvas.COLORS)) + '\n' +
            '\n'.join(f'{k}: required {sorted(canvas.TYPES[k][0])}; optional {sorted(canvas.TYPES[k][1])}' for k in LOCAL_TYPES))


def generate_episode(topic, output, engine, *, minutes=7, playlist=None, topics=(), series=None, attempts=2, on_progress=None):
    """Create a separate draft; never attach it to a workspace or approve/overwrite an existing episode."""
    if not 1 <= attempts <= 3 or not .5 <= minutes <= 60:
        raise ValueError('Use 1–3 attempts and 0.5–60 target minutes.')
    output = Path(output)
    if output.exists():
        raise ValueError('Choose a new output path; existing scripts are preserved.')
    checkpoints = output.parent / (output.stem + '-checkpoints')
    profile = topic_profile(topic)
    layers = prompt_layers(topic, minutes, playlist, topics, series=series)
    # Keep renderer capabilities authoritative; give the small model a useful subset per scene.
    capabilities = canvas_contract()
    history = []

    def ask(key, prompt, validate, tokens=1500):
        if on_progress:
            on_progress('Production stage: ' + key)
        digest = hashlib.sha256((prompt + repr(getattr(engine, 'cache_identity', 'unknown'))).encode()).hexdigest()[:16]
        file = checkpoints / f'{key}-{digest}.json'
        if file.is_file():
            try:
                candidate = json.loads(file.read_text(encoding='utf-8'))
                validate(candidate)
                history.append({'target': key, 'status': 'reused'})
                return candidate
            except (OSError, ValueError, KeyError, TypeError):
                pass
        error = ''
        for attempt in range(attempts):
            try:
                repair = '\nRepair only this response. Validation error: ' + error if error else ''
                if key.startswith('scene-') and hasattr(engine, 'generate_json'):
                    raw = engine.generate_json(prompt + repair, max_new_tokens=tokens, temperature=0,
                                               schema=scene_response_schema())
                else:
                    raw = engine.generate(prompt + repair, max_new_tokens=tokens, temperature=0)
                checkpoints.mkdir(parents=True, exist_ok=True)
                (checkpoints / f'{key}-attempt-{attempt+1}.txt').write_text(raw, encoding='utf-8')
                candidate = parse_json_object(raw)
                validate(candidate)
                write_json_atomic(file, candidate)
                history.append({'target': key, 'status': 'generated', 'attempt': attempt + 1})
                return candidate
            except (ValueError, KeyError, TypeError) as exc:
                error = str(exc)[:1500]
                history.append({'target': key, 'status': 'invalid', 'attempt': attempt + 1, 'error': error})
                if on_progress:
                    on_progress(f'{key} validation attempt {attempt+1}: {error}')
        raise ValueError(f'{key}: no valid result after {attempts} attempts. {error}')

    target_words = round(minutes * 135)
    count = min(120, max(3, round(target_words / 43)))
    if profile and count == len(profile['sequence']):
        sequence = profile['sequence']
    else:
        def outline_valid(data):
            if set(data) != {'points'} or not isinstance(data['points'], list) or len(data['points']) != count or any(not isinstance(x, str) or not x.strip() for x in data['points']):
                raise ValueError(f'Return exactly {count} distinct teaching points in {{"points":[...]}}.')
            if len(set(data['points'])) != count:
                raise ValueError('Teaching points must be distinct.')
        sequence = ask('outline', f'{PRIORITIES}\n{TEACHING}\nTopic: {topic}\n{layers["series"]}\n{episode_context(topic, compact=True)}\n'
                       f'Plan {count} teaching points for {minutes} minutes. Return JSON {{"points":["one specific teaching point",...]}}.', outline_valid)['points']
    accepted = []
    preferred = max(20, min(55, round(target_words / count)))
    try:
        for i, point in enumerate(sequence, 1):
            previous = accepted[-1]['narration'] if accepted else ''
            prompt = f'''Write scene {i} of {len(sequence)} for an educational video about {topic}.
{PRIORITIES}
{TEACHING}
{layers['series']}
{episode_context(topic, compact=True)}
Current teaching point: {point}
Previous narration: {previous}
Return one JSON object with ONLY "narration" and "visual". Write 2–4 spoken sentences,
about {preferred} words, never over 60 words, at most 25 words per sentence. Explain new terms.
Use one example consistently. No channel greeting or CTA: the app adds narrated bookends.
The first scene raises the question; the final scene resolves it before a short next-topic bridge.
"visual" is {{"elements":[...]}}. Use these renderer types, each with "type", zero-based "at",
optional "id", "delay", "word", "out":{{"at":sentence}}, "pulse":sentence,
"moveTo":{{"at":sentence,"x":number,"y":number,"dur":seconds}}, "dim":{{"at":sentence}},
or "typing":true (bubble/text only). Coordinates are 1920x1080; keep objects inside x80–1840,
y140–930, clear of captions. Use short labels and colours {sorted(canvas.COLORS)}.
Use stable ids across scenes, but include every referenced arrow/mover endpoint in this block.
Show a process with moving data or an object changing state; a static arrow alone does not show transfer.
Never force a comparison winner. Never invent measured scores. Keep quoted passages readable.
Supported fields for this production pass:
{capabilities}
Return JSON only.'''

            def scene_valid(data):
                if not isinstance(data, dict) or set(data) != {'narration', 'visual'} or not isinstance(data['narration'], str):
                    raise ValueError('Return only narration (text) and visual (object).')
                # Run the actual production validators, without requiring publishing mid-generation.
                sample = '\n\n'.join(s['narration'] + '\n\n```visual\n' + json.dumps(s['visual']) + '\n```'
                                       for s in [*accepted, data])
                report = validate_production(sample, topic, strict=True)
                errors = [r for r in report['issues'] if r['severity'] == 'error' and not r['path'].startswith('publish')]
                if errors:
                    raise ValueError('; '.join(r['path'] + ': ' + r['message'] for r in errors))
            accepted.append(ask(f'scene-{i}', prompt, scene_valid))
        script = '\n\n'.join(s['narration'] + '\n\n```visual\n' + json.dumps(s['visual'], ensure_ascii=False, indent=2) + '\n```' for s in accepted)
        metadata_rules = layers['master'].split('PUBLISHING (YouTube title, description and tags)', 1)[-1]
        # Metadata uses concise scene summaries rather than full visual JSON to fit the local context.
        summaries = '\n'.join(f'{i}: {sentences(s["narration"])[0]}' for i, s in enumerate(accepted, 1))
        def metadata_valid(block):
            seo.validate(block)
            candidate = script + '\n\n```publish\n' + json.dumps(block) + '\n```'
            report = validate_production(candidate, topic, strict=True)
            errors = [r for r in report['issues'] if r['severity'] == 'error']
            if errors:
                raise ValueError('; '.join(r['path'] + ': ' + r['message'] for r in errors))
        publishing = ask('publish', f'{metadata_rules}\nEpisode scenes (one-based):\n{summaries}\nReturn the publish JSON object only, without fences.', metadata_valid, 2200)
        text = script + '\n\n```publish\n' + json.dumps(publishing, ensure_ascii=False, indent=2) + '\n```\n'
        report = validate_production(text, topic, strict=True)
        # Write only complete, structurally valid episodes. Checkpoints survive a failed final stage.
        output.parent.mkdir(parents=True, exist_ok=True)
        if output.exists():
            raise ValueError('Choose a new output path; existing scripts are preserved.')
        with output.open('x', encoding='utf-8') as stream:
            stream.write(text)
        return report
    finally:
        write_json_atomic(checkpoints / 'generation-report.json', {'topic': topic, 'target_minutes': minutes,
                          'target_words': target_words, 'attempts': history, 'accepted_scenes': len(accepted)})
