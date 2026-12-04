"""Local-only review editor. No accounts, database, hosted services or web framework."""
import argparse
import hashlib
import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import secrets
import socket
import sys
import threading
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.llm.prompts import normalize_topic
from backend.schemas.video_schema import VideoScript, words
from backend.services.editor_store import EditorStore, document_from_video, quality
from backend.services.editor_jobs import EditorJobs
from backend.services.episode_queue import EpisodeQueue, start_script_project
from backend.services.youtube import Uploads, YouTube, YouTubeError, details as video_details, episode_plan, manage as manage_video, uploaded
from backend.services.incremental_audio import cached_speech
from backend.services.director import script_to_video, build_direction


VOICE_SAMPLE_TEXT = ('Hello! This is how your lessons will sound. Each idea is explained step by step, '
                     'and the visuals appear as I speak.')
voice_lock = threading.Lock()


class LocalHTTPServer(ThreadingHTTPServer):
    # Windows SO_REUSEADDR permits two listeners to share a port unexpectedly.
    allow_reuse_address = False

    def server_bind(self):
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def handle_error(self, request, client_address):
        import sys
        exc = sys.exception()
        if isinstance(exc, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


def make_server(port=8765, root=ROOT, directory=None):
    store = EditorStore(directory or root/'data/editor')
    jobs = EditorJobs(root, store)
    queue = EpisodeQueue(store, jobs)
    youtube = YouTube(root/'data/youtube')
    uploads = Uploads(youtube)
    token = secrets.token_urlsafe(32)

    def episode_status(pid):
        """One word for where an episode stands: Draft, Generating, Needs review, Draft ready, Ready..."""
        p=store.load(pid)
        status='Draft'
        if jobs.busy() and jobs.state.get('project')==pid: status='Generating'
        elif 'long_video' in p:
            if jobs.artifact_ready(p, p.get('render')): status='Ready'
            elif jobs.artifact_ready(p, p.get('draft_render')): status='Draft ready'
            else: status='Chapter review'
        elif not p['document'] and jobs.present(p)['last_job'].get('status')=='failed': status='Generation failed'
        elif p['document']:
            if any(i for i in quality(p['document'])['issues']): status='Needs review'
            elif jobs.artifact_ready(p,p.get('render')): status='Ready'
            elif jobs.artifact_ready(p,p.get('draft_render')): status='Draft ready'
        return status

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def allowed(self):
            hosts = {f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}'}
            origin = self.headers.get('Origin')
            return self.headers.get('Host') in hosts and (not origin or origin in {'http://'+h for h in hosts})

        def common_headers(self, code, mime, size):
            self.send_response(code)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(size))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")

        def json_response(self, data, code=200):
            raw = json.dumps(data, ensure_ascii=False).encode('utf-8')
            self.common_headers(code, 'application/json; charset=utf-8', len(raw))
            self.end_headers()
            self.wfile.write(raw)

        def page_response(self, title, text, code=200):
            from html import escape
            raw = (f'<!doctype html><meta charset="utf-8"><title>{escape(title)}</title>'
                   f'<body style="font-family:Segoe UI,Arial,sans-serif;background:#0b1020;color:#e8ecf8;padding:48px">'
                   f'<h1>{escape(title)}</h1><p>{escape(text)}</p></body>').encode('utf-8')
            self.common_headers(code, 'text/html; charset=utf-8', len(raw))
            self.end_headers()
            self.wfile.write(raw)

        def file_response(self, path):
            size = path.stat().st_size
            start, end, code = 0, size-1, 200
            byte_range = self.headers.get('Range')
            if byte_range:
                match = re.fullmatch(r'bytes=(\d*)-(\d*)', byte_range)
                if not match or not any(match.groups()):
                    return self.json_response({'error': 'Invalid byte range'}, 416)
                if match[1]:
                    start = int(match[1])
                    end = min(int(match[2]), end) if match[2] else end
                else:
                    start = max(0, size-int(match[2]))
                if start > end or start >= size:
                    return self.json_response({'error': 'Range outside file'}, 416)
                code = 206
            kind = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
            self.common_headers(code, f'{kind}; charset=utf-8' if kind.startswith('text/') else kind, end-start+1)
            self.send_header('Accept-Ranges', 'bytes')
            if code == 206:
                self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
            self.end_headers()
            with path.open('rb') as stream:
                stream.seek(start)
                remaining = end-start+1
                while remaining:
                    chunk = stream.read(min(65536, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            if not self.allowed():
                return self.json_response({'error': 'Local origin required'}, 403)
            path = urlsplit(self.path).path
            try:
                query = parse_qs(urlsplit(self.path).query)
                if path == '/' and youtube.is_callback(query.get('state', [''])[0]):
                    # Google sends the creator back here after they allow uploads to their channel.
                    try:
                        if query.get('error') == ['access_denied']:
                            # Google's "Access blocked: ... has not completed the Google verification process" page ends here too.
                            raise ValueError('Google blocked the sign-in. In Google Cloud, open Google Auth Platform (OAuth consent screen), '
                                             'Audience: add your Google address under Test users, or choose Publish app. Then connect again.')
                        if query.get('error'):
                            raise ValueError(f"Google sign-in was not completed ({query['error'][0]}).")
                        channel = youtube.finish(query['state'][0], query.get('code', [''])[0])
                        return self.page_response('YouTube connected', f"VisualForge can now upload to \"{channel['title']}\". Close this tab and return to the studio.")
                    except (ValueError, YouTubeError, OSError) as exc:
                        return self.page_response('YouTube was not connected', str(exc), 400)
                if path == '/api/youtube/playlists':
                    try:
                        return self.json_response({'playlists': youtube.playlists()})
                    except (YouTubeError, OSError) as exc:
                        return self.json_response({'error': str(exc)[:300]}, 400)
                if path == '/api/youtube':
                    project_id = query.get('project', [''])[0]
                    done = uploaded(store.folder(project_id)) if project_id else None
                    return self.json_response({**youtube.status(), 'upload': uploads.state, 'uploaded': done})
                if path in {'/', '/app.js', '/storyboard.js', '/style.css', '/creator.js', '/creator.css', '/progress.js', '/script-fixes.js', '/episode-review.js', '/page-nav.js', '/series-dashboard.js'}:
                    return self.file_response(root/'review' / ('index.html' if path=='/' else path[1:]))
                if path == '/api/config':
                    from backend.llm.gguf_llm import model_status
                    from backend.tts.kokoro_tts import RECOMMENDED_VOICE, VOICES
                    from backend.services.series import listing as series_presets
                    return self.json_response({'token': token, 'model': model_status(), 'recommended_voice': RECOMMENDED_VOICE, 'series_presets': series_presets(),
                                               'voices': [{'id': key, 'name': name, 'description': note} for key, (name, note, _) in VOICES.items()]})
                sample = re.fullmatch(r'/api/voice-sample/([a-z]{2}_[a-z]+)', path)
                if sample:
                    from backend.tts.kokoro_tts import VOICES, generate_speech
                    if sample[1] not in VOICES:
                        raise ValueError('Unknown voice')
                    target = root/'data/voice-samples'/f'{sample[1]}.wav'
                    # One short local clip per voice, synthesized on first request and reused.
                    with voice_lock:
                        if not target.is_file():
                            target.parent.mkdir(parents=True, exist_ok=True)
                            pending = target.with_suffix('.pending.wav')
                            generate_speech(VOICE_SAMPLE_TEXT, pending, sample[1])
                            pending.replace(target)
                    return self.file_response(target)
                if path == '/api/pronounce':
                    # Hear dictionary respellings in the chosen voice; short clips are cached by content.
                    from backend.tts.kokoro_tts import VOICES, generate_speech
                    query = parse_qs(urlsplit(self.path).query)
                    voice, text = query.get('voice', [''])[0], query.get('text', [''])[0].strip()
                    if voice not in VOICES or not 1 <= len(text) <= 300 or any(ord(c) < 32 for c in text):
                        raise ValueError('Choose a voice and up to 300 characters to hear')
                    target = root/'data/voice-samples/pronounce'/f"{hashlib.sha256(f'{voice}|{text}'.encode()).hexdigest()[:20]}.wav"
                    with voice_lock:
                        if not target.is_file():
                            target.parent.mkdir(parents=True, exist_ok=True)
                            pending = target.with_suffix('.pending.wav')
                            generate_speech(text, pending, voice)
                            pending.replace(target)
                    return self.file_response(target)
                chapter_media = re.fullmatch(r'/media/([a-f0-9]{12})/chapter/([a-f0-9]{12})/(draft|style)', path)
                if chapter_media:
                    from backend.services.long_video import nested_jobs
                    parent = store.load(chapter_media[1])
                    jobs.workspaces.require_active(parent['id'])
                    if chapter_media[2] not in {c['id'] for c in parent.get('long_video', {}).get('chapters', [])}:
                        raise FileNotFoundError('Chapter not found')
                    nested = nested_jobs(jobs, parent)
                    child = nested.store.load(chapter_media[2])
                    kind='style_render' if chapter_media[3]=='style' else 'draft_render'
                    if not nested.artifact_ready(child, child.get(kind)):
                        raise FileNotFoundError('Chapter preview is not current')
                    return self.file_response(nested.store.folder(child['id']) / child[kind]['file'])
                if path == '/api/projects':
                    return self.json_response(store.list())
                if path == '/api/workspaces':
                    catalog=jobs.workspaces.list()
                    projects={p['id']:p for p in store.list()}
                    for w in catalog:
                        w['videos']=[]
                        for pid in w['episodes']:
                            if pid not in projects: continue
                            status=episode_status(pid)
                            # Whether it is on YouTube (public, unlisted, private or scheduled), for the sidebar list.
                            record=uploaded(store.folder(pid)) or {}
                            on_youtube=None
                            if record.get('video_id'):
                                on_youtube='scheduled' if record.get('publish_at') and record.get('privacy')=='private' else record.get('privacy') or 'uploaded'
                            w['videos'].append({**projects[pid],'status':status,'youtube':on_youtube})
                    return self.json_response(catalog)
                series_overview = re.fullmatch(r'/api/workspaces/([a-f0-9]{12})/overview', path)
                if series_overview:
                    # The series dashboard; ?live=1 adds current YouTube numbers (one request for the series).
                    from backend.services.series_overview import overview
                    workspace = jobs.workspaces.get(series_overview[1], active=False)
                    present = {p['id'] for p in store.list()}
                    workspace = {**workspace, 'episodes': [pid for pid in workspace['episodes'] if pid in present]}
                    live = 'live=1' in (urlsplit(self.path).query or '')
                    statuses = {pid: episode_status(pid) for pid in workspace['episodes']}
                    return self.json_response(overview(jobs, store, workspace, statuses, youtube if live else None))
                if path == '/api/job':
                    return self.json_response(jobs.status())
                if path == '/api/queue':
                    return self.json_response(queue.list())
                if path == '/api/runs':
                    runs = [{'id': 'demo', 'title': 'Current validated script'}] if (root/'data/video.json').is_file() else []
                    for source in (root/'data/runs').glob('*/video.json'):
                        try:
                            video = VideoScript.model_validate_json(source.read_text(encoding='utf-8'))
                            runs.append({'id': source.parent.name, 'title': video.title+' - '+source.parent.name[-10:]})
                        except (ValueError, OSError):
                            continue
                    return self.json_response(runs)
                script = re.fullmatch(r'/api/projects/([a-f0-9]{12})/script', path)
                if script:
                    # The finished video's script in pasteable form, for asking an AI to improve scenes.
                    from backend.services.script_export import script_text
                    return self.json_response({'text': script_text(store.load(script[1]))})
                match = re.fullmatch(r'/api/projects/([a-f0-9]{12})', path)
                if match:
                    return self.json_response(jobs.present(store.load(match[1])))
                chapter_motion = re.fullmatch(r'/media/([a-f0-9]{12})/chapter/([a-f0-9]{12})/(motion|preview)/([a-f0-9]{12})', path)
                if chapter_motion:
                    from backend.services.long_video import nested_jobs
                    parent=store.load(chapter_motion[1]); jobs.workspaces.require_active(parent['id'])
                    if chapter_motion[2] not in {c['id'] for c in parent.get('long_video',{}).get('chapters',[])}:
                        raise FileNotFoundError('Unknown chapter')
                    nested=nested_jobs(jobs,parent); child=nested.store.load(chapter_motion[2])
                    record=child.get('motion_previews' if chapter_motion[3]=='motion' else 'previews',{}).get(chapter_motion[4])
                    if not nested.artifact_ready(child,record,chapter_motion[4]):
                        raise FileNotFoundError('Scene preview is not current')
                    return self.file_response(nested.store.folder(child['id'])/record['file'])
                short_media=re.fullmatch(r'/media/([a-f0-9]{12})/short/([1-3])',path)
                if short_media:
                    project=store.load(short_media[1]);jobs.workspaces.require_active(project['id'])
                    current=jobs.present(project).get('publish') or {}
                    if not any(s.get('url','').startswith(f"/media/{project['id']}/short/{short_media[2]}") for s in current.get('shorts', [])):
                        raise FileNotFoundError('Short is not ready')
                    return self.file_response(store.folder(project['id'])/project['publish']['shorts'][int(short_media[2])-1]['file'])
                publish_media=re.fullmatch(r'/media/([a-f0-9]{12})/(thumbnail|description|captions)',path)
                if publish_media:
                    project=store.load(publish_media[1]);jobs.workspaces.require_active(project['id'])
                    current=jobs.present(project).get('publish')
                    if not current or publish_media[2]=='captions' and not current.get('captions_url'):raise FileNotFoundError('Thumbnail and description are not ready')
                    record=project['publish'][publish_media[2]]
                    return self.file_response(store.folder(project['id'])/record['file'])
                proposal=re.fullmatch(r'/media/([a-f0-9]{12})/candidate',path)
                if proposal:
                    from backend.services.episode_review import candidate
                    project=store.load(proposal[1]);jobs.workspaces.require_active(project['id'])
                    pending=candidate(jobs,project)
                    if not pending:raise FileNotFoundError('Candidate is stale or missing')
                    return self.file_response(store.folder(project['id'])/pending['file'])
                scene_preview=re.fullmatch(r'/media/scene-preview/([a-f0-9]{16})',path)
                if scene_preview:
                    return self.file_response(root/'backend/.cache/scene-preview'/f'{scene_preview[1]}.mp4')
                opening_media=re.fullmatch(r'/media/([a-f0-9]{12})/opening',path)
                if opening_media:
                    from backend.services.opening_review import ready
                    project=store.load(opening_media[1]);jobs.workspaces.require_active(project['id'])
                    if not ready(jobs,project):raise FileNotFoundError('Opening preview is stale or missing')
                    return self.file_response(store.folder(project['id'])/project['opening_render']['file'])
                story_media=re.fullmatch(r'/media/([a-f0-9]{12})/story',path)
                if story_media:
                    project=store.load(story_media[1]);jobs.workspaces.require_active(project['id'])
                    record=project.get('story_render')
                    if not record or record['key']!=jobs.story_key(project,record['start_uid']) or not jobs.artifact_intact(project,record):
                        raise FileNotFoundError('Story preview is stale or missing')
                    return self.file_response(store.folder(project['id'])/record['file'])
                match = re.fullmatch(r'/media/([a-f0-9]{12})/(audio|preview|motion|video|draft|style)(?:/([a-f0-9]{12}))?', path)
                if match:
                    project = store.load(match[1])
                    jobs.workspaces.require_active(project['id'])
                    ready = jobs.present(project)
                    if match[2] == 'audio':
                        scene = next(s for s in project['document']['scenes'] if s['uid']==match[3])
                        cached = cached_speech(root/'renderer/public', scene['narration'], jobs.voice(project['id']), directed=bool(project.get('directed') or any(s['visual'].get('worked') for s in project['document']['scenes'])), lexicon=jobs.lexicon(project['id']))
                        if not cached:
                            raise FileNotFoundError('Audio needs regeneration')
                        return self.file_response(cached[0])
                    if match[2] == 'motion':
                        if match[3] not in ready['motion_urls']:
                            raise FileNotFoundError('Scene animation needs regeneration')
                        record = project['motion_previews'][match[3]]
                    elif match[2] == 'preview':
                        previous = 'previous=1' in urlsplit(self.path).query.split('&')
                        if match[3] not in ready['previous_preview_urls' if previous else 'preview_urls']:
                            raise FileNotFoundError('Preview needs regeneration')
                        record = project['previews'][match[3]]
                    else:
                        record = project['style_render' if match[2]=='style' else 'draft_render' if match[2]=='draft' else 'render']
                        previous = match[2] in {'video','draft'} and 'previous=1' in urlsplit(self.path).query.split('&')
                        if previous:
                            if not jobs.artifact_intact(project,record):
                                raise FileNotFoundError('Previous export is unavailable')
                        elif not ready['style_url' if match[2]=='style' else 'draft_url' if match[2]=='draft' else 'video_url']:
                            raise FileNotFoundError('Video needs rendering')
                    folder = store.folder(project['id']).resolve()
                    file = (folder/record['file']).resolve()
                    if not file.is_relative_to(folder):
                        raise ValueError('Invalid media path')
                    return self.file_response(file)
                return self.json_response({'error': 'Not found'}, 404)
            except (FileNotFoundError, StopIteration):
                self.json_response({'error': 'Not found or not generated yet'}, 404)
            except (ValueError, KeyError, TypeError) as exc:
                self.json_response({'error': str(exc)}, 400)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_POST(self):
            supplied = self.headers.get('X-Editor-Token', '')
            # An open same-origin browser tab can retain unsaved edits across a
            # server restart. Fetch Metadata + the exact Origin allow token rollover;
            # cross-origin callers and non-browser clients still require the token.
            same_origin_tab = bool(supplied) and self.headers.get('Sec-Fetch-Site') == 'same-origin' and self.headers.get('Origin') == 'http://'+self.headers.get('Host', '')
            if not self.allowed() or not (secrets.compare_digest(supplied, token) or same_origin_tab):
                # Drain a bounded body first: closing with unread data makes Windows reset the
                # connection, and the client then sees a reset instead of this 403.
                try:
                    pending = int(self.headers.get('Content-Length', '0'))
                    if 0 < pending <= 2000000:
                        self.rfile.read(pending)
                except (ValueError, OSError):
                    pass
                return self.json_response({'error': 'Local editor token required'}, 403)
            try:
                size = int(self.headers.get('Content-Length', '0'))
                if not 0 < size <= 2000000 or self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
                    raise ValueError('Send a JSON object under 2 MB')
                body = json.loads(self.rfile.read(size))
                if not isinstance(body, dict):
                    raise ValueError('Expected a JSON object')
                path = urlsplit(self.path).path
                if path == '/api/cancel':
                    jobs.cancel.set()
                    return self.json_response({'status': 'cancelling'})
                prompt_match = re.fullmatch(r'/api/workspaces/([a-f0-9]{12})/claude-prompt', path)
                if prompt_match:
                    # Read-only: the Claude prompt for one playlist episode (default: the next topic).
                    from backend.services.claude_prompt import episode_prompt
                    from backend.services.series import recognise
                    workspace = jobs.workspaces.get(prompt_match[1])
                    topic = body.get('topic') or workspace.get('next_topic') or workspace.get('upcoming_topic') or (workspace.get('topics') or [None])[0]
                    minutes = body.get('minutes', 7)
                    if not isinstance(topic, str) or not topic.strip() or len(topic) > 200:
                        raise ValueError('Choose a topic for the episode.')
                    if type(minutes) not in (int, float) or not 1 <= minutes <= 30:
                        raise ValueError('Choose a length from 1 to 30 minutes.')
                    topics = workspace.get('topics') or []
                    return self.json_response({'topic': topic.strip(), 'prompt': episode_prompt(topic, minutes, workspace.get('name') if topics else None, topics, workspace.get('audience', 'beginners'), workspace.get('series_style') or recognise(topics), workspace.get('viewer_questions', '')),
                                               'episode': next((i + 1 for i, t in enumerate(topics) if t.casefold() == topic.strip().casefold()), None), 'total': len(topics)})
                if path == '/api/scene-preview':
                    # A small muted render of one hand-designed scene, with timing estimated from its words.
                    from backend.services.scene_preview import preview
                    text, number, title = body.get('text'), body.get('scene'), body.get('title') or 'Preview'
                    if not isinstance(text, str) or len(text) > 200000 or type(number) is not int or not isinstance(title, str):
                        raise ValueError('Send the script text and a scene number.')
                    if jobs.busy():
                        return self.json_response({'error': 'A video is being generated. Preview again when it finishes.'}, 409)
                    output = preview(jobs, text, number, title.strip()[:80] or 'Preview')
                    return self.json_response({'url': f'/media/scene-preview/{output.stem}', 'scene': number})
                if path == '/api/youtube/client':
                    youtube.save_client(body.get('json'))
                    return self.json_response(youtube.status())
                if path == '/api/youtube/connect':
                    return self.json_response({'url': youtube.connect_url(f'http://127.0.0.1:{self.server.server_port}/')})
                if path == '/api/youtube/disconnect':
                    youtube.disconnect()
                    return self.json_response(youtube.status())
                video_action = re.fullmatch(r'/api/projects/([a-f0-9]{12})/youtube/([A-Za-z0-9_-]{2,64})/(details|update|delete|refresh|comments|reply|retention)', path)
                if video_action:
                    project = store.load(video_action[1]); jobs.workspaces.require_active(project['id'])
                    folder = store.folder(project['id'])
                    if video_action[3] in ('comments', 'reply'):
                        record = uploaded(folder) or {}
                        if video_action[2] not in [record.get('video_id')] + [x.get('video_id') for x in record.get('shorts') or []]:
                            raise ValueError('That video does not belong to this project.')
                        if video_action[3] == 'comments':
                            return self.json_response({'comments': youtube.comments(video_action[2])})
                        text = body.get('text')
                        if not isinstance(text, str) or not 1 <= len(text.strip()) <= 2000 or not isinstance(body.get('comment'), str):
                            raise ValueError('Write a reply of up to 2000 characters.')
                        return self.json_response(youtube.reply(body['comment'], text.strip()))
                    if video_action[3] == 'retention':
                        # Only the full episode: its render props give each scene's place in the uploaded video.
                        if video_action[2] != (uploaded(folder) or {}).get('video_id'):
                            raise ValueError('Retention by scene is available for the full video, not its Shorts.')
                        props = next((folder/name for name in ('render-props.json', 'draft-props.json') if (folder/name).is_file()), None)
                        if props is None:
                            raise ValueError('The finished video for this project is missing; generate it again.')
                        from backend.services.retention import report
                        data = json.loads(props.read_text(encoding='utf-8'))['videoData']
                        return self.json_response(report(youtube.retention(video_action[2]), data))
                    if video_action[3] == 'details':
                        return self.json_response(video_details(youtube, folder, video_action[2]))
                    return self.json_response({'uploaded': manage_video(youtube, folder, video_action[2], video_action[3], body)})
                upload = re.fullmatch(r'/api/projects/([a-f0-9]{12})/youtube', path)
                if upload:
                    project = store.load(upload[1]); jobs.workspaces.require_active(project['id'])
                    uploads.start(project['id'], store.folder(project['id']), episode_plan(jobs, project, body))
                    return self.json_response({**youtube.status(), 'upload': uploads.state, 'uploaded': None}, 202)
                if path == '/api/queue':
                    return self.json_response(queue.add(body.get('workspace_id'), body.get('scripts'), body.get('profile', 'final')), 201)
                question = re.fullmatch(r'/api/workspaces/([a-f0-9]{12})/viewer-question', path)
                if question:
                    # A viewer's comment becomes a line of the workspace's Viewer questions, for that episode's topic.
                    text, topic = body.get('text'), body.get('topic')
                    if not isinstance(text, str) or not text.strip() or topic is not None and not isinstance(topic, str):
                        raise ValueError('Send the comment text.')
                    clean = ' '.join(text.split())[:400]
                    line = f'{topic.strip()}: A viewer asked: "{clean}"' if topic and topic.strip() else f'A viewer asked: "{clean}"'
                    current = jobs.workspaces.get(question[1]).get('viewer_questions') or ''
                    if line in current:
                        raise ValueError('This comment is already in Viewer questions.')
                    return self.json_response(jobs.workspaces.change(question[1], 'save', {'viewer_questions': (current + '\n' + line).strip()}))
                update_all = re.fullmatch(r'/api/workspaces/([a-f0-9]{12})/update-all', path)
                if update_all:
                    return self.json_response(queue.add_updates(update_all[1]), 201)
                if path == '/api/queue/clear':
                    return self.json_response(queue.clear_finished())
                queued = re.fullmatch(r'/api/queue/([a-f0-9]{12})/(remove|retry|up)', path)
                if queued:
                    return self.json_response(queue.change(queued[1], queued[2]))
                if path == '/api/check-script':
                    # Read-only: the same conversion and scene rules as Prepare, plus pronunciation checks.
                    from backend.services.script_check import check
                    text, title = body.get('text'), body.get('title')
                    if not isinstance(text, str) or len(text) > 64000 or title is not None and not isinstance(title, str):
                        raise ValueError('Paste up to 64,000 characters of narration.')
                    # A new episode of a series: terms its earlier episodes used are already known to viewers.
                    from backend.services.clarity import taught
                    space = body.get('workspace')
                    from backend.services.color_key import series_palette
                    workspace = jobs.workspaces.get(space, active=False) if space else None
                    known = taught(store, workspace['episodes']) if workspace else set()
                    palette = series_palette(store, workspace) if (workspace or {}).get('color_key') is not False else None
                    return self.json_response(check(text, title.strip()[:120] if title and title.strip() else None, known, palette))
                if path == '/api/page-to-script':
                    # Formatting conversion only; the result returns to the editor for review.
                    from backend.services.page_script import page_to_script
                    text = body.get('text')
                    if not isinstance(text, str) or len(text) > 64000:
                        raise ValueError('Paste up to 64,000 characters of notes.')
                    return self.json_response(page_to_script(text))
                with store.lock:
                    if jobs.busy():
                        return self.json_response({'error': 'A task is running. Wait or cancel before changing a project.'}, 409)
                    if path=='/api/workspaces':
                        return self.json_response(jobs.workspaces.create(body),201)
                    workspace_match=re.fullmatch(r'/api/workspaces/([a-f0-9]{12})/(save|trash|restore|duplicate|reorder|delete)',path)
                    if workspace_match and workspace_match[2] == 'delete':
                        if body.get('confirmation') != 'DELETE': raise ValueError('Type DELETE to permanently remove this workspace and all its videos.')
                        workspace = jobs.workspaces.get(workspace_match[1], active=False)
                        from backend.services.creator_workflow import delete_projects
                        delete_projects(store, jobs.workspaces, workspace['episodes'])
                        from backend.services.script_generator import write_json_atomic
                        write_json_atomic(jobs.workspaces.path, [w for w in jobs.workspaces.read() if w['id'] != workspace['id']])
                        return self.json_response({'deleted':workspace['id']})
                    if workspace_match:
                        return self.json_response(jobs.workspaces.change(workspace_match[1],workspace_match[2],body))
                    if path == '/api/projects':
                        workspace_id=body.get('workspace_id')
                        if workspace_id:
                            workspace=jobs.workspaces.get(workspace_id)
                            if workspace['kind']=='single' and workspace['episodes']:
                                raise ValueError('This workspace already has a video. Create another workspace or use a series.')
                        if 'mode' in body:
                            mode = body['mode']
                            text = body.get('text') or ''
                            # If text is a file path (quoted or plain), load its content automatically
                            cleaned_path = text.strip(' "\'\t\r\n')
                            if '\n' not in cleaned_path and len(cleaned_path) < 500:
                                try:
                                    path_obj = Path(cleaned_path)
                                    if path_obj.is_file():
                                        text = path_obj.read_text(encoding='utf-8', errors='replace')
                                except Exception:
                                    pass
                            if mode == 'long':
                                from backend.services.long_video import initialize
                                project = initialize(store, normalize_topic(text), body.get('minutes'))
                                jobs.workspaces.home(workspace_id, project['id'], project['topic'])
                                jobs.start(project['id'], 'long_outline')
                                return self.json_response(jobs.present(project), 201)
                            if mode not in {'prompt', 'script'}:
                                raise ValueError('Choose prompt or script input')
                            profile=body.get('profile','final')
                            if profile not in {'draft','final'}: raise ValueError('Unknown render profile')
                            automatic=body.get('automatic',False)
                            if type(automatic) is not bool:raise ValueError('Invalid automatic generation setting')
                            reviewed = body.get('approval_required', False)
                            if type(reviewed) is not bool: raise ValueError('Invalid review setting')
                            minutes = 2 if automatic else body.get('minutes', 1)
                            if mode == 'script':
                                project = start_script_project(store, jobs, workspace_id=workspace_id, text=text, title=body.get('title'), profile=profile,
                                                               automatic=automatic, reviewed=reviewed, render_now=bool(body.get('render_now')))
                                return self.json_response(jobs.present(project),201)
                            else:
                                if type(minutes) not in (int, float) or not 0.5 <= minutes <= 30:
                                    raise ValueError('Choose a supported prompt draft target between 0.5 and 30 minutes')
                                topic = normalize_topic(text)
                                document = None
                            render_now = (automatic or bool(body.get('render_now'))) and not reviewed
                            project = store.create(topic, document, source={'mode':mode, 'text':text, 'minutes':minutes,'profile':profile,'review_first': not render_now,'automatic':automatic,'approval_required':reviewed,'opening_review_required':reviewed,'minimum_seconds':0})
                            if render_now and document:
                                store.approve_storyboard(project['id'], project['revision'])
                                project = store.load(project['id'])
                            jobs.workspaces.home(workspace_id, project['id'], project['topic'])
                            jobs.start(project['id'], 'auto_generate' if automatic else 'generate')
                            return self.json_response(jobs.present(project), 201)
                        topic = normalize_topic(body.get('topic'))
                        project = store.create(topic)
                        jobs.start(project['id'], 'draft')
                        return self.json_response(project, 201)
                    if path == '/api/import':
                        run_id = body.get('run')
                        if not isinstance(run_id, str) or not re.fullmatch(r'[a-zA-Z0-9_-]+', run_id):
                            raise ValueError('Invalid run ID')
                        folder = root/'data' if run_id == 'demo' else root/'data/runs'/run_id
                        video = VideoScript.model_validate_json((folder/'video.json').read_text(encoding='utf-8'))
                        plan = json.loads((folder/'visuals.json').read_text(encoding='utf-8')) if (folder/'visuals.json').is_file() else None
                        project = store.create(video.topic, document_from_video(video, plan))
                        return self.json_response(jobs.present(project), 201)
                    match = re.fullmatch(r'/api/projects/([a-f0-9]{12})/(save|task|long-save|approve|approve-opening|accept|delete|reopen|accept-visual|discard-visual|shot)', path)
                    if match:
                        current = store.load(match[1])
                        jobs.workspaces.require_active(match[1])
                        if body.get('revision') != current['revision']:
                            return self.json_response({'error': 'Project changed. Reload before continuing.'}, 409)
                        if match[2] in {'accept-visual','discard-visual'}:
                            from backend.services.episode_review import decide
                            return self.json_response(jobs.present(decide(jobs,current,match[2]=='accept-visual')))
                        if match[2]=='shot':
                            from backend.services.shot_direction import set_override
                            return self.json_response(jobs.present(set_override(jobs,current,body.get('uid'),body.get('sentence'),body.get('mode'))))
                        if match[2] == 'delete':
                            if body.get('confirmation') != 'DELETE': raise ValueError('Type DELETE to permanently remove this video and its project data.')
                            from backend.services.creator_workflow import delete_projects
                            delete_projects(store, jobs.workspaces, [current['id']])
                            return self.json_response({'deleted':current['id']})
                        if match[2] == 'reopen':
                            current.pop('accepted_export',None)
                            current['revision']+=1
                            from backend.services.script_generator import write_json_atomic
                            write_json_atomic(store.folder(current['id'])/'project.json',current)
                            return self.json_response(jobs.present(current))
                        if match[2] == 'accept':
                            from backend.services.creator_workflow import accept
                            return self.json_response(jobs.present(accept(jobs, current)))
                        if match[2] == 'approve-opening':
                            from backend.services.opening_review import approve
                            return self.json_response(jobs.present(approve(jobs, current, body.get('preview_key'))))
                        if match[2] == 'approve':
                            if 'long_video' in current:
                                raise ValueError('Approve the chapter storyboard through chapter review.')
                            return self.json_response(jobs.present(store.approve_storyboard(match[1],body['revision'])))
                        if match[2] == 'long-save':
                            from backend.services.long_video import save
                            if 'long_video' not in current:
                                raise ValueError('This is not a chapter project.')
                            return self.json_response(jobs.present(save(store, current, body)))
                        if match[2] == 'save':
                            return self.json_response(jobs.present(store.save(match[1], body['revision'], body['document'])))
                        instructions = body.get('instructions', 'Make the explanation concrete and concise. Avoid hype.')
                        if not isinstance(instructions, str) or len(instructions)>1000:
                            raise ValueError('Instructions must be at most 1000 characters')
                        return self.json_response(jobs.start(match[1], body.get('action'), body.get('uid'), instructions), 202)
                    return self.json_response({'error': 'Not found'}, 404)
            except FileNotFoundError:
                self.json_response({'error': 'Project or run not found'}, 404)
            except (ValueError, KeyError, TypeError, YouTubeError) as exc:
                self.json_response({'error': str(exc)}, 400)

    server = LocalHTTPServer(('127.0.0.1', port), Handler)
    server.editor_jobs = jobs
    server.editor_store = store
    server.episode_queue = queue
    server.youtube_uploads = uploads
    return server


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    server = make_server(args.port)
    # Only the studio works through the episode queue; tests and make_video.py never start it.
    server.episode_queue.start()
    # The grammar parser takes about half a minute to load; load it now, not when the first project opens.
    from backend.services.key_terms import parser
    threading.Thread(target=parser, name='warm-parser', daemon=True).start()
    print(f'VisualForge review editor: http://127.0.0.1:{server.server_port}', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.episode_queue.close()
        server.editor_jobs.close()
        server.server_close()
