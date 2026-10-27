"""One table for a series: each episode's status, clarity, YouTube state and what needs attention.

Everything comes from what the studio already keeps (project files, the clarity review, upload
records). YouTube numbers are fetched only when asked, in one request for the whole series.
"""
from backend.services.clarity import for_project as clarity_review
from backend.services.script_check import clarity_score
from backend.services.youtube import uploaded


def row(jobs, store, workspace, project_id, status):
    project = store.load(project_id)
    record = uploaded(store.folder(project_id)) or {}
    review = clarity_review(store, workspace, project) if project.get('document') else None
    score = clarity_score(review['issues'], review) if review else None
    render = project.get('render') or project.get('draft_render')
    outdated = bool(render) and not jobs.artifact_ready(project, render)
    youtube = None
    if record.get('video_id'):
        scheduled = record.get('publish_at') and record.get('privacy') == 'private'
        youtube = {'video_id': record['video_id'], 'url': record.get('url'), 'privacy': 'scheduled' if scheduled else record.get('privacy'),
                   'publish_at': record.get('publish_at'), 'views': record.get('views'), 'shorts': len(record.get('shorts') or [])}
    attention = []
    if status == 'Generation failed':
        attention.append('Generation failed: retry it')
    if outdated:
        attention.append('Made before the latest updates: update it')
    if score and score['value'] < 70:
        attention.append(f"Clarity {score['value']}/100: fix the clarity notes")
    if not youtube and status in ('Ready', 'Draft ready'):
        attention.append('Ready but not on YouTube')
    return {'id': project_id, 'title': (project.get('document') or {}).get('title') or project.get('topic'), 'status': status,
            'score': score['value'] if score else None, 'outdated': outdated, 'youtube': youtube, 'attention': attention}


def overview(jobs, store, workspace, statuses, youtube=None):
    """Rows in series order; with `youtube`, current views, likes and comments for every uploaded episode."""
    rows = [row(jobs, store, workspace, pid, statuses.get(pid, 'Draft')) for pid in workspace['episodes']]
    live = None
    if youtube is not None:
        ids = [r['youtube']['video_id'] for r in rows if r['youtube']]
        live = youtube.videos(ids) if ids else {}
        for r in rows:
            if r['youtube']:
                found = live.get(r['youtube']['video_id'])
                if found:
                    r['youtube'].update(views=found['views'], likes=found['likes'], comments=found['comments'], privacy=
                                        'scheduled' if found.get('publish_at') and found['privacy'] == 'private' else found['privacy'])
                else:
                    r['youtube']['missing'] = True
                    r['attention'].append('Deleted on YouTube')
    return {'id': workspace['id'], 'name': workspace['name'], 'rows': rows, 'live': live is not None,
            'counts': {'videos': len(rows), 'on_youtube': sum(bool(r['youtube']) for r in rows),
                       'attention': sum(bool(r['attention']) for r in rows), 'outdated': sum(r['outdated'] for r in rows)}}
