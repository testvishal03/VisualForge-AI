import io
import json
import tempfile
import time
import unittest
from email.message import Message
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from backend.services import youtube as yt

CLIENT = json.dumps({'installed': {'client_id': 'abc.apps.googleusercontent.com', 'client_secret': 'secret', 'project_id': 'p'}})


def headers(**values):
    message = Message()
    for key, value in values.items():
        message[key.replace('_', '-')] = value
    return message


class Response:
    def __init__(self, status=200, body=None, **head):
        self.status, self.raw = status, json.dumps(body).encode() if body is not None else b''
        self.headers = headers(**({'Content_Type': 'application/json'} if body is not None else {}), **head)

    def read(self):
        return self.raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FakeGoogle:
    """Answers the few Google endpoints the uploader uses, recording every request."""

    def __init__(self, privacy=None):
        self.requests, self.received, self.privacy = [], {}, privacy
        self.videos = 0
        self.scope = yt.SCOPE

    def __call__(self, request, timeout=None):
        url, method = request.full_url, request.get_method()
        self.requests.append((method, url, request.headers, request.data))
        if url == yt.TOKEN_URL:
            return Response(body={'access_token': 'token', 'refresh_token': 'refresh', 'expires_in': 3600, 'scope': self.scope})
        if '/channels?' in url:
            return Response(body={'items': [{'id': 'UC1', 'snippet': {'title': 'My Channel'}}]})
        if '/videos?uploadType=resumable' in url:
            self.videos += 1
            self.metadata = json.loads(request.data)
            return Response(Location=f'https://upload.example/session{self.videos}')
        if url.startswith('https://upload.example/'):
            first, rest = request.headers['Content-range'].split(' ')[1].split('-')
            last, total = map(int, rest.split('/'))
            self.received[url] = self.received.get(url, b'') + request.data
            if last + 1 < total:
                raise HTTPError(url, 308, 'Resume Incomplete', headers(Range=f'bytes=0-{last}'), io.BytesIO(b''))
            privacy = self.privacy or self.metadata['status']['privacyStatus']
            return Response(body={'id': f'vid{url[-1]}', 'status': {'privacyStatus': privacy}})
        if '/thumbnails/set' in url:
            raise HTTPError(url, 403, 'Forbidden', headers(Content_Type='application/json'),
                            io.BytesIO(json.dumps({'error': {'message': 'The user is not allowed to set custom thumbnails'}}).encode()))
        if '/playlists?' in url and method == 'POST':
            self.created_playlist = json.loads(request.data)['snippet']['title']
            return Response(body={'id': 'PLnew'})
        if '/playlists?' in url and method == 'GET':
            return Response(body={'items': [{'id': 'PL1', 'snippet': {'title': 'Machine Learning'}, 'contentDetails': {'itemCount': 4},
                                             'status': {'privacyStatus': 'public'}}]})
        if url.startswith(f'{yt.API}/videos?part=snippet,status') and method == 'PUT':
            self.updated = json.loads(request.data)
            return Response(body={'id': self.updated['id'], 'status': {'privacyStatus': self.updated['status']['privacyStatus']}})
        if url.startswith(f'{yt.API}/videos?id=') and method == 'DELETE':
            self.deleted = url.split('=')[-1]
            return Response(204)
        if url.startswith(f'{yt.API}/videos?part=snippet,status,statistics'):
            ids = url.split('&id=')[1].split(',')
            return Response(body={'items': [{'id': i, 'snippet': {'title': f'Live {i}', 'description': 'd', 'tags': ['t']},
                                             'status': {'privacyStatus': 'private', 'publishAt': '2030-01-01T10:00:00Z', 'uploadStatus': 'processed'},
                                             'statistics': {'viewCount': '12'}} for i in ids if i != 'gone']})
        if '/commentThreads?' in url:
            return Response(body={'items': [{'snippet': {'totalReplyCount': 1, 'topLevelComment': {'id': 'c1', 'snippet': {
                'authorDisplayName': 'Learner', 'textDisplay': 'Please explain supervised vs unsupervised', 'likeCount': 3,
                'publishedAt': '2026-10-20T10:00:00Z'}}}, 'replies': {'comments': [{'snippet': {'authorChannelId': {'value': 'UC1'}}}]}}]})
        if url.startswith(f'{yt.API}/comments?part=snippet') and method == 'POST':
            self.replied = json.loads(request.data)
            return Response(body={'id': 'r1', 'snippet': {'textOriginal': self.replied['snippet']['textOriginal']}})
        if url.startswith(yt.ANALYTICS):
            self.analytics = url
            # Viewers drift away slowly, leave fast between 40 % and 50 %, and rewind around 70 %.
            curve = [1 - .3 * i / 100 - (.25 if i > 45 else .25 * max(0, i - 40) / 5 if i > 40 else 0) + (.06 if 68 <= i <= 72 else 0)
                     for i in range(1, 101)]
            return Response(body={'rows': [[i / 100, round(w, 4), .5] for i, w in enumerate(curve, 1)]})
        if '/captions?' in url:
            self.caption_upload = request.data
            return Response(body={'id': 'caption'})
        if '/playlistItems' in url:
            return Response(body={'id': 'item'})
        raise AssertionError(f'unexpected request {method} {url}')


class YouTubeTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        self.google = FakeGoogle()
        self.youtube = yt.YouTube(self.root/'youtube', opener=self.google)

    def tearDown(self):
        self.folder.cleanup()

    def connect(self):
        self.youtube.save_client(CLIENT)
        url = self.youtube.connect_url('http://127.0.0.1:8765/')
        query = parse_qs(urlsplit(url).query)
        self.assertEqual(query['code_challenge_method'], ['S256'])
        self.assertEqual(query['access_type'], ['offline'])
        self.assertTrue(self.youtube.is_callback(query['state'][0]))
        return self.youtube.finish(query['state'][0], 'code')

    def test_client_file_is_checked(self):
        for bad in ('not json', '{}', json.dumps({'installed': {'client_id': 'x', 'client_secret': 'y'}})):
            with self.assertRaises(ValueError):
                self.youtube.save_client(bad)
        self.assertFalse(self.youtube.status()['configured'])

    def test_connect_saves_tokens_and_channel_once(self):
        self.assertEqual(self.connect(), {'id': 'UC1', 'title': 'My Channel'})
        exchange = parse_qs(self.google.requests[0][3].decode())
        self.assertIn('code_verifier', exchange)
        self.assertEqual(self.youtube.status(), {'configured': True, 'connected': True, 'can_comment': True, 'can_analyze': True,
                                                 'channel': {'id': 'UC1', 'title': 'My Channel'}})
        with self.assertRaises(ValueError):
            self.youtube.finish('used-state', 'code')

    def test_status_explains_a_channel_that_cannot_be_read(self):
        self.connect()
        (self.root/'youtube/channel.json').unlink()
        broken = lambda request, timeout=None: (_ for _ in ()).throw(HTTPError(request.full_url, 403, 'Forbidden', headers(Content_Type='application/json'),
            io.BytesIO(json.dumps({'error': {'message': 'YouTube Data API v3 has not been used in project 1 before or it is disabled.'}}).encode())))
        self.youtube.opener = broken
        status = self.youtube.status()
        self.assertTrue(status['connected'])
        self.assertIn('has not been used', status['channel_error'])
        self.youtube.opener = self.google
        self.assertIn('has not been used', self.youtube.status()['channel_error'], 'asked again only after a minute')
        self.youtube.channel_checked = 0
        self.assertEqual(self.youtube.status()['channel']['title'], 'My Channel')

    def test_schedule_and_status(self):
        from datetime import datetime, timedelta, timezone
        soon = (datetime.now(timezone.utc) + timedelta(days=2)).replace(microsecond=0)
        self.assertEqual(yt.schedule(soon.isoformat()), soon.strftime('%Y-%m-%dT%H:%M:%SZ'))
        self.assertIsNone(yt.schedule(None))
        for bad in ((datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(), '2020-01-01T00:00:00Z', 'tomorrow', '2030-01-01T10:00:00'):
            with self.assertRaises(ValueError):
                yt.schedule(bad)
        self.assertEqual(yt.video_status('public', '2030-01-01T10:00:00Z'),
                         {'privacyStatus': 'private', 'selfDeclaredMadeForKids': False, 'embeddable': True, 'publishAt': '2030-01-01T10:00:00Z'})

    def test_playlists_and_managing_uploaded_videos(self):
        self.connect()
        self.assertEqual(self.youtube.playlists(), [{'id': 'PL1', 'title': 'Machine Learning', 'count': 4, 'privacy': 'public'}])
        folder = self.root/'project'
        folder.mkdir()
        (folder/'youtube.json').write_text(json.dumps({'video_id': 'vid1', 'title': 'Old', 'privacy': 'public', 'url': 'u',
                                                       'shorts': [{'video_id': 'vid2', 'title': 'S', 'privacy': 'public'}, {'video_id': 'gone', 'title': 'G'}]}))
        from datetime import datetime, timedelta, timezone
        when = (datetime.now(timezone.utc) + timedelta(days=3)).strftime('%Y-%m-%dT%H:%M:%SZ')
        record = yt.manage(self.youtube, folder, 'vid1', 'update', {'title': 'New title', 'description': 'About', 'tags': ['ml'],
                                                                    'privacy': 'public', 'publish_at': when})
        self.assertEqual(self.google.updated['status']['publishAt'], when)
        self.assertEqual((record['title'], record['privacy'], record['publish_at']), ('New title', 'private', when))
        record = yt.manage(self.youtube, folder, 'vid2', 'refresh')
        self.assertEqual(record['shorts'][0]['views'], 12)
        self.assertTrue(record['shorts'][1]['missing'], 'deleted in YouTube Studio')
        record = yt.manage(self.youtube, folder, 'vid2', 'delete')
        self.assertEqual(self.google.deleted, 'vid2')
        self.assertEqual([s['video_id'] for s in record['shorts']], ['gone'])
        self.assertEqual(yt.uploaded(folder)['shorts'], record['shorts'])
        with self.assertRaisesRegex(ValueError, 'does not belong'):
            yt.manage(self.youtube, folder, 'someone-else', 'delete')
        self.assertEqual(yt.details(self.youtube, folder, 'vid1')['title'], 'Live vid1')

    def test_comments_and_replies(self):
        self.connect()
        comments = self.youtube.comments('vid1')
        self.assertEqual((comments[0]['author'], comments[0]['text'], comments[0]['answered']), ('Learner', 'Please explain supervised vs unsupervised', True))
        self.assertTrue(comments[0]['confused'], 'asking for an explanation is a confused comment')
        self.assertFalse(yt.confused('You explain so well, thank you!'))
        self.assertTrue(yt.confused('sir samajh nahi aaya loss wala part'))
        self.assertEqual(self.youtube.reply('c1', 'Next episode!')['text'], 'Next episode!')
        self.assertEqual(self.google.replied['snippet']['parentId'], 'c1')
        # A sign-in from before comments were supported must reconnect once.
        token = self.youtube.token(); token['scope'] = 'https://www.googleapis.com/auth/youtube'
        (self.root/'youtube/token.json').write_text(json.dumps(token), encoding='utf-8')
        self.assertFalse(self.youtube.status()['can_comment'])
        with self.assertRaisesRegex(ValueError, 'Connect YouTube channel again'):
            self.youtube.comments('vid1')

    def test_retention_is_mapped_onto_scenes(self):
        self.connect()
        curve = self.youtube.retention('vid1')
        self.assertIn('filters=video%3D%3Dvid1', self.google.analytics)
        self.assertEqual(len(curve), 100)
        from backend.services.retention import report
        # Ten 10-second scenes (10.5 s on screen each), no bookends: the drop lands in scene 5, the rewind in scene 7 or 8.
        data = {'style': {}, 'scenes': [{'headline': f'Scene {n}', 'duration': 10} for n in range(1, 11)]}
        result = report(curve, data)
        self.assertTrue(result['ready'])
        self.assertEqual(result['leaves'][0], 5)
        self.assertTrue(set(result['rewinds']) & {7, 8}, result['rewinds'])
        self.assertNotIn(1, result['leaves'], 'the opening is never singled out')
        self.assertFalse(report(curve[:5], data)['ready'])
        # A sign-in from before retention was supported must reconnect once.
        token = self.youtube.token(); token['scope'] = yt.SCOPE.replace(yt.ANALYTICS_SCOPE, '').strip()
        (self.root/'youtube/token.json').write_text(json.dumps(token), encoding='utf-8')
        self.assertFalse(self.youtube.status()['can_analyze'])
        with self.assertRaisesRegex(ValueError, 'YouTube Analytics API'):
            self.youtube.retention('vid1')

    def test_expired_sign_in_asks_to_connect_again(self):
        self.connect()
        token = self.youtube.token()
        token['expires'] = time.time() - 1
        (self.root/'youtube/token.json').write_text(json.dumps(token), encoding='utf-8')
        self.youtube.opener = lambda request, timeout=None: (_ for _ in ()).throw(HTTPError(request.full_url, 400, 'Bad Request', headers(Content_Type='application/json'),
            io.BytesIO(json.dumps({'error': 'invalid_grant', 'error_description': 'Token has been expired or revoked.'}).encode())))
        with self.assertRaisesRegex(ValueError, 'sign in again'):
            self.youtube.access_token()
        self.assertFalse(self.youtube.status()['connected'], 'the studio shows Connect again')

    def test_expired_access_token_is_refreshed(self):
        self.connect()
        token = self.youtube.token()
        token['expires'] = time.time() - 1
        (self.root/'youtube/token.json').write_text(json.dumps(token), encoding='utf-8')
        self.assertEqual(self.youtube.access_token(), 'token')
        self.assertEqual(parse_qs(self.google.requests[-1][3].decode())['grant_type'], ['refresh_token'])

    def test_resumable_upload_sends_every_chunk(self):
        self.connect()
        video = self.root/'video.mp4'
        video.write_bytes(bytes(range(256)) * 100)
        old, yt.CHUNK = yt.CHUNK, 10_000
        try:
            shares = []
            made = self.youtube.upload(video, yt.snippet('Title', 'About', ['a']), 'public', shares.append)
        finally:
            yt.CHUNK = old
        self.assertEqual(made['id'], 'vid1')
        self.assertEqual(self.google.received['https://upload.example/session1'], video.read_bytes())
        self.assertEqual(shares[-1], 1.0)
        self.assertEqual(self.google.metadata['snippet']['categoryId'], yt.EDUCATION)
        self.assertFalse(self.google.metadata['status']['selfDeclaredMadeForKids'])
        self.assertNotIn('notifySubscribers', self.google.requests[-2][1])
        self.youtube.upload(video, yt.snippet('Test', 'About', []), 'private', notify=False)
        self.assertIn('notifySubscribers=false', next(u for m, u, *_ in reversed(self.google.requests) if 'uploadType=resumable' in u))

    def test_episode_plan_separates_full_video_and_explicit_shorts(self):
        folder = self.root/'p1'
        folder.mkdir()
        project = {'id': 'p1', 'topic': 'ML', 'render': {'file': 'video.mp4'}, 'source': {'seo': {'shorts': [{'title': 'One'}, {'title': 'Two'}]}},
                   'publish': {'thumbnail': {'file': 'thumbnail.png'}, 'shorts': [{'file': 'short-1.mp4', 'hook': 'A'}, {'file': 'short-2.mp4', 'hook': 'B'}]}}
        kit = {'description': 'Kit text', 'tags': ['ml'], 'shorts': [{'url': '/media/p1/short/1?v=1'}, {'url': '/media/p1/short/2?v=2'}]}
        jobs = type('Jobs', (), {'present': lambda self, p: {'publish': kit, 'video_url': '/media/p1/video?v=1'},
                                 'store': type('Store', (), {'folder': lambda self, i: folder})()})()
        plan = yt.episode_plan(jobs, project, {'title': ' Mine ', 'description': 'Edited', 'shorts': [2], 'notify': False})
        self.assertEqual((plan['title'], plan['description'], plan['notify']), ('Mine', 'Edited', False))
        self.assertEqual(plan['upload_type'], 'video')
        self.assertNotIn('shorts', plan, 'the full-video action must never include Shorts')
        self.assertEqual(yt.episode_plan(jobs, project, {})['description'], 'Kit text')
        with self.assertRaisesRegex(ValueError, 'Upload the full video first'):
            yt.episode_plan(jobs, project, {'upload_type': 'shorts', 'shorts': [2]})
        (folder/'youtube.json').write_text(json.dumps({'video_id': 'full1', 'url': 'https://youtu.be/full1'}), encoding='utf-8')
        shorts_plan = yt.episode_plan(jobs, project, {'upload_type': 'shorts', 'shorts': [2]})
        self.assertEqual(shorts_plan['full_video_url'], 'https://youtu.be/full1')
        self.assertEqual([s['title'] for s in shorts_plan['shorts']], ['Two'])
        for bad in ({'description': '  '}, {'upload_type': 'shorts', 'shorts': ['1']}, {'upload_type': 'shorts', 'shorts': [3]}):
            with self.assertRaises(ValueError):
                yt.episode_plan(jobs, project, bad)

    def test_snippet_respects_youtube_limits(self):
        meta = yt.snippet('x' * 150, 'Use <this> & that', ['machine learning'] * 40)
        self.assertEqual(len(meta['title']), 100)
        self.assertNotIn('<', meta['description'])
        self.assertLessEqual(sum(len(t) + 2 for t in meta['tags']) + len(meta['tags']), 500 + len(meta['tags']) * 3)

    def test_episode_upload_reports_forced_private_and_thumbnail_problem(self):
        self.google.privacy = 'private'
        self.connect()
        folder = self.root/'project'
        folder.mkdir()
        for name in ('video.mp4', 'short-1.mp4', 'thumbnail.png', 'captions.srt'):
            (folder/name).write_bytes(b'data')
        uploads = yt.Uploads(self.youtube)
        uploads.start('p1', folder, {'video': folder/'video.mp4', 'title': 'What Is ML?', 'description': 'About ML', 'tags': ['ml'],
                                     'privacy': 'public', 'thumbnail': folder/'thumbnail.png', 'playlist': 'machine learning', 'captions': folder/'captions.srt',
                                     'shorts': [{'file': folder/'short-1.mp4', 'hook': 'Why rules fail', 'title': 'Why rules fail #Shorts'}]})
        uploads.thread.join(10)
        self.assertEqual(uploads.state['status'], 'complete', uploads.state)
        record = yt.uploaded(folder)
        self.assertEqual((record['video_id'], record['privacy'], record['playlist_id']), ('vid1', 'private', 'PL1'))
        self.assertEqual(record['shorts'], [], 'full-video upload must not upload Shorts even if legacy data is sent')
        self.assertEqual(self.google.videos, 1)
        self.assertTrue(any('private' in note for note in record['notes']))
        self.assertTrue(any('Thumbnail not set' in note for note in record['notes']))
        self.assertTrue(record['captions'])
        self.assertIn(b'"videoId": "vid1"', self.google.caption_upload)

        project = {'id': 'p1', 'topic': 'ML', 'render': {'file': 'video.mp4'},
                   'source': {'seo': {'shorts': [{'title': 'Why rules fail #Shorts'}]}},
                   'publish': {'thumbnail': {'file': 'thumbnail.png'}, 'shorts': [{'file': 'short-1.mp4', 'hook': 'Why rules fail'}]}}
        kit = {'description': 'About ML', 'tags': ['ml'], 'shorts': [{'url': '/media/p1/short/1?v=1'}]}
        jobs = type('Jobs', (), {'present': lambda self, p: {'publish': kit, 'video_url': '/media/p1/video?v=1'},
                                 'store': type('Store', (), {'folder': lambda self, i: folder})()})()
        short_plan = yt.episode_plan(jobs, project, {'upload_type': 'shorts', 'shorts': [1], 'privacy': 'private',
                                                      'publish_at': '2027-01-01T10:00:00Z'})
        short_uploads = yt.Uploads(self.youtube)
        short_uploads.start('p1', folder, short_plan)
        short_uploads.thread.join(10)
        self.assertEqual(short_uploads.state['status'], 'complete', short_uploads.state)
        record = yt.uploaded(folder)
        self.assertEqual(record['video_id'], 'vid1', 'Shorts upload must preserve the full-video record')
        self.assertEqual(record['shorts'][0]['url'], 'https://youtube.com/shorts/vid2')
        self.assertEqual(record['shorts'][0]['publish_at'], '2027-01-01T10:00:00Z')
        short_meta = self.google.metadata['snippet']
        self.assertIn('https://youtu.be/vid1', short_meta['description'])


if __name__ == '__main__':
    unittest.main()


class SeriesLinkTests(unittest.TestCase):
    def test_the_previous_episode_links_to_the_new_one(self):
        class Stub:
            def __init__(self, description):
                self.description, self.updated = description, None
            def videos(self, ids):
                return {ids[0]: {'title': 'Ep 1', 'description': self.description, 'tags': ['ml'], 'privacy': 'public', 'publish_at': None}}
            def update_video(self, *args):
                self.updated = args
        stub = Stub('About ML.\n\nNext in this series: Decision Trees\n\n#ML')
        self.assertTrue(yt.link_previous(stub, 'old', 'https://youtu.be/new'))
        self.assertEqual(stub.updated[2], 'About ML.\n\nNext in this series: Decision Trees https://youtu.be/new\n\n#ML')
        self.assertEqual(stub.updated[3:5], (['ml'], 'public'), 'title, tags and visibility stay as they are')
        linked = Stub(stub.updated[2])
        self.assertFalse(yt.link_previous(linked, 'old', 'https://youtu.be/other'), 'an existing link is kept')
        self.assertFalse(yt.link_previous(Stub('No next line.'), 'old', 'https://youtu.be/new'))

    def test_series_links_come_from_real_uploads(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for pid, record in (('a' * 12, {'video_id': 'v1', 'url': 'https://youtu.be/v1', 'title': 'Ep 1', 'playlist_id': 'PL9'}),
                                ('b' * 12, None), ('c' * 12, None)):
                (root/'editor'/pid).mkdir(parents=True)
                if record:
                    (root/'editor'/pid/'youtube.json').write_text(json.dumps(record), encoding='utf-8')
            (root/'data/youtube').mkdir(parents=True)
            (root/'data/youtube/channel.json').write_text(json.dumps({'id': 'UC1', 'title': 'Mine'}), encoding='utf-8')
            space = {'kind': 'series', 'episodes': ['a' * 12, 'b' * 12, 'c' * 12]}
            jobs = type('Jobs', (), {'root': root, 'store': type('S', (), {'folder': lambda self, pid: root/'editor'/pid})(),
                                     'workspaces': type('W', (), {'for_project': lambda self, pid: space})()})()
            links = yt.series_links(jobs, {'id': 'c' * 12})
            self.assertEqual(links, ['Watch the whole series: https://www.youtube.com/playlist?list=PL9',
                                     'Previous episode: Ep 1 https://youtu.be/v1',
                                     'Subscribe for the next lesson: https://www.youtube.com/channel/UC1?sub_confirmation=1'])
            self.assertEqual(yt.previous_video(jobs, {'id': 'c' * 12}), 'v1')
            self.assertIsNone(yt.previous_video(jobs, {'id': 'a' * 12}))


class UploadRobustnessTests(unittest.TestCase):
    def test_a_failed_optional_step_does_not_stop_the_shorts(self):
        google = FakeGoogle()
        def flaky(request, timeout=None):
            if '/captions?' in request.full_url:
                raise ConnectionResetError('connection dropped')
            return google(request, timeout)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            youtube = yt.YouTube(root/'youtube', opener=google)
            youtube.save_client(CLIENT)
            state = parse_qs(urlsplit(youtube.connect_url('http://127.0.0.1:8765/')).query)['state'][0]
            youtube.finish(state, 'code')
            youtube.opener = flaky
            for name in ('video.mp4', 'short-1.mp4', 'captions.srt'):
                (root/name).write_bytes(b'data')
            uploads = yt.Uploads(youtube)
            uploads.start('p1', root, {'video': root/'video.mp4', 'title': 'T', 'description': 'D', 'tags': [], 'privacy': 'private',
                                       'captions': root/'captions.srt', 'shorts': [{'file': root/'short-1.mp4', 'hook': 'H', 'title': 'H #Shorts'}]})
            uploads.thread.join(10)
            self.assertEqual(uploads.state['status'], 'complete', uploads.state)
            record = yt.uploaded(root)
            self.assertEqual(record['shorts'], [], 'full-video upload must not include selected Shorts')
            self.assertTrue(any('Subtitles not added' in note for note in record['notes']))
            shorts = yt.Uploads(youtube)
            shorts.start('p1', root, {'upload_type': 'shorts', 'full_video_url': record['url'], 'tags': [], 'privacy': 'private',
                                      'shorts': [{'file': root/'short-1.mp4', 'hook': 'H', 'title': 'H #Shorts'}]})
            shorts.thread.join(10)
            self.assertEqual(shorts.state['status'], 'complete', shorts.state)
            record = yt.uploaded(root)
            self.assertEqual(len(record['shorts']), 1)
