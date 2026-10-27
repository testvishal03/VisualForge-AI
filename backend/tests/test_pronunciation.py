import tempfile
import unittest
from pathlib import Path

from backend.services.incremental_audio import speech_key
from backend.services.pronunciation import DEFAULTS, effective, parse, respell, used, validate

MODELS = Path(__file__).resolve().parents[1]/'models'


class PronunciationTests(unittest.TestCase):
    def test_respelling_keeps_punctuation_and_ignores_case(self):
        lexicon = effective({'k-NN': 'K N N'})
        self.assertEqual(respell('We use ReLU, then (k-NN).', lexicon), 'We use rayloo, then (K N N).')
        self.assertEqual(respell('relu\'s output and "Keras"!', lexicon), 'rayloo\'s output and "kerras"!')
        self.assertEqual(respell('Plain words stay.', lexicon), 'Plain words stay.')
        self.assertEqual(respell('ReLU', None), 'ReLU')

    def test_generative_ai_terms(self):
        self.assertEqual(respell('We fine-tune with LoRA, then store RAG chunks in FAISS.', effective()),
                         'We fine-tune with lora, then store rag chunks in face.')

    def test_workspace_entries_override_built_ins(self):
        self.assertEqual(effective({'relu': 'rel-you'})['relu'], 'rel-you')
        self.assertEqual(effective()['onnx'], DEFAULTS['ONNX'])

    def test_used_reports_entries_in_text(self):
        self.assertEqual(used('Try ReLU and XGBoost.', effective({'XGBoost': 'X G boost'})), {'ReLU': 'rayloo', 'XGBoost': 'X G boost'})

    def test_validation(self):
        self.assertEqual(parse('ReLU = ray loo\n# note\n\nXGBoost=X  G boost'), {'ReLU': 'ray loo', 'XGBoost': 'X G boost'})
        for bad in ({'two words': 'x'}, {'ok': '<b>'}, {'ok': ''}, ['ReLU']):
            with self.assertRaises(ValueError):
                validate(bad)
        with self.assertRaises(ValueError):
            parse('ReLU ray loo')

    def test_speech_key_changes_only_for_narration_using_the_dictionary(self):
        lexicon = effective()
        self.assertEqual(speech_key('A plain sentence.', lexicon=lexicon), speech_key('A plain sentence.'))
        self.assertNotEqual(speech_key('ReLU is simple.', lexicon=lexicon), speech_key('ReLU is simple.'))

    @unittest.skipUnless((MODELS/'kokoro-v1.0.onnx').is_file(), 'Kokoro model not downloaded')
    def test_captions_keep_written_words_with_measured_timing(self):
        from backend.tts.kokoro_tts import generate_timed_speech
        text = 'We train it with sklearn and ReLU layers.'
        with tempfile.TemporaryDirectory() as folder:
            timed = generate_timed_speech(text, Path(folder)/'s.wav', lexicon=effective())
        self.assertEqual([w['text'] for w in timed['words']], text.split())
        self.assertTrue(timed['measured'])


if __name__ == '__main__':
    unittest.main()
