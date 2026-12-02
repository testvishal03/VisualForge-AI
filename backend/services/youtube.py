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
import re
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
# Manage the channel's videos and playlists; force-ssl is what YouTube requires to read and reply to comments.
ANALYTICS = 'https://youtubeanalytics.googleapis.com/v2/reports'
# A comment that asks or signals confusion: answer it, or add it to the viewer questions for the next script.
CONFUSED = re.compile(r"\b(?:confus\w*|(?:do ?n[o']?t|didn'?t|did not|can'?t|cannot) (?:understand|get it|follow)|lost me|i'?m lost|"
                      r"not clear|unclear|(?:can|could) you (?:please )?explain|explain (?:again|more|slowly)|"
                      r"what (?:is|are|does|do|exactly)|why (?:is|does|do|did)|how (?:does|do|is|did)|difference between|"
                      r"please explain|^explain\b|sama?jh? ?(?:nahi|nhi|na)\b|(?:nahi|nhi) sama?jh)", re.I)


def confused(text):
    return bool(CONFUSED.search(text or ''))
COMMENTS_SCOPE = 'https://www.googleapis.com/auth/youtube.force-ssl'
# Read-only YouTube Analytics: where viewers leave or rewind (the "YouTube Analytics API" must be enabled).
ANALYTICS_SCOPE = 'https://www.googleapis.com/auth/yt-analytics.readonly'
SCOPE = f'https://www.googleapis.com/auth/youtube {COMMENTS_SCOPE} {ANALYTICS_SCOPE}'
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
                  'access_token': token['access_token'], 'expires': time.time() + int(token.get('expires_in', 3600)) - 60,
                  # What the sign-in allows; older sign-ins lack the comment permission and must reconnect to reply.
                  'scope': token.get('scope') or previous.get('scope', '')}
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
        try:
            _, _, fresh = http('POST', TOKEN_URL, opener=self.opener, headers={'Content-Type': 'application/x-www-form-urlencoded'}, data=urlencode({
                'client_id': client['client_id'], 'client_secret': client['client_secret'], 'refresh_token': token['refresh_token'],
                'grant_type': 'refresh_token'}).encode())
        except YouTubeError as exc:
            if 'invalid_grant' not in str(exc) and 'expired' not in str(exc).lower() and 'revoked' not in str(exc).lower():
                raise
            # Google ends sign-ins after 7 days while the OAuth app is in Testing (or when access is removed):
            # forget the dead token so the studio shows Connect again, and say why.
            self.token_path.unlink(missing_ok=True)
            (self.folder/'channel.json').unlink(missing_ok=True)
            raise ValueError('Your YouTube sign-in has expired (Google ends it after 7 days while your Google Cloud app is in '
                             'Testing). Click "Connect YouTube channel" to sign in again.') from None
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
        result = {'configured': bool(self.client()), 'connected': bool(self.token()), 'can_comment': self.can_comment(), 'can_analyze': self.can_analyze()}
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

    def upload(self, path: Path, snippet, privacy, progress=lambda share: None, publish_at=None, notify=True):
        """Resumable upload in chunks; returns the created video resource. A scheduled video is private until publish_at.
        notify=False uploads without telling subscribers (for re-uploads and tests)."""
        size = path.stat().st_size
        _, headers, _ = self.call('POST', f'{UPLOAD}/videos?uploadType=resumable&part=snippet,status' + ('' if notify else '&notifySubscribers=false'),
                                  {'snippet': snippet, 'status': video_status(privacy, publish_at)},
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

    def playlists(self):
        """The channel's playlists, newest first: [{'id', 'title', 'count', 'privacy'}]."""
        found, token = [], ''
        while len(found) < 200:
            _, _, data = self.call('GET', f'{API}/playlists?part=snippet,contentDetails,status&mine=true&maxResults=50' + (f'&pageToken={token}' if token else ''))
            found += [{'id': item['id'], 'title': item['snippet']['title'], 'count': (item.get('contentDetails') or {}).get('itemCount', 0),
                       'privacy': (item.get('status') or {}).get('privacyStatus')} for item in data.get('items') or []]
            token = data.get('nextPageToken')
            if not token:
                break
        return found

    def videos(self, ids):
        """Current state of these videos on YouTube: {id: {title, privacy, publish_at, processing, views}}; deleted ones are missing."""
        if not ids:
            return {}
        _, _, data = self.call('GET', f'{API}/videos?part=snippet,status,statistics,processingDetails&id=' + ','.join(ids))
        return {item['id']: {'title': item['snippet']['title'], 'description': item['snippet'].get('description', ''),
                             'tags': item['snippet'].get('tags', []), 'privacy': item['status'].get('privacyStatus'),
                             'publish_at': item['status'].get('publishAt'), 'upload_status': item['status'].get('uploadStatus'),
                             'processing': (item.get('processingDetails') or {}).get('processingStatus'),
                             'views': int((item.get('statistics') or {}).get('viewCount', 0)),
                             'likes': int((item.get('statistics') or {}).get('likeCount', 0)),
                             'comments': int((item.get('statistics') or {}).get('commentCount', 0))} for item in data.get('items') or []}

    def can_comment(self):
        token = self.token() or {}
        return COMMENTS_SCOPE in (token.get('scope') or '').split()

    def can_analyze(self):
        token = self.token() or {}
        return ANALYTICS_SCOPE in (token.get('scope') or '').split()

    def retention(self, video_id):
        """Audience retention of one video: [{'at': share of the video 0-1, 'watch': share of views still
        watching (above 1 where people rewind), 'relative': compared with similar videos (0.5 = typical)}].
        Empty until the video has enough views for YouTube to report it."""
        if not self.can_analyze():
            raise ValueError('To read viewer retention, VisualForge needs one more permission: enable "YouTube Analytics API" for '
                             'your Google Cloud project, then click Disconnect and Connect YouTube channel again.')
        from datetime import date
        query = urlencode({'ids': 'channel==MINE', 'startDate': '2005-02-14', 'endDate': date.today().isoformat(),
                           'metrics': 'audienceWatchRatio,relativeRetentionPerformance', 'dimensions': 'elapsedVideoTimeRatio',
                           'filters': f'video=={video_id}'})
        _, _, data = self.call('GET', f'{ANALYTICS}?{query}')
        return [{'at': float(r[0]), 'watch': float(r[1]), 'relative': float(r[2])} for r in data.get('rows') or []]

    def comments(self, video_id, limit=20):
        """The newest top-level comments on a video, with whether the channel has already replied."""
        if not self.can_comment():
            raise ValueError('To read and answer comments, VisualForge needs one more permission: click Disconnect, then Connect YouTube channel again.')
        _, _, data = self.call('GET', f'{API}/commentThreads?part=snippet,replies&videoId={video_id}&maxResults={limit}&order=time&textFormat=plainText')
        channel = (json.loads((self.folder/'channel.json').read_text(encoding='utf-8')) if (self.folder/'channel.json').is_file() else {}).get('id')
        found = []
        for item in data.get('items') or []:
            top = item['snippet']['topLevelComment']['snippet']
            replies = [r['snippet'] for r in (item.get('replies') or {}).get('comments', [])]
            found.append({'id': item['snippet']['topLevelComment']['id'], 'author': top.get('authorDisplayName', ''),
                          'text': top.get('textDisplay') or top.get('textOriginal', ''), 'likes': top.get('likeCount', 0),
                          'published': top.get('publishedAt'), 'replies': item['snippet'].get('totalReplyCount', 0),
                          'answered': any((r.get('authorChannelId') or {}).get('value') == channel for r in replies) if channel else False,
                          'confused': confused(top.get('textDisplay') or top.get('textOriginal', ''))})
        # Confused viewers first: they are the comments that improve the next episode.
        return sorted(found, key=lambda c: not c['confused'])

    def reply(self, comment_id, text):
        """Answer a comment as the channel."""
        if not self.can_comment():
            raise ValueError('To answer comments, VisualForge needs one more permission: click Disconnect, then Connect YouTube channel again.')
        _, _, data = self.call('POST', f'{API}/comments?part=snippet', {'snippet': {'parentId': comment_id, 'textOriginal': text}})
        return {'id': data.get('id'), 'text': (data.get('snippet') or {}).get('textOriginal', text)}

    def update_video(self, video_id, title, description, tags, privacy, publish_at=None):
        """Change a video's title, description, tags and visibility (all of snippet and status are replaced)."""
        _, _, data = self.call('PUT', f'{API}/videos?part=snippet,status',
                               {'id': video_id, 'snippet': snippet(title, description, tags), 'status': video_status(privacy, publish_at)})
        return data

    def delete_video(self, video_id):
        self.call('DELETE', f'{API}/videos?id={video_id}')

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


def video_status(privacy, publish_at=None):
    """YouTube status: a scheduled video must be private, and becomes public at publish_at (UTC, ISO 8601)."""
    status = {'privacyStatus': 'private' if publish_at else privacy, 'selfDeclaredMadeForKids': False, 'embeddable': True}
    if publish_at:
        status['publishAt'] = publish_at
    return status


def schedule(value):
    """A publish time from the studio ('2026-10-24T18:30:00Z'): at least 15 minutes ahead and within a year."""
    from datetime import datetime, timedelta, timezone
    if not value:
        return None
    try:
        when = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    except ValueError:
        raise ValueError('Choose a publish date and time.') from None
    if when.tzinfo is None:
        raise ValueError('The publish time needs a time zone.')
    now = datetime.now(timezone.utc)
    if when < now + timedelta(minutes=15) or when > now + timedelta(days=365):
        raise ValueError('Schedule the video at least 15 minutes ahead and within a year.')
    return when.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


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
        self.state = {'status': 'running', 'project': project_id, 'upload_type': plan.get('upload_type', 'video'),
                      'step': 'Starting', 'percent': 0, 'started': time.time()}
        self.thread = threading.Thread(target=self.run, args=(project_id, folder, plan), daemon=True)
        self.thread.start()

    def step(self, text, percent=None):
        self.state.update(step=text, **({'percent': round(percent)} if percent is not None else {}))

    def run(self, project_id, folder, plan):
        if plan.get('upload_type') == 'shorts':
            self.run_shorts(project_id, folder, plan)
            return
        record = {'uploaded': time.time(), 'requested_privacy': plan['privacy'], 'notes': [], **({'publish_at': plan['publish_at']} if plan.get('publish_at') else {})}
        try:
            # A full-video upload is intentionally independent of Shorts.
            shorts = []
            share = 90
            self.step('Uploading the video', 0)
            video = self.youtube.upload(plan['video'], snippet(plan['title'], plan['description'], plan['tags']), plan['privacy'],
                                        lambda done: self.step('Uploading the video', done * share), plan.get('publish_at'), plan.get('notify', True))
            record.update(video_id=video['id'], url=f"https://youtu.be/{video['id']}", title=plan['title'],
                          privacy=(video.get('status') or {}).get('privacyStatus', plan['privacy']))
            expected = 'private' if plan.get('publish_at') else plan['privacy']
            if record['privacy'] != expected:
                record['notes'].append(AUDIT_NOTE)
            if plan.get('thumbnail'):
                self.step('Setting the thumbnail', share + 2)
                try:
                    self.youtube.thumbnail(video['id'], plan['thumbnail'])
                except Exception as exc:  # noted; the rest of the upload continues
                    record['notes'].append(f'Thumbnail not set ({exc}). Custom thumbnails need a phone-verified channel; upload it in YouTube Studio.')
            if plan.get('captions'):
                self.step('Adding subtitles', share + 3)
                try:
                    self.youtube.captions(video['id'], plan['captions'])
                    record['captions'] = True
                except Exception as exc:  # noted; the rest of the upload continues
                    record['notes'].append(f'Subtitles not added ({exc}); upload captions.srt in YouTube Studio, Subtitles.')
            if plan.get('playlist_id') or plan.get('playlist'):
                self.step('Adding to the playlist', share + 5)
                try:
                    record['playlist_id'] = plan.get('playlist_id') or self.youtube.playlist(plan['playlist'])
                    self.youtube.add_to_playlist(record['playlist_id'], video['id'])
                except Exception as exc:  # noted; the rest of the upload continues
                    record['notes'].append(f'Not added to the playlist: {exc}')
            if plan.get('previous'):
                # The previous episode's "Next in this series" line now links here.
                try:
                    if link_previous(self.youtube, plan['previous'], record['url']):
                        record['notes'].append("Linked this video from the previous episode's description.")
                except Exception as exc:
                    record['notes'].append(f"The previous episode's description was not updated: {exc}")
            record['shorts'] = []
            for number, short in enumerate(shorts, 1):
                base = share + 8 + (number - 1) * (90 - share) / len(shorts)
                self.step(f'Uploading Short {number} of {len(shorts)}', base)
                description = f"{short['hook']}\n\nFull video: {record['url']}\n\n#Shorts"
                made = self.youtube.upload(short['file'], snippet(short['title'], description, plan['tags']), plan['privacy'],
                                           lambda done: self.step(f'Uploading Short {number} of {len(shorts)}', base + done * (90 - share) / len(shorts)),
                                           plan.get('publish_at'), plan.get('notify', True))
                record['shorts'].append({'video_id': made['id'], 'url': f"https://youtube.com/shorts/{made['id']}", 'title': short['title'],
                                         'privacy': (made.get('status') or {}).get('privacyStatus', plan['privacy']),
                                         **({'publish_at': plan['publish_at']} if plan.get('publish_at') else {})})
            write_json_atomic(folder/'youtube.json', record)
            self.state.update(status='complete', step='Uploaded', percent=100, result=record)
        except Exception as exc:  # Any failure is reported to the studio; nothing half-uploaded is recorded as done.
            if record.get('video_id'):
                record['notes'].append(f'Stopped after the main video: {exc}')
                write_json_atomic(folder/'youtube.json', record)
            self.state.update(status='failed', error=str(exc)[:400], result=record if record.get('video_id') else None)

    def run_shorts(self, project_id, folder, plan):
        """Upload selected Shorts separately, preserving the existing full-video record."""
        record = uploaded(folder)
        if not record or not record.get('video_id'):
            self.state.update(status='failed', error='Upload the full video before uploading Shorts.', result=None)
            return
        record['shorts'] = list(record.get('shorts') or [])
        shorts = plan.get('shorts') or []
        if not shorts:
            self.state.update(status='failed', error='Select one or more Shorts to upload.', result=record)
            return
        try:
            total = len(shorts)
            for number, short in enumerate(shorts, 1):
                label = f'Uploading Short {number} of {total}'
                base = (number - 1) * 90 / total
                self.step(label, base)
                description = f"{short['hook']}\n\nFull video: {plan['full_video_url']}\n\n#Shorts"
                made = self.youtube.upload(
                    short['file'], snippet(short['title'], description, plan.get('tags') or []), plan['privacy'],
                    lambda done, label=label, base=base: self.step(label, base + done * 90 / total),
                    plan.get('publish_at'), plan.get('notify', True))
                record['shorts'].append({
                    'video_id': made['id'], 'url': f"https://youtube.com/shorts/{made['id']}", 'title': short['title'],
                    'privacy': (made.get('status') or {}).get('privacyStatus', plan['privacy']),
                    **({'publish_at': plan['publish_at']} if plan.get('publish_at') else {}),
                })
                # Persist each Short immediately so a later failure does not hide successful uploads.
                write_json_atomic(folder/'youtube.json', record)
            self.state.update(status='complete', step='Shorts uploaded', percent=100, result=record)
        except Exception as exc:
            record.setdefault('notes', []).append(f'Shorts upload stopped: {exc}')
            write_json_atomic(folder/'youtube.json', record)
            self.state.update(status='failed', error=str(exc)[:400], result=record)


NEXT_LINE = 'Next in this series:'


def link_previous(youtube, video_id, url):
    """Add `url` to the "Next in this series" line of a video's description, keeping everything else.
    False when the video is gone or its description has no such line (or already has a link)."""
    current = youtube.videos([video_id]).get(video_id)
    if not current:
        return False
    lines = current['description'].split('\n')
    at = next((i for i, line in enumerate(lines) if line.startswith(NEXT_LINE)), None)
    if at is None or 'youtu' in lines[at]:
        return False
    lines[at] = f'{lines[at].rstrip()} {url}'
    youtube.update_video(video_id, current['title'], '\n'.join(lines), current.get('tags') or [], current['privacy'], current.get('publish_at'))
    return True


def series_links(jobs, project):
    """Links for the description, from real uploads only: the series playlist, the previous episode,
    and the channel's subscribe link. [] when there are none."""
    workspace = jobs.workspaces.for_project(project['id']) if hasattr(jobs, 'workspaces') else None
    lines = []
    if workspace and workspace.get('kind') == 'series':
        episodes = workspace['episodes']
        records = {pid: uploaded(jobs.store.folder(pid)) or {} for pid in episodes}
        playlist = next((r['playlist_id'] for r in records.values() if r.get('playlist_id')), None)
        if playlist:
            lines.append(f'Watch the whole series: https://www.youtube.com/playlist?list={playlist}')
        earlier = episodes[:episodes.index(project['id'])] if project['id'] in episodes else []
        previous = next((records[pid] for pid in reversed(earlier) if records[pid].get('video_id')), None)
        if previous:
            lines.append(f"Previous episode: {previous.get('title') or 'watch it here'} {previous['url']}")
    channel = jobs.root/'data/youtube/channel.json' if hasattr(jobs, 'root') else None
    if channel and channel.is_file():
        try:
            channel_id = json.loads(channel.read_text(encoding='utf-8')).get('id')
        except (OSError, ValueError):
            channel_id = None
        if channel_id:
            lines.append(f'Subscribe for the next lesson: https://www.youtube.com/channel/{channel_id}?sub_confirmation=1')
    return lines


def previous_video(jobs, project):
    """The YouTube id of the series episode uploaded just before this one, or None."""
    workspace = jobs.workspaces.for_project(project['id']) if hasattr(jobs, 'workspaces') else None
    if not workspace or workspace.get('kind') != 'series' or project['id'] not in workspace['episodes']:
        return None
    episodes = workspace['episodes']
    for pid in reversed(episodes[:episodes.index(project['id'])]):
        record = uploaded(jobs.store.folder(pid)) or {}
        if record.get('video_id'):
            return record['video_id']
    return None


def episode_plan(jobs, project, body):
    """What to upload for an episode whose publish kit is current: video, metadata, thumbnail, playlist, Shorts."""
    shown = jobs.present(project)
    kit = shown.get('publish')
    if not kit:
        raise ValueError('Finish the video first: the upload uses its publish kit (thumbnail and description).')
    folder = jobs.store.folder(project['id'])
    if shown.get('video_url') or shown.get('draft_url'):
        kind = 'render' if shown.get('video_url') else 'draft_render'
    else:  # the last finished render, made before an update or a settings change
        kind = 'render' if '/video?' in (shown.get('previous_export_url') or '') else 'draft_render'
    video = folder/project[kind]['file']
    seo = project.get('source', {}).get('seo') or {}
    title = body.get('title') or (seo.get('titles') or [project.get('topic') or 'Untitled'])[0]
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 100:
        raise ValueError('Choose a title of 1 to 100 characters.')
    privacy = body.get('privacy', 'public')
    if privacy not in PRIVACY:
        raise ValueError('Privacy must be public, unlisted or private.')
    description = body.get('description', kit['description'])
    if not isinstance(description, str) or not description.strip() or len(description) > 5000:
        raise ValueError('The description must be 1 to 5000 characters.')
    plan = {'video': video, 'title': title.strip(), 'description': description.strip(), 'tags': kit.get('tags') or seo.get('tags') or [],
            **({'previous': previous_video(jobs, project)} if body.get('link_previous', True) is not False and previous_video(jobs, project) else {}),
            'notify': body.get('notify', True) is not False,
            'privacy': privacy, 'thumbnail': folder/project['publish']['thumbnail']['file']}
    publish_at = schedule(body.get('publish_at'))
    if publish_at:
        plan['publish_at'] = publish_at
    upload_type = body.get('upload_type', 'video')
    if upload_type not in ('video', 'shorts'):
        raise ValueError('Choose a full video or Shorts upload.')
    if upload_type == 'shorts':
        existing = uploaded(folder)
        if not existing or not existing.get('video_id'):
            raise ValueError('Upload the full video first. Shorts are uploaded separately and link back to it.')
        chosen = body.get('shorts')
        available = project.get('publish', {}).get('shorts') or []
        if not isinstance(chosen, list) or not chosen or any(type(number) is not int or number < 1 or number > len(available) for number in chosen):
            raise ValueError('Select one or more available Shorts to upload.')
        specs = seo.get('shorts') or []
        ready = {s['url'].split('?')[0] for s in kit.get('shorts') or [] if s.get('url')}
        shorts = []
        for number, short in enumerate(available, 1):
            if number not in chosen:
                continue
            if short.get('file') and f"/media/{project['id']}/short/{number}" in ready:
                spec = specs[number - 1] if number <= len(specs) else {}
                shorts.append({'file': folder/short['file'], 'hook': short['hook'],
                               'title': spec.get('title') or f"{short['hook']} #Shorts"})
        if not shorts:
            raise ValueError('The selected Shorts are not ready. Regenerate the publish kit and try again.')
        return {'upload_type': 'shorts', 'full_video_url': existing.get('url') or f"https://youtu.be/{existing['video_id']}",
                'shorts': shorts, 'tags': plan['tags'], 'privacy': privacy, 'notify': plan['notify'],
                **({'publish_at': publish_at} if publish_at else {})}
    # The full-video action never includes Shorts; those have their own upload action.
    plan['upload_type'] = 'video'
    if kit.get('captions_url') and body.get('captions', True):
        plan['captions'] = folder/project['publish']['captions']['file']
    # Playlist: an existing one chosen by id, a new one by name, or none.
    playlist_id, new_playlist = body.get('playlist_id'), body.get('new_playlist')
    if playlist_id:
        if not isinstance(playlist_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{2,64}', playlist_id):
            raise ValueError('Choose a playlist from the list.')
        plan['playlist_id'] = playlist_id
    elif new_playlist:
        if not isinstance(new_playlist, str) or not 1 <= len(new_playlist.strip()) <= 150:
            raise ValueError('Name the new playlist (at most 150 characters).')
        plan['playlist'] = new_playlist.strip()
    elif body.get('playlist') is True:
        workspace = getattr(jobs.workspaces, 'for_project', lambda _: None)(project['id'])
        if workspace and workspace.get('kind') == 'series':
            plan['playlist'] = workspace['name']
    return plan


def manage(youtube, folder: Path, video_id, action, body=None):
    """Edit or delete one video (the episode or one of its Shorts) uploaded from this project, and keep the record in step."""
    record = uploaded(folder)
    if not record:
        raise ValueError('This video has not been uploaded from VisualForge.')
    items = [record] + list(record.get('shorts') or [])
    item = next((i for i in items if i.get('video_id') == video_id), None)
    if item is None:
        raise ValueError('That video does not belong to this project.')
    if action == 'delete':
        youtube.delete_video(video_id)
        if item is record:
            record.update(deleted=time.time())
            record.pop('video_id', None)
        else:
            record['shorts'] = [s for s in record['shorts'] if s is not item]
    elif action == 'update':
        body = body or {}
        title = body.get('title')
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 100:
            raise ValueError('Choose a title of 1 to 100 characters.')
        description = body.get('description', '')
        if not isinstance(description, str) or len(description) > 5000:
            raise ValueError('The description can be at most 5000 characters.')
        tags = body.get('tags', [])
        if not isinstance(tags, list) or any(not isinstance(t, str) for t in tags):
            raise ValueError('Tags are a list of words or phrases.')
        privacy = body.get('privacy', 'public')
        if privacy not in PRIVACY:
            raise ValueError('Privacy must be public, unlisted or private.')
        publish_at = schedule(body.get('publish_at'))
        result = youtube.update_video(video_id, title.strip(), description, [t.strip() for t in tags if t.strip()], privacy, publish_at)
        status = (result or {}).get('status') or {}
        item.update(title=title.strip(), privacy=status.get('privacyStatus', 'private' if publish_at else privacy))
        item.pop('publish_at', None)
        if publish_at:
            item['publish_at'] = publish_at
    elif action == 'refresh':
        current = youtube.videos([i['video_id'] for i in items if i.get('video_id')])
        for i in items:
            if i.get('video_id') in current:
                info = current[i['video_id']]
                i.update(title=info['title'], privacy=info['privacy'], views=info['views'], likes=info['likes'], comments=info['comments'], processing=info['processing'])
                i.pop('publish_at', None)
                if info['publish_at']:
                    i['publish_at'] = info['publish_at']
            elif i.get('video_id'):
                i['missing'] = True  # deleted in YouTube Studio
    else:
        raise ValueError('Unknown video action')
    write_json_atomic(folder/'youtube.json', record)
    return record


def details(youtube, folder: Path, video_id):
    """Title, description, tags and visibility of one uploaded video, for the studio's edit form."""
    record = uploaded(folder) or {}
    ids = [record.get('video_id')] + [s.get('video_id') for s in record.get('shorts') or []]
    if video_id not in ids:
        raise ValueError('That video does not belong to this project.')
    info = youtube.videos([video_id]).get(video_id)
    if not info:
        raise ValueError('YouTube no longer has this video (it may have been deleted in YouTube Studio).')
    return info


def uploaded(folder: Path):
    """The record of this episode's upload, if it was uploaded."""
    try:
        return json.loads((folder/'youtube.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
