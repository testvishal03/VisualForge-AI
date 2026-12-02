"""Production checks reuse the real parsers; editorial findings cannot override structural errors."""
import json
import math
import re

from backend.schemas.video_schema import words
from backend.services import canvas, seo
from backend.services.director import sentences
from backend.services.prompt_context import topic_profile


def finding(code, path, message, scene=None, severity='error'):
    return {'code': code, 'path': path, 'message': message, 'scene': scene, 'severity': severity}


def cue_indices(spec, count, number, strict):
    """Inspect before legacy validate() clamps cues after users shorten a paragraph."""
    found = []
    def visit(value, path):
        if isinstance(value, dict):
            for key, child in value.items():
                if key in {'at', 'pulse'} and (type(child) is not int or not 0 <= child < count):
                    found.append(finding('sentence_index', path + '.' + key,
                        f'Use a zero-based sentence index from 0 to {count-1}.', number, 'error' if strict else 'warning'))
                elif isinstance(child, (dict, list)):
                    visit(child, path + '.' + key)
        elif isinstance(value, list):
            for index, child in enumerate(value):
                visit(child, path + '.' + str(index))
    visit(spec, f'scenes.{number}.visual')
    return found


def timing_issues(spec, parts, number, beats=None):
    """Check exact word cues and measured operation lifetimes, including question pauses in beats."""
    found = []
    for i, row in enumerate(spec['elements']):
        cue = row.get('word')
        if cue and re.sub(r'\W', '', cue).casefold() not in {
                re.sub(r'\W', '', w).casefold() for w in parts[row['at']].split()}:
            found.append(finding('missing_word_cue', f'scenes.{number}.visual.elements.{i}.word',
                                 f'The cue word "{cue}" is absent from sentence {row["at"]}.', number))
    if not beats:
        return found
    if len(beats) != len(parts):
        return found + [finding('sentence_timing', f'scenes.{number}.beats',
                                 'Measured sentence count does not match the narration.', number)]
    previous_end = 0
    for beat in beats:
        start, stop = beat.get('start'), beat.get('end')
        if (type(start) not in (int, float) or type(stop) not in (int, float) or
                not math.isfinite(start) or not math.isfinite(stop) or start < previous_end or stop <= start):
            return found + [finding('sentence_timing', f'scenes.{number}.beats',
                                     'Measured sentence intervals must be finite, positive, and ordered.', number)]
        previous_end = stop
    end = beats[-1]['end']
    timed = canvas.timed(spec, beats)
    ids = {r['id']: r for r in timed['elements'] if r.get('id')}
    for i, row in enumerate(timed['elements']):
        path = f'scenes.{number}.visual.elements.{i}'
        source = spec['elements'][i]
        if row['t'] >= beats[source['at']]['end'] + .001:
            found.append(finding('sentence_overrun', path + '.delay',
                                 'Element reveal lands after its assigned spoken sentence.', number))
        if row['t'] >= end:
            found.append(finding('late_reveal', path, 'Element appears after narration finishes.', number))
        if row.get('tOut', end) < row['t']:
            found.append(finding('invalid_lifetime', path + '.out', 'Element disappears before appearing.', number))
        if row['type'] == 'mover':
            finish = row['t'] + row.get('dur', 1)
            for endpoint in ('from', 'to'):
                target = ids.get(row[endpoint]) if isinstance(row[endpoint], str) else None
                if target and (target['t'] > row['t'] + .001 or target.get('tOut', end) < finish - .001):
                    found.append(finding('endpoint_visibility', path + '.' + endpoint,
                                         'A mover endpoint must remain visible for its entire journey.', number))
            if finish > min(end, row.get('tOut', end)) + .001:
                found.append(finding('animation_overrun', path + '.dur', 'Mover finishes after its scene or exit.', number))
        move = row.get('move')
        if move and move['t'] + move['dur'] > min(end, row.get('tOut', end)) + .001:
            found.append(finding('animation_overrun', path + '.moveTo', 'Object movement finishes after its scene or exit.', number))
        for action in ('move', 'flow', 'trace', 'window', 'reveal'):
            if row.get(action, {}).get('t', 0) >= end:
                found.append(finding('late_action', path + '.' + action, 'Action starts after narration finishes.', number))
            authored = source.get('moveTo' if action == 'move' else action)
            if authored and row.get(action, {}).get('t', 0) >= beats[authored['at']]['end'] + .001:
                found.append(finding('sentence_overrun', path + '.' + action,
                                     'Action starts after its assigned spoken sentence.', number))
    for i, move in enumerate(timed.get('camera', [])):
        if move['t'] + move['dur'] > end + .001:
            found.append(finding('camera_overrun', f'scenes.{number}.visual.camera.{i}',
                                 'Camera transition finishes after narration.', number))
    return found


def publishing_issues(block, count, durations=None, strict=False):
    found = []
    for field in ('thumbnail', 'hook'):
        ref = block.get(field, {}).get('scene')
        if ref is not None and (type(ref) is not int or not 1 <= ref <= count):
            found.append(finding('scene_reference', 'publish.' + field + '.scene',
                                 f'Publishing scene references must be from 1 to {count}.'))
    for i, short in enumerate(block.get('shorts', [])):
        refs = short['scenes']
        if any(n > count for n in refs):
            found.append(finding('scene_reference', f'publish.shorts.{i}.scenes', 'Short refers to a scene outside this episode.'))
        elif durations:
            seconds = sum(durations[n - 1] + .5 for n in refs)
            if not 15 <= seconds <= 60:
                found.append(finding('short_duration', f'publish.shorts.{i}',
                                     f'This Short runs {seconds:.1f} seconds; select 15–60 seconds of consecutive scenes.'))
    if block.get('parts'):
        from backend.services.sections import validate
        try:
            validate(block['parts'], count)
        except ValueError as exc:
            found.append(finding('chapter_references', 'publish.parts', str(exc)))
    if strict:
        for field in ('titles', 'description', 'tags', 'hashtags', 'thumbnail', 'hook', 'parts'):
            if not block.get(field):
                found.append(finding('missing_metadata', 'publish.' + field, 'Required production metadata is missing.'))
        if len(block.get('titles', [])) != 5:
            found.append(finding('title_count', 'publish.titles', 'Provide exactly five title options.'))
        for i, title in enumerate(block.get('titles', [])):
            if not 45 <= len(title) <= 60:
                found.append(finding('title_length', f'publish.titles.{i}', 'Production titles should have 45–60 characters.'))
        if not 150 <= len(words(block.get('description', ''))) <= 300:
            found.append(finding('description_length', 'publish.description', 'Provide a 150–300-word description.'))
        tags = block.get('tags', [])
        if not 15 <= len(tags) <= 25 or seo.tags_length(tags) > seo.TAGS_LIMIT:
            found.append(finding('tag_budget', 'publish.tags', 'Provide 15–25 tags within the total 500-character limit.'))
        if len(block.get('hashtags', [])) != 3:
            found.append(finding('hashtag_count', 'publish.hashtags', 'Provide exactly three hashtags.'))
        if len(block.get('hook', {}).get('line', '').split()) > 12:
            found.append(finding('hook_length', 'publish.hook.line', 'Keep the production hook to at most 12 words.'))
        if not 2 <= len(block.get('thumbnail', {}).get('text', '').split()) <= 4:
            found.append(finding('thumbnail_length', 'publish.thumbnail.text', 'Use 2–4 thumbnail words.'))
    return found


def validate_production(text, topic='', *, strict=False, measured=None):
    """Compatibility mode reports new style constraints as warnings; strict mode is for new production."""
    normalized = canvas.normalize_blocks(text)
    blocks = list(seo.FENCE.finditer(normalized))
    found = []
    rest, publish, error = seo.extract(normalized)
    if error:
        found.append(finding('publish_schema', 'publish', error))
    if strict and len(blocks) != 1:
        found.append(finding('publish_pairing', 'publish', 'A production script needs exactly one final publish block.'))
    if blocks and normalized[blocks[-1].end():].strip():
        found.append(finding('publish_position', 'publish', 'The publish block must be last.'))
    narration, specs, problems = canvas.extract(rest)
    parts = [p.strip() for p in re.split(r'\n\s*\n', narration) if p.strip()]
    for scene, message in problems:
        found.append(finding('visual_json', f'scenes.{scene}.visual', message, scene))
    if len(canvas.FENCE.findall(rest)) > sum(spec is not None for spec in specs) + len(problems):
        found.append(finding('visual_pairing', 'scenes', 'A paragraph has multiple visual blocks; keep exactly one per paragraph.'))
    if not 1 <= len(parts) <= 120:
        found.append(finding('scene_count', 'scenes', 'Use 1–120 nonempty narration paragraphs.'))
    if parts:
        from backend.services.director import script_to_video
        try:
            script_to_video(topic or 'Educational lesson', narration, keep_paragraphs=True)
        except ValueError as exc:
            found.append(finding('narration_schema', 'scenes', str(exc)))
    prior = {}
    previous = []
    from backend.services.canvas_quality import issues as animation_review
    editorial = []
    for n, paragraph in enumerate(parts, 1):
        path = f'scenes.{n}'
        count = len(words(paragraph))
        if not 1 <= count <= 60:
            found.append(finding('paragraph_length', path + '.narration', 'Narration paragraphs must contain 1–60 words.', n))
        phrasing = sentences(paragraph)
        level = 'error' if strict else 'warning'
        if not 2 <= len(phrasing) <= 4:
            found.append(finding('sentence_count', path + '.narration', 'Aim for 2–4 sentences per paragraph.', n, level))
        if any(len(words(p)) > 25 for p in phrasing):
            found.append(finding('sentence_length', path + '.narration', 'Keep spoken sentences to at most 25 words.', n, level))
        if re.search(r'```|^#{1,6}\s|\*\*|\[VISUAL', paragraph):
            found.append(finding('narration_format', path + '.narration', 'Narration must be plain spoken text.', n))
        spec = specs[n - 1] if n <= len(specs) else None
        if not spec:
            if strict:
                found.append(finding('visual_pairing', path + '.visual', 'Every paragraph needs one visual block.', n))
            previous = []
            prior = {}
            continue
        try:
            found.extend(cue_indices(spec, len(phrasing), n, strict))
            clean = canvas.validate(spec, phrasing)
        except ValueError as exc:
            found.append(finding('visual_schema', path + '.visual', str(exc), n))
            previous = []
            prior = {}
            continue
        timing = timing_issues(clean, phrasing, n, (measured or {}).get(n))
        if not strict and not measured:
            timing = [{**r, 'severity': 'warning'} for r in timing]
        found.extend(timing)
        for message in canvas.layout_issues(clean):
            found.append(finding('canvas_geometry', path + '.visual', message, n,
                                 'error' if strict and ('edge of the frame' in message or 'caption bar' in message) else 'warning'))
        for row in clean['elements']:
            if row.get('id') in prior and prior[row['id']] != row['type']:
                found.append(finding('persistent_type', path + '.visual.' + row['id'],
                                     'A continuing element id changes type; use a new id for a new object.', n, level))
        prior = {r['id']: r['type'] for r in clean['elements'] if r.get('id') and not r.get('out')}
        editorial.extend(animation_review(clean, phrasing, n, previous))
        from backend.services.visual_clarity import issues as clarity_review
        editorial.extend({'scene': n, 'code': 'visual_clarity', 'severity': 'warning', 'message': r['message']}
                         for r in clarity_review(clean, phrasing, n))
        previous.append(clean)
    if publish:
        # Inspect the original metadata too: legacy normalization may shorten tags or hashtags.
        original = json.loads(blocks[0][1]) if blocks else publish
        durations = [measured[n][-1]['end'] for n in range(1, len(parts)+1)] if measured and all(measured.get(n) for n in range(1,len(parts)+1)) else None
        found.extend(publishing_issues(publish, len(parts), durations, strict))
        if strict and (not 15 <= len(original.get('tags', [])) <= 25 or
                       seo.tags_length(original.get('tags', [])) > 500 or len(original.get('hashtags', [])) != 3):
            found.append(finding('metadata_truncation', 'publish', 'Metadata exceeds production limits before normalization; revise it explicitly.'))
    profile = topic_profile(topic)
    fully_measured = bool(measured) and all(measured.get(n) for n in range(1, len(parts) + 1))
    review = {'method': 'heuristic_checks_and_explicit_human_review', 'factual_accuracy': 'requires_review',
              'beginner_comprehension': 'requires_review', 'educational_completeness': 'requires_review',
              'example_consistency': 'requires_review', 'publishing_claims': 'requires_review',
              'findings': editorial, 'objectives': profile['objectives'] if profile else []}
    review['dimensions'] = [
        {'name': name, 'status': 'requires_review', 'evidence': evidence}
        for name, evidence in (
            ('technical_accuracy', 'Review claims against reliable sources; structural checks cannot establish truth.'),
            ('beginner_comprehension', 'Check that terms and the running example are understandable without prior episodes.'),
            ('educational_completeness', profile['objectives'] if profile else 'Review why, how, use cases, limitations, and recap.'),
            ('narration_quality', {'words': sum(len(words(p)) for p in parts), 'issues': [r for r in found if '.narration' in r['path']]}),
            ('example_consistency', profile['example'] if profile else 'Check names, values, and outcomes across adjacent scenes.'),
            ('visual_relevance', [r for r in editorial if r['code'] == 'visual_clarity']),
            ('mechanism_demonstration', [r for r in editorial if r['code'].startswith('canvas_')]),
            ('animation_synchronization', {'measured': bool(measured), 'issues': [r for r in found if r['code'] in {
                'missing_word_cue', 'sentence_overrun', 'animation_overrun', 'endpoint_visibility', 'camera_overrun', 'sentence_timing'}]}),
            ('mobile_readability', [r for r in found if r['code'] == 'canvas_geometry']),
            ('publishing_quality', [r for r in found if r['path'].startswith('publish')]),
        )]
    return {'valid': not any(r['severity'] == 'error' for r in found), 'issues': found,
            'words': sum(len(words(p)) for p in parts), 'scenes': len(parts),
            'estimated_minutes': round(sum(len(words(p)) for p in parts)/135, 2),
            'timing': 'measured' if fully_measured else 'partial_measurements' if measured else 'word_count_estimate',
            'educational_review': review}
