import json
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path

from backend.services import bookends

ROOT = Path(__file__).resolve().parents[2]


class BookendTextTests(unittest.TestCase):
    series = {'kind': 'series', 'name': 'Machine Learning Playlist', 'episodes': ['p1', 'p2'], 'channel_name': 'VisualForge AI'}
    style = {'showIntro': True, 'showOutro': True, 'nextTopic': 'AI vs ML vs Deep Learning'}

    def test_intro_briefly_brands_the_channel_and_names_the_lesson(self):
        lines = bookends.texts(self.series, {'id': 'p2'}, 'What Is Machine Learning? Explained Visually for Beginners', self.style)
        self.assertTrue(lines['intro'].startswith('What Is Machine Learning? Welcome to VisualForge AI,'))
        self.assertIn('where we make ideas visible.', lines['intro'])
        self.assertIn("We'll answer that question", lines['intro'])
        self.assertNotIn('Subscribe', lines['intro'])
        self.assertIn('Next time, we\'ll explore AI vs ML vs Deep Learning.', lines['outro'])
        for ask in ('Quick recap:', 'Thanks for watching VisualForge AI', 'like and share', 'Subscribe'):
            self.assertIn(ask, lines['outro'])

    def test_defaults_without_series_or_next_topic(self):
        lines = bookends.texts(None, {'id': 'x'}, 'Linear Regression: A Visual Guide', {'showIntro': True, 'showOutro': True})
        self.assertEqual(lines['intro'], "How does Linear Regression work? Welcome to VisualForge AI, where we make ideas visible. Today, we'll build a clear picture of Linear Regression, step by step.")
        self.assertIn('Quick recap: We broke this idea into clear steps.', lines['outro'])
        self.assertNotIn('Next time', lines['outro'])

    def test_outro_uses_the_final_lesson_scene_as_a_concise_recap(self):
        project = {'id': 'p1', 'document': {'scenes': [
            {'headline': 'Overview', 'narration': 'First scene.'},
            {'headline': 'RAG finds the most relevant chunks', 'narration': 'Long explanation.'},
        ]}}
        lines = bookends.texts(None, project, 'RAG', {'showOutro': True})
        self.assertIn('Quick recap: RAG finds the most relevant chunks.', lines['outro'])

    def test_switched_off_or_hidden_bookends_are_silent(self):
        self.assertEqual(bookends.texts({**self.series, 'narrated_bookends': False}, {'id': 'p1'}, 'Topic', self.style), {})
        self.assertEqual(set(bookends.texts(self.series, {'id': 'p1'}, 'Topic', {'showIntro': True})), {'intro'})

    def test_custom_scripts_skip_sentences_without_values(self):
        workspace = {'outro_script': 'Bye from {channel}. Next: {next}. See you!'}
        lines = bookends.texts(workspace, {'id': 'x'}, 'Topic', {'showOutro': True})
        self.assertEqual(lines['outro'], 'Bye from VisualForge AI. See you!')
        with self.assertRaisesRegex(ValueError, 'placeholder'):
            bookends.validate_template('Hello {name}', 'intro')

    def test_topic_prefers_seo_title_then_playlist_topic(self):
        seo = {'id': 'p1', 'source': {'seo': {'titles': ['What Is Machine Learning? Explained Visually']}}}
        self.assertEqual(bookends.display_title(self.series, seo, 'This playlist teaches ML'), 'What Is Machine Learning? Explained Visually')
        listed = {**self.series, 'topics': ['What is Machine Learning?', 'AI vs ML']}
        self.assertEqual(bookends.display_title(listed, {'id': 'p2'}, 'First sentence'), 'AI vs ML')
        self.assertEqual(bookends.display_title(None, {'id': 'x'}, 'Plain title'), 'Plain title')
        self.assertIn("What Is Machine Learning? Welcome to VisualForge AI, where we make ideas visible.",
                      bookends.texts(self.series, seo, 'This playlist teaches ML', self.style)['intro'])

    def test_hook_is_spoken_before_a_branded_welcome(self):
        project = {'id': 'p1', 'source': {'seo': {'titles': ['Linear Regression'], 'hook': {'line': 'Can a line predict prices?', 'scene': 2}}}}
        intro = bookends.texts(None, project, 'x', {'showIntro': True})['intro']
        self.assertTrue(intro.startswith('Can a line predict prices? Welcome to VisualForge AI,'))
        self.assertLess(intro.index('Welcome'), intro.index('Today'))
        words = [{'text': w, 'start': i * .4, 'end': i * .4 + .3} for i, w in enumerate(intro.split())]
        style = {'intro': {'hook': {'line': 'x', 'scene': 2}, 'beats': [{'text': intro, 'start': 0, 'end': 15, 'words': words}]}}
        welcome_at = intro.split().index('Welcome') * .4
        self.assertAlmostEqual(bookends.hook_end(style), .3 + welcome_at)
        self.assertEqual(bookends.hook_end({'intro': {'beats': []}}), 0)

    def test_spoken_topic(self):
        self.assertEqual(bookends.spoken_topic('Decision Trees (Visual Guide) - Part 1'), 'Decision Trees')
        self.assertEqual(bookends.spoken_topic('K-Means Clustering Explained in 5 Minutes'), 'K-Means Clustering')

    def test_topic_specific_learning_promise_follows_channel_without_early_cta(self):
        from backend.services.seo import validate
        seo = validate({'titles': ['Tokens and Context Windows'], 'learning': [
            'how text becomes tokens', 'what fits inside a context window', 'why earlier details can be left out']})
        project = {'source': {'seo': seo}, 'document': {'scenes': [
            {'narration': 'Why does AI miss an earlier message? Tokens represent pieces of text.', 'headline': 'Tokens'}]}}
        intro = bookends.texts(None, project, 'Tokens and Context Windows', {'showIntro': True})['intro']
        self.assertTrue(intro.startswith('Why does AI miss an earlier message? Welcome'))
        self.assertIn("You'll see how text becomes tokens", intro)
        self.assertLess(intro.index('Welcome'), intro.index("You'll see"))
        self.assertNotIn('subscribe', intro.lower())
        self.assertLess(len(intro.split()), 70)
        for bad in ('a string', [], ['word ' * 11], ['line\nbreak'], [None]):
            with self.assertRaises(ValueError):
                validate({'titles': ['Topic'], 'learning': bad})

    def test_custom_intro_retains_author_text_and_does_not_get_a_fallback_hook(self):
        intro = bookends.texts({'intro_script': 'Hello from {channel}. Today: {topic}.'},
                               {'id': 'p1'}, 'Tokens', {'showIntro': True})['intro']
        self.assertEqual(intro, 'Hello from VisualForge AI. Today: Tokens.')


class BookendTimingTests(unittest.TestCase):
    def test_lengths_match_the_renderer_timeline(self):
        scene = {'id': 1, 'headline': 'A', 'body': 'B', 'narration': 'Hello there.', 'audio': 'audio/ab/scene-1.wav', 'duration': 2}
        beat = [{'text': 'Hello.', 'start': 0, 'end': 1}]
        for intro, outro in ((1.2, 2.5), (6.713, 11.0427), (7.05, 9.9667)):
            style = {'theme': 'ocean', 'brand': 'B', 'showIntro': True, 'showOutro': True,
                     'intro': {'text': 'Hello.', 'audio': 'audio/ab/scene-1.wav', 'duration': intro, 'beats': beat},
                     'outro': {'text': 'Hello.', 'audio': 'audio/cd/scene-1.wav', 'duration': outro, 'beats': beat}}
            with tempfile.TemporaryDirectory() as folder:
                props = Path(folder)/'props.json'
                props.write_text(json.dumps({'videoData': {'title': 'T', 'style': style, 'scenes': [scene]}}), encoding='utf-8')
                timeline = json.loads(subprocess.check_output(['node', '--experimental-strip-types', 'scripts/timeline.ts', str(props)],
                                                              cwd=ROOT/'renderer', stderr=subprocess.DEVNULL))
            self.assertEqual(timeline['introFrames'], bookends.frames(style, 'intro'))
            self.assertEqual(timeline['outroFrames'], bookends.frames(style, 'outro'))
            self.assertEqual([v['at'] for v in timeline['voices']], [at for at, _ in bookends.voices(style, timeline)])
        self.assertEqual(bookends.frames({'showIntro': True}, 'intro'), 90)
        self.assertEqual(bookends.frames({'showOutro': False}, 'outro'), 0)

    def test_pcm_track_has_exact_length_with_voice_after_lead(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            wav = root/'renderer/public/audio/ab/scene-1.wav'
            wav.parent.mkdir(parents=True)
            with wave.open(str(wav), 'wb') as writer:
                writer.setparams((1, 2, 24000, 0, 'NONE', 'not compressed'))
                writer.writeframes(b'\x01\x00' * 24000)
            style = {'showIntro': True, 'intro': {'audio': 'audio/ab/scene-1.wav', 'duration': 1.0}}
            data = bookends.pcm(root, style, 'intro')
        self.assertEqual(len(data) // 2, bookends.frames(style, 'intro') * 800)
        self.assertEqual(data[:7200 * 2], b'\0\0' * 7200)
        self.assertEqual(data[7200 * 2:7202 * 2], b'\x01\x00' * 2)


if __name__ == '__main__':
    unittest.main()
