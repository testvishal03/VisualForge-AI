import unittest

from backend.services import sections


def scene(headline, narration):
    return {'headline': headline, 'narration': narration}


FILLER = 'This part keeps going with more plain words so the scene has a normal length for narration here.'


class SectionTests(unittest.TestCase):
    def test_script_parts_are_validated_and_used(self):
        parts = [{'title': 'The big idea', 'from': 1}, {'title': 'Gradient descent', 'from': 3}, {'title': 'Recap', 'from': 5}]
        self.assertEqual(sections.validate(parts, 6), parts)
        for bad in ([{'title': 'One', 'from': 1}], [{'title': 'A', 'from': 2}, {'title': 'B', 'from': 3}],
                    [{'title': 'A', 'from': 1}, {'title': 'B', 'from': 1}], [{'title': 'x' * 30, 'from': 1}, {'title': 'B', 'from': 2}],
                    [{'title': 'A', 'from': 1}, {'title': 'B', 'from': 9}]):
            with self.assertRaises(ValueError):
                sections.validate(bad, 6)
        document = {'scenes': [scene(f'S{n}', FILLER) for n in range(1, 7)]}
        self.assertEqual(sections.for_document(document, {'parts': parts}),
                         [{'title': 'The big idea', 'from': 1, 'to': 2}, {'title': 'Gradient descent', 'from': 3, 'to': 4}, {'title': 'Recap', 'from': 5, 'to': 6}])

    def test_parts_are_worked_out_and_named_by_what_they_teach(self):
        scenes = [scene('Hook', 'Ever wonder how a model learns? ' + FILLER), scene('Why it matters', FILLER),
                  scene('Steps', 'Gradient descent is a way to walk downhill on the error. ' + FILLER), scene('More', FILLER), scene('More', FILLER),
                  scene('Steps', 'The learning rate is how big each step is. ' + FILLER), scene('More', FILLER), scene('More', FILLER),
                  scene('Quick recap', 'Quick recap of today. ' + FILLER), scene('Next', 'Next up is overfitting, see you there.')]
        parts = sections.plan(scenes, 'How Models Learn')
        self.assertEqual([(p['title'], p['from'], p['to']) for p in parts],
                         [('The big idea', 1, 2), ('Gradient descent', 3, 5), ('Learning rate', 6, 8), ('Recap', 9, 10)])

    def test_short_videos_get_no_bar_and_generic_names_never_repeat(self):
        self.assertEqual(sections.plan([scene('A', FILLER)] * 3), [])
        parts = sections.plan([scene(f'S{n}', FILLER) for n in range(1, 16)])
        self.assertEqual([p['title'] for p in parts], ['The big idea', 'How it works', 'Going deeper', 'Putting it together'])
        self.assertEqual((parts[0]['from'], parts[-1]['to']), (1, 15))

    def test_the_publish_block_accepts_parts(self):
        from backend.services.seo import validate
        block = validate({'titles': ['A title'], 'parts': [{'title': 'Idea', 'from': 1}, {'title': 'Recap', 'from': 4}]})
        self.assertEqual(block['parts'][1], {'title': 'Recap', 'from': 4})


if __name__ == '__main__':
    unittest.main()
