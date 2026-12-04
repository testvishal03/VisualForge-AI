"""A source-linked, narrated opening preview and explicit approval before full export."""
import copy
import math
import re

from backend.services.run_state import fingerprint
from backend.services.script_generator import write_json_atomic


def key(jobs, project):
    return fingerprint(['opening-v1', jobs.output_key(project, profile='draft'), jobs.lexicon(project['id'])])


def ready(jobs, project):
    record = project.get('opening_render')
    return bool(record and record.get('key') == key(jobs, project) and jobs.artifact_intact(project, record))


def approved(jobs, project):
    record = project.get('opening_render') or {}
    return bool(ready(jobs, project) and project.get('opening_approved') ==
                {'key': record['key'], 'sha256': record['sha256']})


def require(jobs, project):
    if project.get('source', {}).get('opening_review_required') and not approved(jobs, project):
        raise ValueError('Preview and approve the current opening before rendering the full video.')


def approve(jobs, project, preview_key):
    if not ready(jobs, project) or preview_key != project['opening_render']['key']:
        raise ValueError('The opening preview changed or is missing. Preview it again before approving.')
    project = copy.deepcopy(project)
    project['opening_approved'] = {'key': preview_key, 'sha256': project['opening_render']['sha256']}
    project['revision'] += 1
    write_json_atomic(jobs.store.folder(project['id'])/'project.json', project)
    return project


def document(jobs, project):
    """A contiguous prefix, including chapter boundaries; never sample unrelated scenes."""
    if 'long_video' in project:
        from backend.services.long_video import chapters_store
        store = chapters_store(jobs.store, project)
        documents = [store.load(c['id'])['document'] for c in project['long_video']['chapters']]
        if not documents or any(not d for d in documents):
            raise ValueError('Prepare every chapter script before previewing the opening.')
        result = {**copy.deepcopy(documents[0]), 'scenes': []}
    else:
        documents = [project.get('document')]
        if not documents[0]:
            raise ValueError('Prepare a script before previewing the opening.')
        result = {**copy.deepcopy(documents[0]), 'scenes': []}
    elapsed = 0
    for doc in documents:
        for row in doc['scenes']:
            result['scenes'].append(copy.deepcopy(row))
            elapsed += len(row['narration'].split()) / 135 * 60 + .5
            # Extra headroom allows measured speech to select a complete-scene minute.
            if elapsed >= 90:
                return result
    return result


def trim(data):
    """Keep whole scenes until the first minute, using actual speech and intro duration."""
    from backend.services.bookends import seconds
    elapsed = seconds(data['style'], 'intro')
    selected = []
    for scene in data['scenes']:
        selected.append(scene)
        elapsed += math.ceil((scene['duration'] + .5) * 30) / 30
        if elapsed >= 60:
            break
    data['scenes'] = selected
    return round(elapsed, 3)


def present(jobs, project):
    record = project.get('opening_render') or {}
    current = ready(jobs, project) if record else False
    return {'required': bool(project.get('source', {}).get('opening_review_required')),
            'approved': approved(jobs, project) if current else False,
            'key': record.get('key') if current else None,
            'url': f"/media/{project['id']}/opening?v={record['key']}" if current else None,
            'seconds': record.get('seconds') if current else None,
            'notes': record.get('notes', []) if current else []}


def notes(doc):
    """Advisory observations, not claims about educational accuracy or channel growth."""
    from backend.services.visual_storytelling import plan_document
    first = doc['scenes'][0]['narration']
    result = ['Check that the opening delivers the promise made by your title and thumbnail.',
              'Listen for clear pronunciation and check that each visual appears with its explanation.']
    if re.match(r'\s*(hello|hi everyone|welcome|please subscribe|like and subscribe)\b', first, re.I):
        result.append('The opening starts with a greeting or CTA. Consider demonstrating the problem first.')
    result.extend(f"Scene {w['scene']}: {w['message']}" for w in plan_document(doc)['warnings'][:4])
    return result


def preview(jobs, project, folder):
    if ready(jobs, project):
        jobs.state.update(result_kind='opening_review', message='Current opening preview ready for review.')
        return
    sample = copy.deepcopy(project)
    sample.pop('long_video', None)
    sample['document'] = document(jobs, project)
    sample['topic'] = sample['document']['topic']
    sample['_opening_key'] = key(jobs, project)
    if 'long_video' in project:
        from backend.services.long_video import nested_jobs
        nested = nested_jobs(jobs, project)
        first = nested.store.load(project['long_video']['chapters'][0]['id'])
        sample['_opening_style'] = nested.workspaces.style(first['id'])
        sample['source'] = first.get('source', {})
    # Internal render action uses the real narration, authored visuals and workspace style.
    jobs._perform(sample, 'opening_sample', None, '', folder)
    jobs.state.update(result_kind='opening_review', message='Opening preview ready. Watch it, revise if needed, then approve the full render.')
