import unittest

from backend.services import quiz
from backend.services.pacing import kinds


def document(*narrations, topic='Logistic Regression'):
    return {'topic': topic, 'title': topic, 'scenes': [{'uid': f'u{n}', 'narration': text} for n, text in enumerate(narrations, 1)]}


class QuizTests(unittest.TestCase):
    def test_the_question_comes_from_the_episode_definitions(self):
        doc = document('Logistic regression sorts things into yes or no.', 'Loss is a penalty score for mistakes. Big mistakes cost more.',
                       'Regression predicts a number, like a price.')
        check = quiz.build(doc)
        self.assertEqual(check['question'], 'Which one means a penalty score for mistakes?')
        self.assertEqual(sorted(check['options']), ['Loss', 'Regression'])
        self.assertEqual(check['options'][check['answer']], 'Loss')
        self.assertTrue(check['text'].startswith('Quick check before you go. Which one means a penalty score for mistakes: '))
        self.assertTrue(check['text'].endswith("It's loss."))
        from backend.services.director import sentences
        self.assertEqual(kinds(sentences(check['text'])), [None, 'think', None], 'the narration pauses after the question')

    def test_no_quiz_without_a_clean_definition_or_a_fair_wrong_option(self):
        self.assertIsNone(quiz.build(document('Models learn from data.', 'They get better with practice.')))
        self.assertIsNone(quiz.build(document('A vector database is a store for embeddings.', 'Each vector database scales.')),
                          'the only other term is inside the answer')

    def test_the_quiz_is_timed_from_the_spoken_outro(self):
        beats = [{'text': 'Quick check before you go.', 'start': 0, 'end': 1.2}, {'text': 'Which one means X: a, or b?', 'start': 1.5, 'end': 4},
                 {'text': "It's b.", 'start': 5.6, 'end': 6.2}, {'text': 'Thanks for watching!', 'start': 6.5, 'end': 7.5}]
        shown = quiz.timed({'question': 'Which one means X?', 'options': ['A', 'B'], 'answer': 1}, beats)
        self.assertEqual((shown['ask'], shown['reveal'], shown['end']), (1.5, 5.6, 7.1))

    def test_the_outro_opens_with_the_quiz_when_switched_on(self):
        from backend.services.bookends import texts
        project = {'id': 'p', 'topic': 'Logistic Regression', 'document': document(
            'Loss is a penalty score for mistakes.', 'Regression predicts a number.', 'More words here.', 'And the end.')}
        on = texts({}, project, 'Logistic Regression', {'showOutro': True, 'quiz': True})['outro']
        off = texts({}, project, 'Logistic Regression', {'showOutro': True})['outro']
        self.assertTrue(on.startswith('Quick check before you go.') and on.endswith(off))


if __name__ == '__main__':
    unittest.main()
