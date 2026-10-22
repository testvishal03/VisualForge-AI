import tempfile
import unittest
import wave
from pathlib import Path

from backend.services import pacing
from backend.services.incremental_audio import gaps, pause_after, sentence_speech, speech_key


class PacingTests(unittest.TestCase):
    def test_definitions_and_answered_questions_get_longer_pauses(self):
        parts = ['So how does the model find the best line?', 'It takes small steps downhill.',
                 'That step size is called the learning rate.', 'A big step overshoots.', 'Why?', 'It jumps past.']
        self.assertEqual(pacing.kinds(parts), ['think', None, 'define', None, None, None])
        self.assertEqual(gaps(parts), [pacing.THINK_PAUSE, pause_after(parts[1]), pacing.DEFINITION_PAUSE, pause_after(parts[3]), pause_after('Why?')])

    def test_only_real_answered_questions_make_viewers_think(self):
        self.assertFalse(pacing.thinks('Pretty cool, right?', 'Yes.'), 'a rhetorical tag')
        self.assertFalse(pacing.thinks('What makes a good prompt?', None), 'nothing answers it in this scene')
        self.assertFalse(pacing.thinks('What makes a good prompt?', 'Is it length?'), 'a run of questions')
        self.assertEqual(pacing.kinds(['Why does a model fail on new data?', 'It memorised.', 'How do we fix it?', 'More data.']),
                         ['think', None, None, None], 'one think pause per scene')

    def test_the_think_moment_is_the_silence_after_the_question(self):
        beats = [{'text': 'Which line fits best?', 'start': 0, 'end': 1.5}, {'text': 'The one with the smallest error.', 'start': 3.1, 'end': 5}]
        self.assertEqual(pacing.think_moment(beats), {'t': 1.5, 'until': 3.1})
        self.assertIsNone(pacing.think_moment([{'text': 'Lines fit points.', 'start': 0, 'end': 1}]))

    def test_only_paced_scenes_get_a_new_narration_key(self):
        plain = 'Models learn from examples. Then they predict.'
        self.assertEqual(speech_key(plain, directed=True), speech_key(plain, directed=True))
        from backend.services.run_state import fingerprint
        from backend.services.incremental_audio import TIMING
        from backend.tts.kokoro_tts import DEFAULT_VOICE, SEED
        unchanged = fingerprint({'narration': plain, 'voice': DEFAULT_VOICE, 'engine': 'kokoro-onnx-0.6.1-v1.0', 'speed': 1, 'seed': SEED, 'timing': TIMING})
        self.assertEqual(speech_key(plain, directed=True), unchanged, 'existing audio stays cached')
        paced = 'A label is the right answer for one example. Then the model predicts.'
        self.assertNotEqual(speech_key(paced, directed=True), fingerprint({'narration': paced, 'voice': DEFAULT_VOICE, 'engine': 'kokoro-onnx-0.6.1-v1.0',
                                                                          'speed': 1, 'seed': SEED, 'timing': TIMING}))

    def test_the_silence_is_written_into_the_narration(self):
        def synthesizer(text, path, voice):
            with wave.open(str(path), 'wb') as writer:
                writer.setparams((1, 2, 24000, 0, 'NONE', 'not compressed'))
                writer.writeframes(b'\1\0' * 24000)
        with tempfile.TemporaryDirectory() as folder:
            beats = sentence_speech('Which line fits best? The one with the smallest error.', Path(folder)/'speech.wav', 'voice', synthesizer)
        self.assertAlmostEqual(beats[1]['start'] - beats[0]['end'], pacing.THINK_PAUSE, places=3)


if __name__ == '__main__':
    unittest.main()
