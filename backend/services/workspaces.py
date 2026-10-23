"""Atomic workspace catalog. Trash hides references; project files remain intact."""
import copy
import json
import re
import uuid
from backend.services.script_generator import write_json_atomic
from backend.tts.kokoro_tts import DEFAULT_VOICE, RECOMMENDED_VOICE, VOICES

THEMES = {'ocean', 'forest', 'sunset'}
GENERATIVE_AI_TOPICS = ['What is Generative AI?', 'How Large Language Models Work',
    'Tokens and Context Windows', 'Embeddings', 'Vector Databases', 'RAG',
    'Prompt Engineering', 'Fine-Tuning', 'Tool Calling', 'AI Agents', 'MCP',
    'Multimodal AI', 'Guardrails and AI Safety', 'Build a RAG Application', 'Build an AI Agent']
MACHINE_LEARNING_TOPICS = ['What is Machine Learning?', 'AI vs ML vs Deep Learning', 'Supervised Learning', 'Unsupervised Learning',
    'Reinforcement Learning', 'Features and Labels', 'Training vs Testing Data', 'Overfitting and Underfitting', 'Linear Regression',
    'Logistic Regression', 'Decision Trees', 'Random Forest', 'K-Nearest Neighbors', 'K-Means Clustering', 'Model Evaluation',
    'Accuracy, Precision, Recall, F1', 'Confusion Matrix', 'Cross Validation', 'Feature Engineering', 'End-to-End ML Project']


def next_topic(workspace, project_topics=()):
    topics = workspace.get('topics', [])
    known = [t.casefold().strip() for t in topics]
    current = workspace.get('current_topic', '').casefold().strip()
    index = known.index(current) if current in known else -1
    for topic in project_topics:
        if topic.casefold().strip() in known:
            index = max(index, known.index(topic.casefold().strip()))
    return topics[index + 1] if index + 1 < len(topics) else None


def upcoming_topic(workspace, project_titles=()):
    """The first playlist topic that no episode covers yet (matched by title, ignoring case), or None."""
    made = [t.casefold().strip() for t in project_titles if t]
    for topic in workspace.get('topics', []):
        key = topic.casefold().strip()
        if not any(key == m or key in m or m in key for m in made):
            return topic
    return None


LOGO_LIMIT = 300_000
LOGO_TYPES = ('data:image/png;base64,', 'data:image/jpeg;base64,', 'data:image/svg+xml;base64,')


def logo(value):
    """A channel logo as a PNG, JPEG or SVG data URI of at most about 220 KB, for the intro and end screen."""
    import base64
    import binascii
    if not isinstance(value, str) or not value.startswith(LOGO_TYPES) or len(value) > LOGO_LIMIT:
        raise ValueError('Use a PNG, JPEG or SVG logo of at most 220 KB.')
    try:
        base64.b64decode(value.split(',', 1)[1], validate=True)
    except (binascii.Error, ValueError):
        raise ValueError('The logo file could not be read.') from None
    return value

class Workspaces:
    def __init__(self, store):
        self.store = store
        self.path = store.directory / 'workspaces.json'
        self._memo, self._memo_stamp = {}, None

    def _stamp(self):
        """What every answer here depends on: the catalog and each project file (time and size)."""
        files = []
        for file in self.store.directory.glob('*/project.json'):
            try:
                stat = file.stat()
            except OSError:
                continue
            files.append((file.parent.name, stat.st_mtime_ns, stat.st_size))
        try:
            stat = self.path.stat()
            catalog = (stat.st_mtime_ns, stat.st_size)
        except OSError:
            catalog = None
        return catalog, tuple(sorted(files))

    def _remember(self, key, compute):
        """The studio asks for a project's workspace and style dozens of times per refresh (once per
        scene's render key); each answer reads every project, so it is kept until any file changes."""
        stamp = self._stamp()
        if stamp != self._memo_stamp:
            self._memo, self._memo_stamp = {}, stamp
        if key not in self._memo:
            self._memo[key] = compute()
        return copy.deepcopy(self._memo[key])

    def read(self):
        catalog = json.loads(self.path.read_text(encoding='utf-8')) if self.path.exists() else []
        assigned = {p for w in catalog for p in w['episodes']}
        # Adopt old projects without touching their documents, revisions or outputs.
        # They keep the original voice so their recorded narration stays valid.
        for p in self.store.list():
            if p['id'] not in assigned:
                catalog.append(self.new(p['title'], 'single', [p['id']]) | {'voice': DEFAULT_VOICE})
        return catalog

    @staticmethod
    def new(name, kind, episodes=None):
        return dict(id=uuid.uuid4().hex[:12], name=name, kind=kind, episodes=episodes or [],
                    theme='ocean', audience='beginners', brand='VISUALFORGE / LEARN', voice=RECOMMENDED_VOICE, deleted=False,
                    show_intro=True, show_outro=True, music=False,
                    topics=list(GENERATIVE_AI_TOPICS) if name.casefold().strip() == 'generative ai visualized' and kind == 'series' else [], current_topic='')

    def _catalog(self):
        """The saved catalog, written back only when old projects were adopted into it."""
        catalog = self.read()
        saved = json.loads(self.path.read_text(encoding='utf-8')) if self.path.exists() else None
        if catalog != saved:
            write_json_atomic(self.path, catalog)
        return catalog

    def _progress(self, w):
        """A workspace with its review state: the video still in review, or the playlist's next topic."""
        from backend.services.creator_workflow import accepted
        w = copy.deepcopy(w)
        projects = [self.store.load(pid) for pid in w['episodes']]
        pending = [p for p in projects if not accepted(self.store, p)]
        w['active_project'] = pending[-1]['id'] if pending else None
        w['next_topic'] = next_topic(w, [p['topic'] for p in projects if accepted(self.store,p)]) if w['kind'] == 'series' and not pending else None
        # The first topic with no video yet, whether or not earlier videos were marked finished.
        w['made_topics'] = [p['topic'] for p in projects]
        w['upcoming_topic'] = upcoming_topic(w, w['made_topics']) if w['kind'] == 'series' else None
        return w

    def list(self):
        with self.store.lock:
            return [self._progress(w) for w in self._catalog()]

    def get(self, workspace_id, active=True):
        if not isinstance(workspace_id, str) or not re.fullmatch('[a-f0-9]{12}', workspace_id):
            raise ValueError('Invalid workspace ID')
        workspace = next((w for w in self.list() if w['id'] == workspace_id), None)
        if workspace is None or active and workspace['deleted']:
            raise ValueError('Workspace is unavailable')
        return workspace

    def for_project(self, project_id):
        with self.store.lock:
            return self._remember(('for_project', project_id), lambda: self._for_project(project_id))

    def _for_project(self, project_id):
        # Only the project's own workspace is worked out (this runs many times per request).
        with self.store.lock:
            found = next((w for w in self._catalog() if project_id in w['episodes']), None)
            return self._progress(found) if found else None

    def require_active(self, project_id):
        w = self.for_project(project_id)
        if w and w['deleted']:
            raise ValueError('Restore this workspace from Trash first')
        return w

    @staticmethod
    def validate(w):
        topics = w.get('topics', [])
        if not isinstance(topics, list) or len(topics) > 100 or any(not isinstance(t, str) or not t.strip() or len(t) > 160 or any(ord(c) < 32 for c in t) for t in topics):
            raise ValueError('Use up to 100 topic titles, each on one line (160 characters maximum).')
        w['topics'] = [t.strip() for t in topics]
        if len(set(t.casefold() for t in w['topics'])) != len(topics):
            raise ValueError('Playlist topics must be unique.')
        if w.get('current_topic', '') and w['current_topic'] not in w['topics']:
            raise ValueError('Choose a current topic from the playlist sequence.')
        for key, limit in [('name',120), ('audience',160), ('brand',48)]:
            value = w.get(key)
            if not isinstance(value,str) or not value.strip() or len(value)>limit or any(ord(c)<32 for c in value):
                raise ValueError(f'{key} must be a single line of 1–{limit} characters')
            w[key] = value.strip()
        if w['kind'] not in {'single','series'} or w['theme'] not in THEMES or w.get('voice', DEFAULT_VOICE) not in VOICES:
            raise ValueError('Unsupported workspace settings')
        if w['kind']=='single' and len(w['episodes'])>1:
            raise ValueError('A single-video workspace can contain only one video')
        for key in ('show_intro', 'show_outro', 'music'):
            if key in w and not isinstance(w[key], bool):
                raise ValueError(f'{key} must be true or false')
        if 'end_screen' in w and not isinstance(w['end_screen'], bool):
            raise ValueError('end_screen must be true or false')
        if w.get('viewer_questions') is not None:
            questions = w['viewer_questions']
            if not isinstance(questions, str) or len(questions) > 6000:
                raise ValueError('Viewer questions can be at most 6000 characters.')
            w['viewer_questions'] = questions.strip()
        if w.get('series_style'):
            from backend.services.series import PRESETS
            if w['series_style'] not in PRESETS:
                raise ValueError('Unknown series style')
        if 'sound_effects' in w and not isinstance(w['sound_effects'], bool):
            raise ValueError('sound_effects must be true or false')
        if 'color_key' in w and not isinstance(w['color_key'], bool):
            raise ValueError('color_key must be true or false')
        if 'reminder_cards' in w and not isinstance(w['reminder_cards'], bool):
            raise ValueError('reminder_cards must be true or false')
        if 'quiz' in w and not isinstance(w['quiz'], bool):
            raise ValueError('quiz must be true or false')
        if 'narrated_bookends' in w and not isinstance(w['narrated_bookends'], bool):
            raise ValueError('narrated_bookends must be true or false')
        if w.get('channel_name') is not None:
            name = w['channel_name']
            if not isinstance(name, str) or len(name.strip()) > 60 or any(ord(c) < 32 for c in name):
                raise ValueError('The spoken channel name must be one line of at most 60 characters.')
            w['channel_name'] = name.strip()
        from backend.services.bookends import validate_template
        for which in ('intro', 'outro'):
            if f'{which}_script' in w:
                w[f'{which}_script'] = validate_template(w[f'{which}_script'], which)
        if w.get('logo'):
            w['logo'] = logo(w['logo'])
        if 'pronunciations' in w:
            from backend.services.pronunciation import validate as pronunciations
            w['pronunciations'] = pronunciations(w['pronunciations'])

    def create(self, body):
        with self.store.lock:
            catalog=self.read()
            w=self.new(body.get('name',''), body.get('kind','single'))
            for key in ('theme','audience','brand','voice','show_intro','show_outro','music','topics','current_topic','pronunciations','end_screen','logo','channel_name','narrated_bookends','intro_script','outro_script','sound_effects','color_key','reminder_cards','quiz','series_style','viewer_questions'):
                if key in body: w[key]=body[key]
            self.validate(w)
            catalog.append(w)
            write_json_atomic(self.path,catalog)
            return w

    def home(self, workspace_id, project_id, name):
        """Put a new project in its workspace; without one, give it a fresh single-video workspace
        so it gets current defaults (natural voice, intro and outro) rather than legacy adoption."""
        if not workspace_id:
            workspace_id = self.create({'name': (name or 'New video').strip()[:120] or 'New video', 'kind': 'single'})['id']
        self.attach(workspace_id, project_id)

    def attach(self, workspace_id, project_id):
        with self.store.lock:
            catalog=self.read()
            w=next(x for x in catalog if x['id']==workspace_id)
            if w['deleted'] or w['kind']=='single' and w['episodes']:
                raise ValueError('Choose an empty single-video workspace or a series')
            # read() may have adopted the freshly created project into a single.
            catalog=[x for x in catalog if x['id']==workspace_id or x['episodes']!=[project_id]]
            w['episodes'].append(project_id)
            write_json_atomic(self.path,catalog)

    def change(self, workspace_id, action, body):
        with self.store.lock:
            catalog=self.read()
            w=next((x for x in catalog if x['id']==workspace_id),None)
            if w is None: raise ValueError('Workspace not found')
            if action=='restore': w['deleted']=False
            elif action=='trash': w['deleted']=True
            elif w['deleted']: raise ValueError('Restore this workspace first')
            elif action=='save':
                old_style = {key:w.get(key) for key in ('theme','brand','voice','show_intro','show_outro','music','pronunciations','end_screen','logo','channel_name','narrated_bookends','intro_script','outro_script','sound_effects','color_key','reminder_cards','quiz')}
                for key in ('name','kind','theme','audience','brand','voice','show_intro','show_outro','music','topics','current_topic','pronunciations','end_screen','logo','channel_name','narrated_bookends','intro_script','outro_script','sound_effects','color_key','reminder_cards','quiz','series_style','viewer_questions'):
                    if key in body: w[key]=body[key]
                self.validate(w)
                if old_style != {key:w.get(key) for key in old_style}:
                    for pid in w['episodes']:
                        project=self.store.load(pid)
                        if project.pop('accepted_export',None):
                            project['revision']+=1
                            write_json_atomic(self.store.folder(pid)/'project.json',project)
            elif action=='reorder':
                order=body.get('episodes')
                if not isinstance(order,list) or len(order)!=len(w['episodes']) or sorted(order)!=sorted(w['episodes']):
                    raise ValueError('Episode order must contain every existing episode exactly once')
                w['episodes']=order
            elif action=='duplicate':
                duplicate=self.new(w['name'][:110]+' (copy)',w['kind'])
                for key in ('theme','audience','brand','show_intro','show_outro','music','end_screen'): duplicate[key]=w.get(key,False)
                for key in ('logo','channel_name','narrated_bookends','intro_script','outro_script','sound_effects','color_key','reminder_cards','quiz','series_style','viewer_questions'):
                    if key in w: duplicate[key]=w[key]
                duplicate['voice']=w.get('voice',DEFAULT_VOICE)
                if w.get('pronunciations'): duplicate['pronunciations']=dict(w['pronunciations'])
                for project_id in w['episodes']:
                    p=self.store.load(project_id)
                    copied=self.store.create(p['topic'],copy.deepcopy(p['document']),source=copy.deepcopy(p.get('source')))
                    if 'long_video' in p:
                        from backend.services.long_video import chapters_store
                        original_children = chapters_store(self.store, p)
                        copied_children = chapters_store(self.store, copied)
                        copied['long_video'] = {'chapters': [], 'outline_approved': None, 'script_approved': None}
                        for chapter in p['long_video']['chapters']:
                            child = original_children.load(chapter['id'])
                            new_child = copied_children.create(child['topic'], copy.deepcopy(child['document']), source=copy.deepcopy(child.get('source')))
                            copied['long_video']['chapters'].append({**chapter, 'id': new_child['id']})
                        write_json_atomic(self.store.folder(copied['id']) / 'project.json', copied)
                    duplicate['episodes'].append(copied['id'])
                catalog.append(duplicate)
                w=duplicate
            else: raise ValueError('Unknown workspace action')
            write_json_atomic(self.path,catalog)
            return w

    def style(self, project_id):
        """Render style. The voice is included so a voice change invalidates every export key."""
        with self.store.lock:
            return self._remember(('style', project_id), lambda: self._style(project_id))

    def _style(self, project_id):
        w = self.for_project(project_id)
        if w:
            style = {key: w[key] for key in ('theme', 'brand') if key in w} | \
                    {'showIntro':w.get('show_intro',False),'showOutro':w.get('show_outro',False),'voice':w.get('voice',DEFAULT_VOICE)}
            # Music is added when the narration track is assembled; old workspaces stay without it.
            if w.get('music'):
                style['music'] = True
            # Channel branding: the end screen for YouTube end cards, and the logo for the intro and end screen.
            if w.get('end_screen'):
                style['endScreen'] = True
            # Sound effects on screen reveals, on unless switched off.
            if w.get('sound_effects') is not False:
                style['soundEffects'] = True
            # The series colour key (on unless switched off) explains what each colour means.
            if w.get('color_key') is not False:
                style['colorKey'] = True
            if w.get('reminder_cards') is not False:
                style['reminderCards'] = True
            # A one-question quick check at the start of the narrated outro (on unless switched off).
            if w.get('quiz') is not False:
                style['quiz'] = True
            # Spoken bookends (on unless switched off): their settings are part of the style, so
            # changing the channel name or a script marks earlier renders out of date.
            if w.get('narrated_bookends') is not False and (style['showIntro'] or style['showOutro']):
                from backend.services.bookends import DEFAULT_CHANNEL
                style['spokenBookends'] = {'channel': w.get('channel_name') or DEFAULT_CHANNEL,
                                           'intro': w.get('intro_script') or '', 'outro': w.get('outro_script') or ''}
            if w.get('logo'):
                style['logo'] = w['logo']
            # A series outro can point viewers to the next lesson in the playlist sequence.
            if w['kind'] == 'series' and project_id in w['episodes']:
                through = w['episodes'][:w['episodes'].index(project_id)+1]
                upcoming = next_topic(w, [self.store.load(pid)['topic'] for pid in through])
                if upcoming:
                    style['nextTopic'] = upcoming
            return style
        return {'theme': 'ocean', 'brand': 'VISUALFORGE / LEARN', 'showIntro': False, 'showOutro': False, 'voice': DEFAULT_VOICE}

    def voice(self, project_id):
        return self.style(project_id).get('voice', DEFAULT_VOICE)
