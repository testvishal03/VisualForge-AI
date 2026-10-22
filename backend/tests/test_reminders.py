import unittest

from backend.services import reminders


class Store:
    """Just enough of EditorStore: projects by id."""
    def __init__(self):
        self.projects = {}

    def create(self, topic, document):
        project = {'id': f'p{len(self.projects) + 1}', 'topic': topic, 'revision': 1, 'document': document}
        self.projects[project['id']] = project
        return project

    def load(self, project_id):
        return self.projects[project_id]


def doc(topic, *narrations):
    return {'title': topic, 'topic': topic, 'scenes': [{'uid': f'{topic[:3].lower()}{n}', 'narration': text} for n, text in enumerate(narrations, 1)]}


class MeaningTests(unittest.TestCase):
    def test_a_definition_sentence_becomes_a_card(self):
        self.assertEqual(reminders.meaning('label', 'A label is the right answer for one example.'), 'the right answer for one example')
        self.assertEqual(reminders.meaning('feature', 'Features are the clues going in, and the label is the answer coming out.'), 'the clues going in')
        self.assertEqual(reminders.meaning('embedding', 'An embedding is a list of numbers that represents meaning.'), 'a list of numbers that represents meaning')
        long = reminders.meaning('weight', 'A weight is a number that decides how strongly one single input pushes the final answer up or down in the network.')
        self.assertTrue(long.endswith('…') and len(long) <= 71, long)

    def test_sentences_that_do_not_define_give_no_card(self):
        for term, sentence in (('loss', 'After training, the loss is high.'),                     # not about the term
                               ('supervised learning', 'Supervised learning is the most common way machines learn.'),
                               ('unsupervised learning', 'Unsupervised learning is how a model makes sense of that chaos anyway.'),
                               ('machine learning', 'Machine learning is this circle inside AI.'),
                               ('weight', 'The weight is big.')):
            self.assertIsNone(reminders.meaning(term, sentence), sentence)


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        first = self.store.create('Features and Labels', doc('Features and Labels', 'A label is the right answer for one example. Spam or not spam is a label.',
                                                             'Features are the clues going in. A weight is big.'))
        second = self.store.create('Overfitting', doc('Overfitting', 'Labels can be wrong too. The label is a guess.'))
        self.new = self.store.create('Training Data', doc('Training Data', 'Every example needs a label before training.',
                                                         'Each feature is one column. Features matter.', 'More labels and features help.'))
        self.space = {'kind': 'series', 'episodes': [first['id'], second['id'], self.new['id']]}

    def test_terms_from_earlier_episodes_get_one_card_where_first_used(self):
        taught = reminders.glossary(self.store, self.space, self.new['id'])
        self.assertEqual(taught['label'], {'meaning': 'the right answer for one example', 'episode': 1, 'title': 'Features and Labels'})
        cards = reminders.plan(self.store.load(self.new['id'])['document'], taught)
        self.assertEqual(list(cards), ['tra1'], 'scene 2 explains "feature" itself, and scene 3 repeats known terms')
        self.assertEqual((cards['tra1']['term'], cards['tra1']['sentence']), ('label', 0))
        self.assertEqual(reminders.glossary(self.store, {'kind': 'single', 'episodes': self.space['episodes']}, self.new['id']), {})

    def test_the_card_lands_on_the_spoken_term(self):
        beats = [{'text': 'Every example needs a label before training.', 'start': 0.0, 'end': 3.0,
                  'words': [{'text': w, 'start': i * .4, 'end': i * .4 + .3} for i, w in enumerate('Every example needs a label before training.'.split())]}]
        card = reminders.card({'term': 'label', 'sentence': 0, 'meaning': 'the right answer', 'episode': 1, 'title': 'Features and Labels'}, beats)
        self.assertEqual(card, {'term': 'Label', 'meaning': 'the right answer', 'source': 'Ep 1: Features and Labels', 't': 1.45, 'until': 5.95})


if __name__ == '__main__':
    unittest.main()
