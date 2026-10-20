import tempfile
import unittest
from pathlib import Path

import numpy as np

from backend.services import sound_effects as sfx


def outro(words):
    rows, at = [], 0.0
    for word in words.split():
        rows.append({'text': word, 'start': at, 'end': at + .3})
        at += .35
    return {'text': words, 'audio': 'a', 'duration': at, 'beats': [{'text': words, 'start': 0, 'end': at, 'words': rows}]}


class SoundEffectTests(unittest.TestCase):
    data = {'title': 'T', 'style': {'showIntro': True, 'showOutro': True, 'outro': outro('Thanks for watching! Like, share, and subscribe.')},
            'scenes': [{'id': 1, 'narration': 'x', 'duration': 4.0, 'canvas': {'elements': [
                {'type': 'box', 't': 1.0}, {'type': 'arrow', 't': 1.05}, {'type': 'stamp', 't': 2.0},
                {'type': 'tree', 't': 2.5, 'trace': {'t': 3.5, 'path': [0]}}]}},
                       {'id': 2, 'narration': 'y', 'duration': 2.0}]}

    def test_events_follow_reveals_and_the_outro_words(self):
        events = sfx.events(self.data)
        self.assertEqual(events[0], (.05, 'pop'))  # the intro logo
        self.assertIn((3 + 1.0, 'pop'), events)  # box, 3 s into the video (after the silent 3 s intro)
        self.assertNotIn((3 + 1.05, 'whoosh'), events, 'effects closer than MIN_GAP merge')
        self.assertIn((3 + 2.0, 'stamp'), events)
        self.assertIn((3 + 3.5, 'ding'), events)  # the tree's trace
        self.assertEqual([s for _, s in events[-3:]], ['pop', 'pop', 'ding'])  # like, share, subscribe

    def test_track_is_quiet_deterministic_and_cached(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            first = sfx.track(self.data, root)
            self.assertRegex(first, r'^audio/sfx/[a-f0-9]+\.wav$')
            import soundfile as sf
            audio, rate = sf.read(str(root/'renderer/public'/first))
            self.assertEqual(rate, sfx.RATE)
            self.assertLess(np.abs(audio).max(), .12)
            self.assertGreater(np.abs(audio[int(4.0 * rate):int(4.1 * rate)]).max(), .01)
            self.assertEqual(sfx.track(self.data, root), first)
        self.assertIsNone(sfx.track({'title': 'T', 'style': {}, 'scenes': [{'id': 1, 'narration': 'x', 'duration': 2}]}, Path('.')))

    def test_every_sound_synthesises(self):
        for name in set(sfx.SOUND.values()):
            clip = sfx.synth(name)
            self.assertTrue(0 < len(clip) < sfx.RATE)
            self.assertLessEqual(np.abs(clip).max(), 1.0001)


if __name__ == '__main__':
    unittest.main()
