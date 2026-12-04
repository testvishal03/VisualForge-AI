import copy
import json
from pathlib import Path
from unittest.mock import patch
import unittest

from backend.services import opening_review as opening
from backend.services.incremental_audio import generate_incremental
from backend.services.run_state import file_hash
from backend.services.script_generator import write_json_atomic
from backend.tests.test_pipeline import fake_speech
from backend.tests import test_storyboard, test_editor, test_long_video
from backend.tests.render_stubs import cached, stub_output


class OpeningTests(unittest.TestCase):
    setUp = test_storyboard.StoryboardTests.setUp

    def seed(self):
        self.p['source']['opening_review_required'] = True
        write_json_atomic(self.store.folder(self.p['id'])/'project.json', self.p)
        path = self.store.folder(self.p['id'])/'opening.mp4'
        path.write_bytes(b'preview fixture')
        record = {'key': opening.key(self.jobs, self.p), 'file': path.name,
                  'sha256': file_hash(path), 'seconds': 64, 'notes': []}
        self.store.update_artifact(self.p['id'], 'opening_render', record)
        self.p = self.store.load(self.p['id'])
        return record

    def test_render_gate_requires_current_preview_and_explicit_approval(self):
        record = self.seed()
        with self.assertRaisesRegex(ValueError, 'approve the current opening'):
            self.jobs.start(self.p['id'], 'render_draft')
        with patch('backend.services.editor_jobs.python_stage') as speech:
            with self.assertRaisesRegex(ValueError, 'approve the current opening'):
                self.jobs._perform(self.p, 'render', None, '', self.store.folder(self.p['id']))
            speech.assert_not_called()
        approved = opening.approve(self.jobs, self.p, record['key'])
        opening.require(self.jobs, approved)
        self.assertTrue(self.jobs.present(approved)['opening_review']['approved'])
        self.assertIsNone(approved['render'])
        self.assertIsNone(approved.get('accepted_export'))

    def test_edit_voice_theme_dictionary_renderer_and_corruption_invalidate_approval(self):
        record = self.seed()
        approved = opening.approve(self.jobs, self.p, record['key'])
        for field in ('narration', 'visual'):
            changed = copy.deepcopy(approved)
            if field == 'narration':
                changed['document']['scenes'][0]['narration'] += ' Consider this example.'
            else:
                changed['document']['scenes'][0]['visual']['motion'] = 'focus'
            self.assertFalse(opening.approved(self.jobs, changed))
        original = self.jobs.workspaces.style(self.p['id'])
        for change in ({'voice': 'another_voice'}, {'theme': 'another_theme'}):
            with patch.object(self.jobs.workspaces, 'style', return_value={**original, **change}):
                self.assertFalse(opening.approved(self.jobs, approved))
        with patch.object(self.jobs, 'lexicon', return_value={'RAG': 'rag'}):
            self.assertFalse(opening.approved(self.jobs, approved))
        self.jobs.version += '-changed'
        self.assertFalse(opening.approved(self.jobs, approved))
        self.jobs.version = self.jobs.version.removesuffix('-changed')
        (self.store.folder(self.p['id'])/'opening.mp4').write_bytes(b'broken')
        self.assertFalse(opening.ready(self.jobs, approved))
        with self.assertRaisesRegex(ValueError, 'missing'):
            opening.approve(self.jobs, approved, record['key'])

    def test_measured_prefix_keeps_complete_scenes_and_accounts_for_intro(self):
        data = {'style': {'showIntro': True, 'intro': {'duration': 8}},
                'scenes': [{'id': i, 'duration': 20} for i in range(1, 9)]}
        total = opening.trim(data)
        self.assertEqual([s['id'] for s in data['scenes']], [1, 2, 3])
        self.assertGreaterEqual(total, 60)
        self.assertLess(total, 81)
        short = {'style': {}, 'scenes': [{'id': 1, 'duration': 12}]}
        self.assertEqual(opening.trim(short), 12.5)

    def test_narrated_preview_preserves_source_and_can_be_reused(self):
        style = patch.object(self.jobs.workspaces, 'style', return_value={
            'theme': 'ocean', 'showIntro': True, 'showOutro': True, 'endScreen': True,
            'spokenBookends': {'channel': 'Test channel', 'intro': '', 'outro': ''}})
        style.start(); self.addCleanup(style.stop)
        original = copy.deepcopy(self.p)
        folder = self.store.folder(self.p['id'])
        def stage(script, args, **kwargs):
            if script.name == 'generate_audio.py':
                generate_incremental(Path(args[1]), Path(args[3]), self.root/'renderer/public',
                                     synthesizer=fake_speech, directed=True)
        def render(command, **kwargs):
            stub_output(command).write_bytes(b'preview render fixture')
        with patch('backend.services.editor_jobs.python_stage', side_effect=stage), \
             patch('backend.services.editor_jobs.execute', side_effect=render), \
             patch('backend.services.editor_jobs.node_executable', return_value='node'), \
             patch('backend.services.scene_cache.render_cached', side_effect=cached), \
             patch('backend.services.scene_cache.thumbnails'):
            self.jobs.start(self.p['id'], 'opening_preview')
            self.jobs.thread.join(10)
        self.assertEqual(self.jobs.status()['status'], 'complete', self.jobs.status())
        saved = self.store.load(self.p['id'])
        self.assertEqual(saved['document'], original['document'])
        self.assertEqual(saved['revision'], original['revision'])
        self.assertEqual(saved.get('storyboard_approved'), original.get('storyboard_approved'))
        self.assertIsNone(saved['render'])
        self.assertIsNone(saved.get('draft_render'))
        result = self.jobs.present(saved)['opening_review']
        self.assertTrue(result['url'])
        self.assertFalse(result['approved'])
        props = json.loads((folder/'opening-props.json').read_text())['videoData']
        self.assertFalse(props['style']['showOutro'])
        self.assertFalse(props['style']['endScreen'])
        self.assertTrue(props['style']['showIntro'])
        self.assertTrue(props['style']['intro']['audio'])
        intro = props['style']['intro']
        self.assertGreater(intro['opening']['welcomeAt'], 0)
        self.assertGreater(intro['opening']['promiseAt'], intro['opening']['welcomeAt'])
        self.assertLessEqual(intro['opening']['promiseAt'], intro['duration']+.3)
        self.assertTrue(all(s.get('audio') and s.get('beats') for s in props['scenes']))
        self.assertEqual([s['narration'] for s in props['scenes']],
                         [s['narration'] for s in saved['document']['scenes'][:len(props['scenes'])]])
        with patch.object(self.jobs, '_perform') as renderer:
            opening.preview(self.jobs, saved, folder)
            renderer.assert_not_called()

    def test_legacy_projects_keep_their_workflow(self):
        opening.require(self.jobs, self.p)
        self.assertFalse(opening.present(self.jobs, self.p)['required'])

    def test_automatic_resume_previews_instead_of_starting_full_render(self):
        from backend.services.automatic_video import perform
        self.p['source'].update(automatic=True, approval_required=True, opening_review_required=True,
                                mode='script', minutes=2, profile='draft')
        write_json_atomic(self.store.folder(self.p['id'])/'project.json', self.p)
        p = self.store.approve_storyboard(self.p['id'], self.p['revision'])
        with patch('backend.services.opening_review.preview') as preview, patch.object(self.jobs, '_perform') as render:
            perform(self.jobs, p, self.store.folder(p['id']))
        preview.assert_called_once()
        render.assert_not_called()


class OpeningChapterTests(unittest.TestCase):
    setUp = test_long_video.LongVideoTests.setUp
    populate = test_long_video.LongVideoTests.populate
    persist = test_long_video.LongVideoTests.persist

    def test_prefix_crosses_chapters_and_editing_any_chapter_invalidates_it(self):
        from backend.services.editor_jobs import EditorJobs
        from backend.services.long_video import perform
        self.populate()
        self.p['source']['opening_review_required'] = True
        self.persist()
        jobs = EditorJobs(Path(__file__).resolve().parents[2], self.store)
        expected = []
        for c in self.p['long_video']['chapters']:
            child = self.children.load(c['id'])
            doc = copy.deepcopy(child['document']); doc['scenes'] = doc['scenes'][:1]
            self.children.save(child['id'], child['revision'], doc)
            expected += doc['scenes']
        doc = opening.document(jobs, self.p)
        self.assertGreater(len(doc['scenes']), 1)
        self.assertEqual(doc['scenes'], expected[:len(doc['scenes'])])
        with self.assertRaisesRegex(ValueError, 'approve the current opening'):
            perform(jobs, self.p, 'long_render', None)
        before = opening.key(jobs, self.p)
        last = self.children.load(self.p['long_video']['chapters'][-1]['id'])
        doc = copy.deepcopy(last['document']); doc['scenes'][0]['narration'] += ' Watch the changing example.'
        self.children.save(last['id'], last['revision'], doc)
        self.assertNotEqual(before, opening.key(jobs, self.p))


class OpeningHTTPTests(unittest.TestCase):
    setUp = test_editor.EditorHTTPTests.setUp
    tearDown = test_editor.EditorHTTPTests.tearDown
    request = test_editor.EditorHTTPTests.request

    def test_new_reviewed_inputs_enable_opening_gate_and_stale_approval_fails(self):
        from backend.tests.test_director import SCRIPT
        for mode, text in [('prompt', 'Explain the water cycle'), ('script', SCRIPT)]:
            with patch.object(self.server.editor_jobs, 'start'):
                code, p = self.request('/api/projects', {'mode': mode, 'text': text, 'automatic': True,
                                                       'approval_required': True, 'profile': 'draft'})
            self.assertEqual(code, 201, p)
            self.assertTrue(p['source']['opening_review_required'])
            code, response = self.request(f"/api/projects/{p['id']}/approve-opening",
                                          {'revision': p['revision'], 'preview_key': 'stale'})
            self.assertEqual(code, 400, response)
            code, _ = self.request(f"/api/projects/{p['id']}/approve-opening",
                                   {'revision': p['revision']-1, 'preview_key': 'stale'})
            self.assertEqual(code, 409)
