import unittest

from backend.services import color_key


def box(text, color, **extra):
    return {'type': 'box', 'x': 500, 'y': 500, 'text': text, 'color': color, **extra}


def document(*scenes, topic='Lesson'):
    return {'topic': topic, 'title': topic, 'scenes': [{'uid': f'u{n}', 'visual': {'canvas': {'elements': list(elements)}} if elements else {}}
                                                       for n, elements in enumerate(scenes, 1)]}


class ColorKeyTests(unittest.TestCase):
    def test_ideas_are_compared_by_term_or_words(self):
        self.assertEqual(color_key.concept('Training data (80%)'), 'training data')
        self.assertEqual(color_key.concept('Models'), color_key.concept('The model'))
        self.assertIsNone(color_key.concept('One very long phrase that is a sentence'))

    def test_an_idea_keeps_its_first_colour_within_an_episode(self):
        doc = document([box('Model', 'yellow'), box('Data', 'cyan')], [box('Model', 'pink'), box('Wrong', 'red')], [box('The model', 'green')])
        changes, notes = color_key.harmonize(doc)
        self.assertEqual(changes, {'u2': {0: 'yellow'}}, 'green is right/wrong, so it is left as written')
        self.assertEqual(notes[0], {'scene': 2, 'message': '"Model" is drawn yellow, as in scene 1 (was pink).'})
        self.assertEqual(color_key.apply(doc['scenes'][1]['visual']['canvas'], changes['u2'])['elements'][0]['color'], 'yellow')
        self.assertEqual(doc['scenes'][1]['visual']['canvas']['elements'][0]['color'], 'pink', 'the document is not changed')

    def test_series_palette_needs_a_repeated_majority_and_skips_each_topic(self):
        earlier = [document([box('Features', 'cyan')], [box('Features', 'cyan')], [box('Model', 'yellow')]),
                   document([box('Features', 'yellow')], [box('Model', 'yellow')]),
                   document([box('Overfitting', 'yellow')], [box('Overfitting', 'yellow')], topic='Overfitting')]
        palette = color_key.palette(color_key.counts(earlier))
        self.assertEqual(palette, {'feature': 'cyan', 'model': 'yellow'})
        changes, notes = color_key.harmonize(document([box('300 features', 'pink'), box('Overfitting', 'pink')]), palette)
        self.assertEqual(changes, {'u1': {0: 'cyan'}}, "overfitting was only ever its own episode's topic")
        changes, notes = color_key.harmonize(document([box('Features', 'pink')], [box('Features', 'yellow')], topic='Features'), palette)
        self.assertEqual(changes, {}, "an episode's own topic keeps its colour")
        changes, notes = color_key.harmonize(document([box('Features', 'pink')]), palette)
        self.assertEqual(notes[0]['message'], '"Features" is drawn cyan, as in earlier episodes of this series (was pink).')

    def test_the_key_introduces_each_meaningful_colour_once(self):
        doc = document([box('Model', 'yellow'), box('Data', 'cyan'), box('Extra', 'purple')], [], [box('Data', 'cyan'), box('Wrong', 'red')])
        firsts = color_key.first_colors(doc, {})
        self.assertEqual(firsts, {'u1': [('yellow', 0), ('cyan', 1)], 'u3': [('red', 1)]})
        timed = {'elements': [{'t': 0.5}, {'t': 2.0}]}
        self.assertEqual(color_key.key(timed, firsts['u1'], 'machine-learning'),
                         [{'color': 'yellow', 'label': 'The model', 't': 0.5, 'until': 8.0},
                          {'color': 'cyan', 'label': 'Data / features', 't': 2.0, 'until': 8.0}])

    def test_malformed_blocks_are_ignored(self):
        self.assertEqual(color_key.harmonize({'scenes': [{'uid': '1', 'visual': {'canvas': {'elements': ['x', None]}}},
                                                         {'uid': '2', 'visual': {'canvas': 'nope'}}]}), ({}, []))


if __name__ == '__main__':
    unittest.main()
