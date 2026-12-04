"""Episode queue: produce several playlist episodes one after another, for example overnight.

Each queued script becomes an episode of its series workspace and is generated automatically
through to the publish kit (video, thumbnail, description, Shorts), where it waits for review.
The queue is a JSON file next to the projects, so it survives restarts; an episode that was
generating when the app closed is marked interrupted and can be retried.
"""
import json
import re
import secrets
import threading
import time

from backend.llm.prompts import normalize_topic
from backend.services.script_generator import write_json_atomic

MAX_ITEMS = 50
MAX_SCRIPT = 200_000
FINISHED = {'complete', 'failed', 'cancelled'}


def start_script_project(store, jobs, *, workspace_id, text, title=None, profile='final', automatic=False, reviewed=False, render_now=False):
    """Create a project from a pasted script (with optional visual and publish blocks) and start it."""
    from backend.services import seo as seo_block
    from backend.services.canvas import extract
    from backend.services.page_script import looks_like_markdown, page_to_script
    from backend.services.script_projects import create as create_script
    title = normalize_topic(title) if title else None
    text, seo, seo_problem = seo_block.extract(text)
    if seo_problem:
        raise ValueError(seo_problem)
    if not title and seo and seo.get('titles'):
        # The recommended YouTube title names the project, not the script's first sentence.
        title = normalize_topic(seo['titles'][0])
    text, specs, problems = extract(text)
    if problems:
        raise ValueError(f'Scene {problems[0][0]} visual: {problems[0][1]}')
    if not specs and looks_like_markdown(text):
        # A pasted page or production script is converted to its spoken words; the
        # narration is still reviewed before anything renders.
        converted = page_to_script(text)
        text = converted['script']
        title = title or (normalize_topic(converted['title']) if converted['title'] else None)
    project = create_script(store, title, text, specs=specs or None, source={
        'mode': 'script', 'text': text, 'profile': profile, 'review_first': reviewed or not (render_now or automatic),
        'automatic': automatic, 'approval_required': reviewed, 'opening_review_required': reviewed, **({'seo': seo} if seo else {})})
    if 'long_video' in project and not automatic:
        project['source']['automatic'] = True
        write_json_atomic(store.folder(project['id'])/'project.json', project)
    jobs.workspaces.home(workspace_id, project['id'], project['topic'])
    jobs.start(project['id'], 'auto_generate' if automatic or 'long_video' in project else 'generate')
    return project


def regenerate(store, jobs, project_id):
    """Make an existing video again with the current app and settings (what "Generate updated video" does)."""
    project = store.load(project_id)
    source = project.get('source') or {}
    if source.get('automatic') or 'long_video' in project:
        action = 'auto_generate'
    elif project.get('document'):
        from backend.services.run_state import fingerprint
        if project.get('storyboard_approved') != fingerprint(project['document']):
            project = store.approve_storyboard(project_id, project['revision'])  # its script was already made into a video
        action = 'render' if source.get('profile') == 'final' else 'render_draft'
    else:
        action = 'generate'
    jobs.start(project_id, action)
    return project


def check_script(text):
    """The problems start_script_project would raise, found when the script is queued, not hours later."""
    from backend.services import seo as seo_block
    from backend.services.canvas import extract
    if not isinstance(text, str) or not text.strip():
        raise ValueError('The queued script is empty.')
    if len(text) > MAX_SCRIPT:
        raise ValueError('A queued script can be at most 200,000 characters.')
    rest, _, problem = seo_block.extract(text)
    if problem:
        raise ValueError(problem)
    narration, specs, problems = extract(rest)
    if problems:
        raise ValueError(f'Scene {problems[0][0]} visual: {problems[0][1]}')
    from backend.services.canvas import CanvasError, validate
    from backend.services.director import sentences
    paragraphs = [re.sub(r'\s+', ' ', p).strip() for p in re.split(r'\n\s*\n', narration) if p.strip()]
    for number, (paragraph, spec) in enumerate(zip(paragraphs, specs), 1):
        if spec is not None:
            try:
                validate(spec, sentences(paragraph))
            except CanvasError as exc:
                raise ValueError(f'Scene {number} visual: {exc}') from None


class EpisodeQueue:
    def __init__(self, store, jobs, launch=None, interval=5):
        self.store, self.jobs, self.interval = store, jobs, interval
        self.path = store.directory/'queue.json'
        self.lock = threading.RLock()
        self.launch = launch or (lambda item: regenerate(store, jobs, item['project']) if item.get('kind') == 'update' else start_script_project(
            store, jobs, workspace_id=item['workspace_id'], text=item['text'], title=item.get('title'),
            profile=item['profile'], automatic=True))
        self.stopped = threading.Event()
        self.thread = None
        with self.lock:
            items = self.read()
            for item in items:
                if item['status'] == 'running':
                    item.update(status='failed', error='Interrupted: the app closed while this episode was generating.')
            self.write(items)

    def read(self):
        try:
            return json.loads(self.path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return []

    def write(self, items):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        write_json_atomic(self.path, items)

    def list(self):
        """Queue rows without the script text, which can be long."""
        return [{k: v for k, v in item.items() if k != 'text'} | {'words': len(item.get('text', '').split())} for item in self.read()]

    def add_updates(self, workspace_id):
        """Queue every video of a workspace that is out of date (made before an update or a settings change)."""
        workspace = self.jobs.workspaces.get(workspace_id)
        with self.lock:
            items = self.read()
            queued = {i.get('project') for i in items if i.get('kind') == 'update' and i['status'] in ('waiting', 'running')}
            rows = []
            for project_id in workspace['episodes']:
                if project_id in queued:
                    continue
                shown = self.jobs.present(self.store.load(project_id))
                if shown.get('previous_export_url') and not (shown.get('video_url') or shown.get('draft_url')):
                    rows.append({'id': secrets.token_hex(6), 'kind': 'update', 'workspace_id': workspace_id, 'project': project_id,
                                 'name': f"Update: {shown.get('topic') or project_id}", 'status': 'waiting', 'added': time.time()})
            if not rows:
                raise ValueError('Every video in this workspace is already up to date (or queued).')
            if len(items) + len(rows) > MAX_ITEMS:
                raise ValueError(f'The queue holds at most {MAX_ITEMS} items; clear finished ones first.')
            self.write(items + rows)
        self.tick()
        return self.list()

    def add(self, workspace_id, scripts, profile='final'):
        workspace = self.jobs.workspaces.get(workspace_id)
        if workspace['kind'] != 'series':
            raise ValueError('Queue episodes into a playlist (series) workspace.')
        if profile not in {'draft', 'final'}:
            raise ValueError('Unknown render profile')
        if not isinstance(scripts, list) or not scripts:
            raise ValueError('Add at least one script.')
        rows = []
        for index, script in enumerate(scripts, 1):
            if not isinstance(script, dict):
                raise ValueError('Each queued script is {"text": ..., "title": optional}')
            try:
                check_script(script.get('text'))
            except ValueError as exc:
                raise ValueError(f'Script {index} ({script.get("name") or "pasted"}): {exc}') from None
            title = script.get('title') or None
            if title is not None and (not isinstance(title, str) or len(title) > 120):
                raise ValueError(f'Script {index}: the title must be at most 120 characters.')
            rows.append({'id': secrets.token_hex(6), 'workspace_id': workspace_id, 'title': title, 'name': str(script.get('name') or '')[:120],
                         'text': script['text'], 'profile': profile, 'status': 'waiting', 'added': time.time()})
        with self.lock:
            items = self.read()
            if len(items) + len(rows) > MAX_ITEMS:
                raise ValueError(f'The queue holds at most {MAX_ITEMS} episodes; clear finished ones first.')
            self.write(items + rows)
        self.tick()
        return self.list()

    def change(self, item_id, action):
        with self.lock:
            items = self.read()
            item = next((i for i in items if i['id'] == item_id), None)
            if item is None:
                raise ValueError('Queue item not found')
            if action == 'remove':
                if item['status'] == 'running':
                    raise ValueError('This episode is generating; cancel the generation first.')
                items.remove(item)
            elif action == 'retry':
                if item['status'] != 'failed':
                    raise ValueError('Only a failed episode can be retried.')
                item.update(status='waiting', error=None, project=None)
            elif action == 'up':
                at = items.index(item)
                if at:
                    items[at - 1], items[at] = items[at], items[at - 1]
            else:
                raise ValueError('Unknown queue action')
            self.write(items)
        self.tick()
        return self.list()

    def clear_finished(self):
        with self.lock:
            self.write([i for i in self.read() if i['status'] not in {'done', 'failed'}])
        return self.list()

    def tick(self):
        """Record a finished episode, then start the next waiting one while the engine is free."""
        with self.lock:
            items = self.read()
            running = next((i for i in items if i['status'] == 'running'), None)
            if running:
                state = self.jobs.state
                if self.jobs.busy() or state.get('project') != running['project'] or state.get('status') not in FINISHED:
                    return
                running['status'] = 'done' if state['status'] == 'complete' else 'failed'
                running['finished'] = time.time()
                if running['status'] == 'failed':
                    running['error'] = str(state.get('error') or state.get('message') or state['status'])[:300]
                self.write(items)
            if self.jobs.busy():
                return
            item = next((i for i in items if i['status'] == 'waiting'), None)
            if item is None:
                return
            try:
                project = self.launch(item)
            except (ValueError, OSError, RuntimeError, KeyError) as exc:
                item.update(status='failed', error=str(exc)[:300])
            else:
                item.update(status='running', project=project['id'], started=time.time())
            self.write(items)

    def start(self):
        def loop():
            while not self.stopped.wait(self.interval):
                try:
                    self.tick()
                except Exception:  # The queue must never stop the app; the next tick tries again.
                    pass
        self.thread = threading.Thread(target=loop, name='episode-queue', daemon=True)
        self.thread.start()

    def close(self):
        self.stopped.set()
