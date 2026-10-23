import unittest

from backend.services import clarity


def scenes(*paragraphs):
    from backend.services.director import sentences
    return [sentences(p) for p in paragraphs]


def messages(issues):
    return [i['message'] for i in issues]


class ClarityTests(unittest.TestCase):
    def test_term_used_long_before_it_is_explained(self):
        issues, summary = clarity.review(scenes(
            'Models learn by adjusting their weights a little at a time.',
            'Training repeats this many times on a laptop.',
            'A weight is a number that says how much one input matters.'))
        self.assertTrue(any('"weight" is used here but explained only in scene 3' in m for m in messages(issues)))
        self.assertEqual(issues[0]['scene'], 1)
        self.assertEqual(summary['unexplained'], ['weight'])

    def test_definitions_are_recognised(self):
        for sentence in ('A weight is a number that says how much an input matters.',
                         'That number is called a weight.',
                         'Each input gets a weight, a number that scales it.',
                         'Each input gets a weight (a number that scales it).',
                         'Weights play the role of volume knobs.',
                         'Classification predicts a category, like spam or not spam.'):
            term = 'classification' if 'Classification' in sentence else 'weight'
            self.assertTrue(clarity._defines(term, sentence), sentence)
        self.assertFalse(clarity._defines('weight', 'Then we update every weight again.'))

    def test_reveal_then_explain_in_the_next_scene_is_fine(self):
        issues, summary = clarity.review(scenes('The answer is embeddings.', 'An embedding is a list of numbers for a meaning.'))
        self.assertEqual(issues, [])
        self.assertEqual((summary['terms'], summary['explained']), (1, 1))

    def test_acronyms_must_be_spelled_out_once(self):
        issues, _ = clarity.review(scenes('Chatbots run on an LLM trained on the internet.'))
        self.assertIn('LLM is never spelled out', messages(issues)[0])
        issues, summary = clarity.review(scenes('Chatbots run on a large language model, or LLM.', 'Every LLM predicts the next word.'))
        self.assertEqual(issues, [])
        self.assertEqual(summary['unexplained'], [])
        self.assertEqual(clarity.review(scenes('Ask the AI to explain it like you are ten.'))[1]['terms'], 0, 'AI needs no spelling out')

    def test_too_many_new_terms_in_one_scene(self):
        issues, _ = clarity.review(scenes('Gradient descent uses the gradient of the loss function and a learning rate.'))
        self.assertTrue(any('4 new terms in one scene' in m for m in messages(issues)), messages(issues))

    def test_series_knowledge_callbacks_and_teasers_are_not_flagged(self):
        issues, _ = clarity.review(scenes('Last episode, supervised learning used labels.', 'Today the data has no answers.',
                                          'Next up is reinforcement learning, with rewards.'), known={'feature'})
        self.assertEqual(issues, [])
        issues, _ = clarity.review(scenes('Each feature is one column.'), known={'feature'})
        self.assertEqual(issues, [])
        self.assertEqual(clarity.terms_in(['Weights and a bias feed a ReLU.', 'Next up is backpropagation.']), {'weight', 'bias', 'relu'})

    def test_topic_is_introduced_by_the_first_scene(self):
        issues, _ = clarity.review(scenes('Linear regression fits a straight line through points like house prices.'), 'Linear Regression')
        self.assertEqual(issues, [])

    def test_quoted_examples_are_not_vocabulary(self):
        self.assertEqual(clarity.mentions('A chunk might carry "HR policy PDF" as its source.'), [])

    def test_listening_problems(self):
        issues, _ = clarity.review(scenes('Robots learn mazes by trying moves.', 'It works by trying every single path again and again until one of them finally reaches the exit, which can take a very long time for the really big mazes.'))
        found = messages(issues)
        self.assertTrue(any('Starts with "It"' in m for m in found), found)
        self.assertTrue(any('-word sentence: hard to follow by ear' in m for m in found), found)
        self.assertTrue(all(m.startswith('Clarity: ') for m in found))

    def test_scenes_without_examples(self):
        text = ('Backpropagation sends the error backwards through the network so that every connection can be adjusted. '
                'The regularization step then keeps the whole network from relying on any single path or shortcut too much during training overall.')
        issues, _ = clarity.review(scenes('Networks learn in small steps.', text, 'That is the whole recap.'))
        self.assertTrue(any('New ideas with no example' in m for m in messages(issues)), messages(issues))

    def test_terms_taught_with_a_visual_should_be_on_screen(self):
        spec = {'elements': [{'type': 'box', 'text': 'Step size', 'x': 1, 'y': 1}, {'type': 'table', 'rows': [['Epoch', 'Loss']]}]}
        self.assertEqual(clarity.canvas_text(spec), 'Step size · Epoch · Loss')
        issues, _ = clarity.review(scenes('The learning rate is how big each step is, like a footstep.'), shown=[clarity.canvas_text(spec)])
        self.assertIn('"learning rate" is introduced here, but nothing on screen is labelled with it', messages(issues)[0])
        issues, _ = clarity.review(scenes('An epoch is one pass over all the data.'), shown=[clarity.canvas_text(spec)])
        self.assertEqual(issues, [])
        self.assertEqual(clarity.review(scenes('The learning rate is how big each step is.'), shown=[None])[0], [], 'no hand-designed visual')

    def test_spoken_numbers_should_be_on_screen(self):
        self.assertEqual(clarity.unshown_numbers(['It misses by 75, 25 and 80 thousand.'], 'Errors · 75 · 80K'), [25])
        self.assertEqual(clarity.unshown_numbers(['A 70 percent chance of rain, in 2026, with 2 umbrellas.'], 'Rain: 0.7'), [],
                         '70 percent matches 0.7; years and small counts are not checked')
        spec = {'elements': [{'type': 'counter', 'value': 42}, {'type': 'plot', 'xRange': [0, 10], 'yRange': [0, 100]}]}
        self.assertEqual(clarity.unshown_numbers(['The answer is 42, between 0 and 100.'], clarity.canvas_text(spec)), [])
        issues, _ = clarity.review(scenes('The model guesses 300 thousand for every house.'), shown=['Flat guess'])
        self.assertIn('Spoken but not shown: 300', messages(issues)[0])
        issues, _ = clarity.review(scenes('Chatbots run on a large language model, or LLM.'), shown=['LLM'])
        self.assertEqual(issues, [], 'an acronym on screen counts as shown')

    def test_script_check_reports_clarity(self):
        from backend.services.script_check import check
        text = ('Models learn by adjusting weights during training on many examples. They start out making poor guesses. '
                'Each round of training makes the guesses a little better than before.\n\n'
                'Training repeats this process many times over a big dataset of photos. Every photo is seen again and again. '
                'After enough rounds, the guesses become reliable on new photos too.\n\n'
                'Here is a quick picture of a cat and a dog to help. A cat photo should get a high cat score. '
                'A dog photo should get a low cat score instead.\n\n'
                'A weight is a number that says how much one input matters to the answer. Big weights matter a lot. '
                'Small weights barely change the answer at all.')
        report = check(text)
        self.assertEqual(report['scenes'], 4)
        self.assertEqual(report['clarity']['terms'], 1)
        self.assertTrue(any(i['message'].startswith('Clarity: "weight" is used here') for i in report['issues']))
        report = check(text, known={'weight'})
        self.assertEqual(report['clarity']['terms'], 0)


if __name__ == '__main__':
    unittest.main()
