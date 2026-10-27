import unittest

from backend.services.series import CONFUSIONS, GENERAL_GUIDE, PRESETS


class SeriesPresetTests(unittest.TestCase):
    def test_every_series_has_its_own_guide_and_a_confusion_for_each_topic(self):
        for key in ('machine-learning', 'deep-learning', 'generative-ai'):
            self.assertNotEqual(PRESETS[key]['guide'], GENERAL_GUIDE, key)
        for topic in PRESETS['generative-ai']['topics']:
            self.assertIn(topic, CONFUSIONS['generative-ai'], topic)

    def test_the_generative_ai_prompt_carries_its_guide_and_confusion(self):
        from backend.services.claude_prompt import episode_prompt
        preset = PRESETS['generative-ai']
        prompt = episode_prompt('RAG', 4, 'Generative AI', preset['topics'], 'Beginners', 'generative-ai', '')
        self.assertIn('RAG is always the same left-to-right pipeline', prompt)
        self.assertIn('nothing is retrained', prompt)
        self.assertIn('```visual', prompt)
        self.assertIn('```publish', prompt)


if __name__ == '__main__':
    unittest.main()
