"""Bounded, isolated repair of generated scene or publishing blocks, with full revalidation."""
import json
import re

from backend.services import canvas, seo
from backend.services.production_validation import validate_production


def repair_production(text, regenerate, topic='', *, attempts=2, strict=True, measured=None):
    """`regenerate(request)` returns one replacement object, never an entire episode.

    Publishing replacements are JSON objects; visual replacements are canvas specs. Narration
    replacements contain `narration` and `visual` so sentence cues are repaired together.
    Unaffected spans are preserved, and a failed candidate is never accepted as the final script.
    """
    if type(attempts) is not int or not 0 <= attempts <= 3:
        raise ValueError('Repair attempts must be between 0 and 3.')
    current = canvas.normalize_blocks(text)
    history = []
    if current != text:
        history.append({'action': 'normalize_chat_format', 'message': 'Normalized copied chat fences and formatting.'})
    for attempt in range(1, attempts + 1):
        report = validate_production(current, topic, strict=strict, measured=measured)
        errors = [r for r in report['issues'] if r['severity'] == 'error']
        if not errors:
            break
        targets = {}
        for issue in errors:
            kind = 'publish' if issue['path'].startswith('publish') else 'scene' if issue['path'].endswith('.narration') else 'visual'
            if kind != 'publish' and not issue.get('scene'):
                continue
            targets.setdefault((kind, issue.get('scene')), []).append(issue)
        # Narration changes invalidate that scene's cues; repair that pair once, rather than twice.
        for kind, number in list(targets):
            if kind == 'visual' and ('scene', number) in targets:
                targets[('scene', number)].extend(targets.pop((kind, number)))
        changed = False
        for (kind, number), problems in targets.items():
            visual_blocks = list(canvas.FENCE.finditer(current))
            publishing = list(seo.FENCE.finditer(current))
            rest, _, _ = seo.extract(current)
            narration, _, _ = canvas.extract(rest)
            paragraphs = [p.strip() for p in re.split(r'\n\s*\n', narration) if p.strip()]
            if kind == 'publish':
                if len(publishing) > 1:
                    history.append({'attempt': attempt, 'target': kind, 'status': 'unresolved', 'reason': 'Multiple publishing blocks require an explicit choice.'})
                    continue
                block = publishing[0] if publishing else None
                start, end = (block.start(), block.end()) if block else (len(current), len(current))
                original = block[1] if block else ''
            else:
                # Align blocks by the paragraph count before them, allowing missing visual blocks.
                block = next((b for b in visual_blocks if len([
                    p for p in re.split(r'\n\s*\n', canvas.FENCE.sub('', current[:b.start()]).strip()) if p.strip()]) == number), None)
                if not block or number > len(paragraphs):
                    history.append({'attempt': attempt, 'target': kind, 'scene': number, 'status': 'unresolved', 'reason': 'A missing or ambiguous scene block needs manual repair.'})
                    continue
                start, end, original = block.start(), block.end(), block[1]
                if kind == 'scene':
                    prefix = current[:start].rstrip()
                    start = prefix.rfind('\n\n') + 2 if '\n\n' in prefix else 0
            request = {'kind': kind, 'scene': number, 'errors': problems, 'original': original,
                       'narration': paragraphs[number-1] if number else None,
                       'previous_narration': paragraphs[number-2] if number and number > 1 else None,
                       'next_narration': paragraphs[number] if number and number < len(paragraphs) else None,
                       'instruction': 'Repair only this target. Preserve the example, values, identity, and meaning. Return one JSON object.'}
            try:
                replacement = regenerate(request)
                if isinstance(replacement, str):
                    from backend.services.json_parser import parse_json_object
                    replacement = parse_json_object(replacement)
                if kind == 'publish':
                    seo.validate(replacement)
                    encoded = '\n\n```publish\n' + json.dumps(replacement, ensure_ascii=False, indent=2) + '\n```'
                else:
                    spoken = replacement['narration'] if kind == 'scene' else paragraphs[number-1]
                    spec = replacement['visual'] if kind == 'scene' else replacement
                    from backend.services.director import sentences
                    canvas.validate(spec, sentences(spoken))
                    encoded = ('\n\n' + spoken + '\n\n' if kind == 'scene' else '') + '```visual\n' + json.dumps(spec, ensure_ascii=False, indent=2) + '\n```'
                candidate = current[:start] + encoded + current[end:]
                checked = validate_production(candidate, topic, strict=strict, measured=None if kind == 'scene' else measured)
                # Only accept a repair which reduces errors for this target and introduces none elsewhere.
                def scope(r):
                    return r.get('scene') == number if number else r['path'].startswith('publish')
                after = [r for r in checked['issues'] if r['severity'] == 'error']
                outside_before = {(r['path'], r['code']) for r in errors if not scope(r)}
                outside_after = {(r['path'], r['code']) for r in after if not scope(r)}
                if sum(scope(r) for r in after) >= sum(scope(r) for r in errors) or not outside_after <= outside_before:
                    raise ValueError('Replacement does not reduce target errors or introduces errors in another target.')
                current = candidate
                if kind == 'scene':
                    measured = None  # Audio must be generated again after changing narration.
                changed = True
                history.append({'attempt': attempt, 'target': kind, 'scene': number, 'status': 'repaired'})
                errors = after
            except (ValueError, KeyError, TypeError) as exc:
                history.append({'attempt': attempt, 'target': kind, 'scene': number, 'status': 'unresolved', 'reason': str(exc)})
        if not targets:
            break
    report = validate_production(current, topic, strict=strict, measured=measured)
    return {'text': current, 'report': report, 'repairs': history}
