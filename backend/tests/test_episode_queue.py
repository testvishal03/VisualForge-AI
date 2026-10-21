import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from backend.services.episode_queue import EpisodeQueue

SCRIPT = 'Machine learning finds patterns in examples.\n\nA model improves as it sees more data.'


class FakeJobs:
    def __init__(self):
        self.running, self.state, self.launched = False, {}, []
        kinds = {'series': 'series', 'single': 'single'}
        self.workspaces = SimpleNamespace(get=lambda wid: {'id': wid, 'kind': kinds[wid]})

    def busy(self):
        return self.running

    def launch(self, item):
        project = f'{len(self.launched) + 1:012x}'
        self.launched.append(item.get('text') or item.get('project'))
        self.running, self.state = True, {'project': project, 'status': 'running'}
        return {'id': project}

    def finish(self, status='complete'):
        self.running, self.state['status'] = False, status


class EpisodeQueueTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.store = SimpleNamespace(directory=Path(self.folder.name))
        self.jobs = FakeJobs()
        self.queue = EpisodeQueue(self.store, self.jobs, launch=self.jobs.launch)

    def tearDown(self):
        self.folder.cleanup()

    def statuses(self):
        return [i['status'] for i in self.queue.list()]

    def test_episodes_run_one_after_another(self):
        self.queue.add('series', [{'text': SCRIPT, 'name': 'ep2.txt'}, {'text': SCRIPT + ' Two.'}])
        self.assertEqual(self.statuses(), ['running', 'waiting'])
        self.queue.tick()
        self.assertEqual(len(self.jobs.launched), 1, 'waits while the engine is busy')
        self.jobs.finish()
        self.queue.tick()
        self.assertEqual(self.statuses(), ['done', 'running'])
        self.jobs.finish('failed')
        self.jobs.state['error'] = 'Render failed'
        self.queue.tick()
        rows = self.queue.list()
        self.assertEqual([r['status'] for r in rows], ['done', 'failed'])
        self.assertEqual(rows[1]['error'], 'Render failed')
        self.assertNotIn('text', rows[0])
        self.queue.change(rows[1]['id'], 'retry')
        self.assertEqual(self.statuses(), ['done', 'running'])
        self.assertEqual(self.queue.clear_finished()[0]['status'], 'running')

    def test_queue_checks_scripts_and_workspace_when_added(self):
        with self.assertRaisesRegex(ValueError, 'playlist'):
            self.queue.add('single', [{'text': SCRIPT}])
        with self.assertRaisesRegex(ValueError, 'Script 2'):
            self.queue.add('series', [{'text': SCRIPT}, {'text': SCRIPT + '\n\n```visual\n{"elements": [{"type": "nope"}]}\n```'}])
        with self.assertRaisesRegex(ValueError, 'empty'):
            self.queue.add('series', [{'text': '  '}])
        self.assertEqual(self.queue.list(), [])

    def test_engine_busy_with_other_work_is_not_interrupted(self):
        self.jobs.running = True
        self.queue.add('series', [{'text': SCRIPT}])
        self.assertEqual(self.statuses(), ['waiting'])
        self.jobs.running = False
        self.queue.tick()
        self.assertEqual(self.statuses(), ['running'])

    def test_restart_marks_running_episode_interrupted(self):
        self.queue.add('series', [{'text': SCRIPT}])
        reopened = EpisodeQueue(self.store, FakeJobs())
        row = reopened.list()[0]
        self.assertEqual(row['status'], 'failed')
        self.assertIn('Interrupted', row['error'])

    def test_update_all_queues_only_outdated_videos(self):
        projects = {'aaaaaaaaaaa1': {'previous_export_url': '/media/x/video?previous=1', 'topic': 'Old one'},
                    'aaaaaaaaaaa2': {'video_url': '/media/y/video', 'topic': 'Current one'},
                    'aaaaaaaaaaa3': {'topic': 'Never made'}}
        self.jobs.workspaces = SimpleNamespace(get=lambda wid: {'id': wid, 'kind': 'series', 'episodes': list(projects)})
        self.jobs.present = lambda project: projects[project['id']]
        self.store.load = lambda pid: {'id': pid}
        self.jobs.running = True  # nothing starts while we look
        rows = self.queue.add_updates('series')
        self.assertEqual([(r['kind'], r['project'], r['name']) for r in rows], [('update', 'aaaaaaaaaaa1', 'Update: Old one')])
        with self.assertRaisesRegex(ValueError, 'up to date'):
            self.queue.add_updates('series')  # already queued
        self.jobs.running = False
        self.queue.tick()
        self.assertEqual(self.statuses(), ['running'])

    def test_order_and_removal(self):
        self.jobs.running = True
        rows = self.queue.add('series', [{'text': SCRIPT, 'name': 'a'}, {'text': SCRIPT, 'name': 'b'}])
        rows = self.queue.change(rows[1]['id'], 'up')
        self.assertEqual([r['name'] for r in rows], ['b', 'a'])
        self.assertEqual(len(self.queue.change(rows[0]['id'], 'remove')), 1)


if __name__ == '__main__':
    unittest.main()
