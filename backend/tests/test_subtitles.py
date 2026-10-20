import re
import unittest

from backend.services import subtitles


def words(text, start, step=.4):
    rows, at = [], start
    for word in text.split():
        rows.append({'text': word, 'start': round(at, 3), 'end': round(at + step - .05, 3)})
        at += step
    return rows


def beat(text, start):
    w = words(text, start)
    return {'text': text, 'start': start, 'end': w[-1]['end'], 'words': w}


class SubtitleTests(unittest.TestCase):
    def data(self):
        intro = beat('Welcome to VisualForge AI!', 0)
        outro = beat('Thanks for watching!', 0)
        scene1 = beat('Machine learning finds patterns in examples, and it improves with more data than any person could read.', 0)
        scene2 = beat('That is the whole idea.', 0)
        return {'title': 'T', 'style': {'showIntro': True, 'showOutro': True,
                                        'intro': {'text': intro['text'], 'audio': 'a', 'duration': intro['end'], 'beats': [intro]},
                                        'outro': {'text': outro['text'], 'audio': 'b', 'duration': outro['end'], 'beats': [outro]}},
                'scenes': [{'id': 1, 'narration': scene1['text'], 'duration': scene1['end'], 'beats': [scene1]},
                           {'id': 2, 'narration': scene2['text'], 'duration': scene2['end'], 'beats': [scene2]}]}

    def test_cues_follow_the_video_timeline(self):
        data = self.data()
        cues = subtitles.cues(data)
        self.assertEqual(cues[0][2], 'Welcome to VisualForge AI!')
        self.assertAlmostEqual(cues[0][0], .3)  # the intro voice starts 9 frames in
        intro_frames = 90  # 3 s minimum
        self.assertAlmostEqual(next(c for c in cues if c[2].startswith('Machine'))[0], intro_frames / 30)
        second_scene = intro_frames + -(-(data['scenes'][0]['duration'] + .5) * 30 // 1)
        self.assertAlmostEqual(next(c for c in cues if c[2].startswith('That is'))[0], second_scene / 30, places=3)
        self.assertEqual(cues[-1][2], 'Thanks for watching!')

    def test_cues_are_readable(self):
        for start, end, text in subtitles.cues(self.data()):
            lines = text.split('\n')
            self.assertLessEqual(len(lines), 2)
            self.assertTrue(all(len(line) <= subtitles.LINE for line in lines), text)
            self.assertLessEqual(end - start, subtitles.MAX_SECONDS + .01)
        starts = [c[0] for c in subtitles.cues(self.data())]
        self.assertEqual(starts, sorted(starts))

    def test_srt_format(self):
        text = subtitles.srt(self.data())
        self.assertRegex(text, r'^1\n00:00:00,300 --> 00:00:0\d,\d{3}\nWelcome to VisualForge AI!\n\n2\n')
        self.assertEqual(len(re.findall(r'-->', text)), len(subtitles.cues(self.data())))

    def test_scenes_without_word_timing_are_estimated(self):
        data = {'title': 'T', 'style': {}, 'scenes': [{'id': 1, 'narration': 'Short and simple.', 'duration': 2.0}]}
        self.assertEqual(subtitles.cues(data)[0][2], 'Short and simple.')


if __name__ == '__main__':
    unittest.main()
