"""Upload a finished episode to the creator's own YouTube channel.

Uses the YouTube Data API v3 with the creator's own OAuth client ("Desktop app" client from Google
Cloud, free, no billing): the video with its chosen title, description and tags, the thumbnail,
the playlist, and the Shorts (each linking back to the full video). Credentials stay on this
computer in data/youtube/ and only go to Google's own endpoints.

Google locks videos uploaded through an API project that has not passed its compliance audit to
private, whatever privacy is requested. The upload reports the privacy YouTube actually applied, so
the studio can say so instead of claiming the video is public.
"""
import base64
import hashlib
import json
import secrets
import threading
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from backend.services.script_generator import write_json_atomic

AUTH_URL = 'https://accounts.google.com/o/oauth2/v2/auth'
TOKEN_URL = 'https://oauth2.googleapis.com/token'
REVOKE_URL = 'https://oauth2.googleapis.com/revoke'
API = 'https://www.googleapis.com/youtube/v3'
UPLOAD = 'https://www.googleapis.com/upload/youtube/v3'
SCOPE = 'https://www.googleapis.com/auth/youtube'
CHUNK = 8 * 1024 * 1024  # resumable upload chunks must be multiples of 256 KiB
EDUCATION = '27'
PRIVACY = {'public', 'unlisted', 'private'}
AUDIT_NOTE = ('YouTube kept this upload private: your Google Cloud project has not passed the YouTube API audit, so '
              'YouTube locks API uploads to private. Request the audit (free) in Google Cloud to upload public videos.')


class YouTubeError(RuntimeError):
    pass


def http(method, url, *, data=None, headers=None, timeout=120, opener=urlopen):
    """One request to Google; returns (status, headers, parsed JSON or bytes). Google errors become YouTubeError."""
    request = Request(url, data=data, headers=headers or {}, method=method)
    try:
        with opener(request, timeout=timeout) as response:
            raw = response.read()
            kind = response.headers.get('Content-Type', '')
            return response.status, response.headers, json.loads(raw) if raw and 'json' in kind else raw
    except HTTPError as exc:
        if exc.code == 308:  # resumable upload: "resume incomplete" is a normal reply
            return 308, exc.headers, b''
        body = exc.read().decode('utf-8', errors='replace')
        try:
            error = json.loads(body).get('error')
            message = error.get('message') if isinstance(error, dict) else json.loads(body).get('error_description') or error
        except ValueError:
            message = body[:300]
        raise YouTubeError(f'YouTube said: {message or exc.reason} (HTTP {exc.code})') from None


class YouTube:
    """OAuth client, tokens and API calls for one creator's channel."""

    def __init__(self, folder: Path, opener=urlopen):
        self.folder, self.opener = folder, opener
        self.lock = threading.Lock()
        self.pending = {}  # OAuth state -> (PKCE verifier, redirect URI, created)

    # ---- Setup ----
    @property
    def client_path(self):
        return self.folder/'client_secret.json'

    @property
    def token_path(self):
        return self.folder/'token.json'

    def client(self):
        try:
            data = json.loads(self.client_path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return None
        return data.get('installed') or data.get('web')

    def save_client(self, text):
        """The OAuth client JSON downloaded from Google Cloud (Desktop app type)."""
        try:
            data = json.loads(text)
        except (TypeError, ValueError):
            raise ValueError('Paste the whole JSON file Google gives you for the OAuth client.') from None
        client = data.get('installed') or data.get('web') if isinstance(data, dict) else None
        if not isinstance(client, dict) or not client.get('client_id') or not client.get('client_secret'):
            raise ValueError('This is not an OAuth client file: it needs client_id and client_secret (create a "Desktop app" client).')
        if not str(client['client_id']).endswith('.apps.googleusercontent.com'):
            raise ValueError('The client_id should end with .apps.googleusercontent.com')
        self.folder.mkdir(parents=True, exist_ok=True)
        write_json_atomic(self.client_path, {'installed': {key: client[key] for key in ('client_id', 'client_secret', 'project_id') if key in client}})

    def connect_url(self, redirect):
        """Google sign-in page; Google sends the creator back to `redirect` on this computer."""
        client = self.client()
        if not client:
            raise ValueError('Add your Google OAuth client first.')
        verifier = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
        state = secrets.token_urlsafe(24)
        with self.lock:
            self.pending = {k: v for k, v in self.pending.items() if time.time() - v[2] < 900}
            self.pending[state] = (verifier, redirect, time.time())
        return AUTH_URL + '?' + urlencode({'client_id': client['client_id'], 'redirect_uri': redirect, 'response_type': 'code',
                                           'scope': SCOPE, 'access_type': 'offline', 'prompt': 'consent', 'state': state,
                                           'code_challenge': challenge, 'code_challenge_method': 'S256'})

    def is_callback(self, state):
        with self.lock:
            return isinstance(state, str) and state in self.pending

    def finish(self, state, code):
        with self.lock:
            verifier, redirect, _ = self.pending.pop(state, (None, None, None))
        if not verifier or not code:
            raise ValueError('This sign-in link expired. Start Connect YouTube again.')
        client = self.client()
        _, _, token = http('POST', TOKEN_URL, opener=self.opener, headers={'Content-Type': 'application/x-www-form-urlencoded'}, data=urlencode({
            'code': code, 'client_id': client['client_id'], 'client_secret': client['client_secret'], 'redirect_uri': redirect,
            'grant_type': 'authorization_code', 'code_verifier': verifier}).encode())
        if not token.get('refresh_token'):
            raise YouTubeError('Google did not return a refresh token. Remove VisualForge from your Google account permissions and connect again.')
        self.save_token(token)
        channel = self.channel()
        write_json_atomic(self.folder/'channel.json', channel)
        return channel

    def save_token(self, token):
        previous = self.token() or {}
        record = {'refresh_token': token.get('refresh_token') or previous.get('refresh_token'),
                  'access_token': token['access_token'], 'expires': time.time() + int(token.get('expires_in', 3600)) - 60}
        self.folder.mkdir(parents=True, exist_ok=True)
        write_json_atomic(self.token_path, record)

    def token(self):
        try:
            return json.loads(self.token_path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return None

    def access_token(self):
        token = self.token()
        if not token:
            raise ValueError('Connect your YouTube channel first.')
        if token['expires'] > time.time():
            return token['access_token']
        client = self.client()
        _, _, fresh = http('POST', TOKEN_URL, opener=self.opener, headers={'Content-Type': 'application/x-www-form-urlencoded'}, data=urlencode({
            'client_id': client['client_id'], 'client_secret': client['client_secret'], 'refresh_token': token['refresh_token'],
            'grant_type': 'refresh_token'}).encode())
        self.save_token(fresh)
        return fresh['access_token']

    def disconnect(self):
        token = self.token()
        if token:
            try:
                http('POST', REVOKE_URL, opener=self.opener, headers={'Content-Type': 'application/x-www-form-urlencoded'},
                     data=urlencode({'token': token['refresh_token']}).encode(), timeout=20)
            except (YouTubeError, OSError):
                pass  # The local token is removed either way.
        self.token_path.unlink(missing_ok=True)
        (self.folder/'channel.json').unlink(missing_ok=True)

    def status(self):
        """Setup state for the studio, without calling Google (the channel was saved when connecting)."""
        result = {'configured': bool(self.client()), 'connected': bool(self.token())}
        if result['connected']:
            try:
                result['channel'] = json.loads((self.folder/'channel.json').read_text(encoding='utf-8'))
            except (OSError, ValueError):
                # Signed in, but the channel could not be read at sign-in (often: YouTube Data API v3 is not
                # enabled for the Google Cloud project). Ask again, at most once a minute, and say why it fails.
                if time.time() - getattr(self, 'channel_checked', 0) > 60:
                    self.channel_checked = time.time()
                    try:
                        channel = self.channel()
                        write_json_atomic(self.folder/'channel.json', channel)
                        result['channel'] = channel
                        self.channel_error = None
                    except (YouTubeError, OSError, ValueError) as exc:
                        self.channel_error = str(exc)[:300]
                if getattr(self, 'channel_error', None):
                    result['channel_error'] = self.channel_error
        return result

    # ---- API ----
    def call(self, method, url, body=None, *, data=None, headers=None, timeout=120):
        headers = {'Authorization': f'Bearer {self.access_token()}', **(headers or {})}
        if body is not None:
            data, headers['Content-Type'] = json.dumps(body).encode(), 'application/json; charset=UTF-8'
        return http(method, url, data=data, headers=headers, timeout=timeout, opener=self.opener)

    def channel(self):
        _, _, data = self.call('GET', f'{API}/channels?part=snippet&mine=true')
        items = data.get('items') or []
        if not items:
            raise YouTubeError('This Google account has no YouTube channel yet. Create one on youtube.com first.')
        return {'id': items[0]['id'], 'title': items[0]['snippet']['title']}

    def upload(self, path: Path, snippet, privacy, progress=lambda share: None):
        """Resumable upload in chunks; returns the created video resource."""
        size = path.stat().st_size
        _, headers, _ = self.call('POST', f'{UPLOAD}/videos?uploadType=resumable&part=snippet,status',
                                  {'snippet': snippet, 'status': {'privacyStatus': privacy, 'selfDeclaredMadeForKids': False, 'embeddable': True}},
                                  headers={'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': str(size)})
        session = headers.get('Location')
        if not session:
            raise YouTubeError('YouTube did not start the upload.')
        sent = 0
        with path.open('rb') as stream:
            while True:
                stream.seek(sent)
                chunk = stream.read(CHUNK)
                end = sent + len(chunk) - 1
                status, headers, body = self.call('PUT', session, data=chunk, timeout=600,
                                                  headers={'Content-Type': 'video/mp4', 'Content-Range': f'bytes {sent}-{end}/{size}'})
                if status in (200, 201):
                    progress(1.0)
                    return body
                received = headers.get('Range')  # "bytes=0-1234": what YouTube has so far
                sent = int(received.split('-')[1]) + 1 if received else 0
                progress(sent / size)

    def thumbnail(self, video_id, png: Path):
        self.call('POST', f'{UPLOAD}/thumbnails/set?videoId={video_id}&uploadType=media', data=png.read_bytes(),
                  headers={'Content-Type': 'image/png'})

    def playlist(self, title, description=''):
        """The channel's playlist with this title, created (with the same privacy as public videos) if missing."""
        token = ''
        while True:
            _, _, data = self.call('GET', f'{API}/playlists?part=snippet&mine=true&maxResults=50' + (f'&pageToken={token}' if token else ''))
            for item in data.get('items') or []:
                if item['snippet']['title'].strip().casefold() == title.strip().casefold():
                    return item['id']
            token = data.get('nextPageToken')
            if not token:
                break
        _, _, created = self.call('POST', f'{API}/playlists?part=snippet,status',
                                  {'snippet': {'title': title[:150], 'description': description[:5000]}, 'status': {'privacyStatus': 'public'}})
        return created['id']

    def captions(self, video_id, srt: Path, language='en', name='English'):
        """Upload subtitles as a caption track (YouTube indexes caption text for search)."""
        boundary = secrets.token_hex(16)
        meta = json.dumps({'snippet': {'videoId': video_id, 'language': language, 'name': name, 'isDraft': False}})
        body = (f'--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{meta}\r\n'
                f'--{boundary}\r\nContent-Type: application/octet-stream\r\n\r\n').encode() + srt.read_bytes() + f'\r\n--{boundary}--\r\n'.encode()
        self.call('POST', f'{UPLOAD}/captions?part=snippet&uploadType=multipart', data=body,
                  headers={'Content-Type': f'multipart/related; boundary={boundary}'})

    def add_to_playlist(self, playlist_id, video_id):
        self.call('POST', f'{API}/playlistItems?part=snippet',
                  {'snippet': {'playlistId': playlist_id, 'resourceId': {'kind': 'youtube#video', 'videoId': video_id}}})


def snippet(title, description, tags):
    """Video metadata within YouTube's limits: title 100, description 5000 bytes, tags 500 characters."""
    clean = lambda text: text.replace('<', '').replace('>', '')
    from backend.services.seo import fit_tags
    kept = fit_tags(tags or [])
    text = clean(description)
    while len(text.encode('utf-8')) > 5000:
        text = text[:-100]
    return {'title': clean(title)[:100], 'description': text, 'tags': kept, 'categoryId': EDUCATION,
            'defaultLanguage': 'en', 'defaultAudioLanguage': 'en'}


class Uploads:
    """One upload at a time in the background, with progress the studio can poll."""

    def __init__(self, youtube: YouTube):
        self.youtube = youtube
        self.state = {'status': 'idle'}
        self.thread = None

    def busy(self):
        return self.thread is not None and self.thread.is_alive()

    def start(self, project_id, folder: Path, plan):
        if self.busy():
            raise ValueError('An upload is already running.')
        self.youtube.access_token()  # fail now, not in the background, when not connected
        self.state = {'status': 'running', 'project': project_id, 'step': 'Starting', 'percent': 0, 'started': time.time()}
        self.thread = threading.Thread(target=self.run, args=(project_id, folder, plan), daemon=True)
        self.thread.start()

    def step(self, text, percent=None):
        self.state.update(step=text, **({'percent': round(percent)} if percent is not None else {}))

    def run(self, project_id, folder, plan):
        record = {'uploaded': time.time(), 'requested_privacy': plan['privacy'], 'notes': []}
        try:
            shorts = plan.get('shorts') or []
            share = 70 if shorts else 90
            self.step('Uploading the video', 0)
            video = self.youtube.upload(plan['video'], snippet(plan['title'], plan['description'], plan['tags']), plan['privacy'],
                                        lambda done: self.step('Uploading the video', done * share))
            record.update(video_id=video['id'], url=f"https://youtu.be/{video['id']}", title=plan['title'],
                          privacy=(video.get('status') or {}).get('privacyStatus', plan['privacy']))
            if record['privacy'] != plan['privacy']:
                record['notes'].append(AUDIT_NOTE)
            if plan.get('thumbnail'):
                self.step('Setting the thumbnail', share + 2)
                try:
                    self.youtube.thumbnail(video['id'], plan['thumbnail'])
                except YouTubeError as exc:
                    record['notes'].append(f'Thumbnail not set ({exc}). Custom thumbnails need a phone-verified channel; upload it in YouTube Studio.')
            if plan.get('captions'):
                self.step('Adding subtitles', share + 3)
                try:
                    self.youtube.captions(video['id'], plan['captions'])
                    record['captions'] = True
                except YouTubeError as exc:
                    record['notes'].append(f'Subtitles not added ({exc}); upload captions.srt in YouTube Studio, Subtitles.')
            if plan.get('playlist'):
                self.step('Adding to the playlist', share + 5)
                try:
                    record['playlist_id'] = self.youtube.playlist(plan['playlist'])
                    self.youtube.add_to_playlist(record['playlist_id'], video['id'])
                except YouTubeError as exc:
                    record['notes'].append(f'Not added to the playlist: {exc}')
            record['shorts'] = []
            for number, short in enumerate(shorts, 1):
                base = share + 8 + (number - 1) * (90 - share) / len(shorts)
                self.step(f'Uploading Short {number} of {len(shorts)}', base)
                description = f"{short['hook']}\n\nFull video: {record['url']}\n\n#Shorts"
                made = self.youtube.upload(short['file'], snippet(short['title'], description, plan['tags']), plan['privacy'],
                                           lambda done: self.step(f'Uploading Short {number} of {len(shorts)}', base + done * (90 - share) / len(shorts)))
                record['shorts'].append({'video_id': made['id'], 'url': f"https://youtube.com/shorts/{made['id']}", 'title': short['title'],
                                         'privacy': (made.get('status') or {}).get('privacyStatus', plan['privacy'])})
            write_json_atomic(folder/'youtube.json', record)
            self.state.update(status='complete', step='Uploaded', percent=100, result=record)
        except Exception as exc:  # Any failure is reported to the studio; nothing half-uploaded is recorded as done.
            if record.get('video_id'):
                record['notes'].append(f'Stopped after the main video: {exc}')
                write_json_atomic(folder/'youtube.json', record)
            self.state.update(status='failed', error=str(exc)[:400], result=record if record.get('video_id') else None)


def episode_plan(jobs, project, body):
    """What to upload for an episode whose publish kit is current: video, metadata, thumbnail, playlist, Shorts."""
    shown = jobs.present(project)
    kit = shown.get('publish')
    if not kit:
        raise ValueError('Finish the video first: the upload uses its publish kit (thumbnail and description).')
    folder = jobs.store.folder(project['id'])
    video = folder/project['render' if shown.get('video_url') else 'draft_render']['file']
    seo = project.get('source', {}).get('seo') or {}
    title = body.get('title') or (seo.get('titles') or [project.get('topic') or 'Untitled'])[0]
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 100:
        raise ValueError('Choose a title of 1 to 100 characters.')
    privacy = body.get('privacy', 'public')
    if privacy not in PRIVACY:
        raise ValueError('Privacy must be public, unlisted or private.')
    plan = {'video': video, 'title': title.strip(), 'description': kit['description'], 'tags': kit.get('tags') or seo.get('tags') or [],
            'privacy': privacy, 'thumbnail': folder/project['publish']['thumbnail']['file']}
    if kit.get('captions_url') and body.get('captions', True):
        plan['captions'] = folder/project['publish']['captions']['file']
    workspace = getattr(jobs.workspaces, 'for_project', lambda _: None)(project['id'])
    if body.get('playlist', True) and workspace and workspace.get('kind') == 'series':
        plan['playlist'] = workspace['name']
    if body.get('shorts', True):
        specs, ready = seo.get('shorts') or [], {s['url'].split('?')[0] for s in kit.get('shorts') or [] if s.get('url')}
        plan['shorts'] = []
        for number, short in enumerate(project['publish'].get('shorts') or [], 1):
            if short.get('file') and f"/media/{project['id']}/short/{number}" in ready:
                spec = specs[number - 1] if number <= len(specs) else {}
                plan['shorts'].append({'file': folder/short['file'], 'hook': short['hook'],
                                       'title': spec.get('title') or f"{short['hook']} #Shorts"})
    return plan


def uploaded(folder: Path):
    """The record of this episode's upload, if it was uploaded."""
    try:
        return json.loads((folder/'youtube.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
