import unittest
from pathlib import Path

from backend.services.canvas import CanvasError, extract, timed, validate

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = '''Guardrails keep AI safe. They sit around the model.

```visual
{"elements": [
 {"id": "model", "type": "box", "x": 960, "y": 400, "text": "AI MODEL", "color": "yellow", "at": 0},
 {"id": "risk", "type": "box", "x": 500, "y": 700, "text": "Made-up facts", "color": "red", "at": 1, "delay": 0.2},
 {"type": "arrow", "from": "model", "to": "risk", "color": "red", "at": 1, "word": "around"}
]}
```

A plain paragraph without its own visual follows here.'''


class ExtractTests(unittest.TestCase):
    def test_blocks_attach_to_the_paragraph_before_them_and_are_not_narrated(self):
        narration, specs, errors = extract(SCRIPT)
        self.assertEqual(errors, [])
        self.assertNotIn('```', narration)
        self.assertNotIn('{', narration)
        self.assertEqual(len(narration.split('\n\n')), 2)
        self.assertEqual(len(specs[0]['elements']), 3)
        self.assertIsNone(specs[1])

    def test_scripts_without_blocks_are_unchanged(self):
        self.assertEqual(extract('Just narration.\n\nMore narration.'), ('Just narration.\n\nMore narration.', [], []))

    def test_blocks_copied_from_a_chat_window_without_fences_still_work(self):
        copied = '\n'.join(['Guardrails keep AI safe. They sit around the model.', '', 'visual', '{"elements": [',
                            '{"type": "box", "x": 960, "y": 400, "text": "Model", "at": 0}', ']}', '', 'The next paragraph has no visual.'])
        narration, specs, errors = extract(copied)
        self.assertEqual(errors, [])
        self.assertNotIn('{', narration)
        self.assertNotIn('visual', narration.split('\n\n')[0])
        self.assertEqual(specs[0]['elements'][0]['text'], 'Model')
        self.assertIsNone(specs[1])
        # The word "visual" inside narration is left alone.
        self.assertEqual(extract('A visual\nexplanation of data.')[1], [])

    def test_broken_json_is_reported_with_its_scene(self):
        _, _, errors = extract('First paragraph here.\n\n```visual\n{"elements": [\n```')
        self.assertEqual(errors[0][0], 1)
        self.assertIn('cut off', errors[0][1], 'a block left open at the very end is a cut-off answer')
        _, _, errors = extract('First paragraph here.\n\n```visual\n{"elements": [}\n```\n\nSecond paragraph here.')
        self.assertIn('not valid JSON', errors[0][1])


class ValidateTests(unittest.TestCase):
    sentences = ['Guardrails keep AI safe.', 'They sit around the model.']

    def spec(self, **change):
        element = {'type': 'box', 'x': 960, 'y': 400, 'text': 'AI MODEL', 'at': 0, **change}
        return {'elements': [element]}

    def test_problems_name_the_element_and_the_rule(self):
        for change, message in [({'color': 'gold'}, 'color'), ({'x': 5000}, 'x'), ({'type': 'video'}, 'type'),
                                ({'speed': 3}, 'unknown speed'), ({'text': 'x' * 200}, 'text')]:
            with self.assertRaisesRegex(CanvasError, message):
                validate(self.spec(**change), self.sentences)
        with self.assertRaisesRegex(CanvasError, 'unknown element "nowhere"'):
            validate({'elements': [{'type': 'arrow', 'from': 'nowhere', 'to': [10, 10]}]}, self.sentences)

    def test_a_cue_past_the_last_sentence_waits_for_the_last_sentence(self):
        self.assertEqual(validate(self.spec(at=5), self.sentences)['elements'][0]['at'], 1)


class TimingTests(unittest.TestCase):
    def test_elements_land_on_sentences_delays_and_spoken_words(self):
        _, specs, _ = extract(SCRIPT)
        beats = [{'text': 'Guardrails keep AI safe.', 'start': 0.0, 'end': 1.6, 'words': []},
                 {'text': 'They sit around the model.', 'start': 1.9, 'end': 3.6,
                  'words': [{'text': 'They', 'start': 1.9, 'end': 2.1}, {'text': 'sit', 'start': 2.1, 'end': 2.4},
                            {'text': 'around', 'start': 2.4, 'end': 2.8}, {'text': 'the', 'start': 2.8, 'end': 2.9},
                            {'text': 'model.', 'start': 2.9, 'end': 3.6}]}]
        result = timed(validate(specs[0], [b['text'] for b in beats]), beats)
        times = [e['t'] for e in result['elements']]
        self.assertEqual(times[0], 0.0)
        self.assertAlmostEqual(times[1], 2.1, places=3)       # sentence 1 start + 0.2 s
        self.assertLess(times[2], 2.4)                        # just before "around" is spoken
        self.assertGreater(times[2], 2.0)
        self.assertNotIn('at', result['elements'][0])

    def test_elements_glow_when_the_narration_names_them(self):
        def beat(text, start):
            words = [{'text': w, 'start': start + i * .5, 'end': start + i * .5 + .4} for i, w in enumerate(text.split())]
            return {'text': text, 'start': start, 'end': start + len(words) * .5, 'words': words}
        beats = [beat('Every model has a learning rate and many inputs.', 0), beat('The learning rate sets the step size.', 5),
                 beat('Small learning rates crawl, so each input waits.', 9), beat('Then the learning rate settles.', 13)]
        sentences = [b['text'] for b in beats]
        spec = {'elements': [{'type': 'box', 'id': 'rate', 'x': 500, 'y': 500, 'text': 'Learning rate'},
                             {'type': 'box', 'x': 1300, 'y': 300, 'text': 'Step size', 'at': 2},
                             *[{'type': 'pill', 'x': 300 + 300 * i, 'y': 800, 'text': 'Input'} for i in range(3)],
                             {'type': 'headline', 'text': 'Learning rate'}]}
        rows = timed(validate(spec, sentences), beats)['elements']
        rate, step, *inputs, headline = rows
        # Named 2 s after it appeared, then in sentences 1 and 2 ("rates" counts); at most three glows a scene.
        self.assertEqual(rate['tSpoken'], [1.8, 5.3, 9.3])
        self.assertNotIn('tSpoken', step, 'named in sentence 1, before it is on screen')
        self.assertTrue(all('tSpoken' not in row for row in inputs), 'three "input" pills: ambiguous')
        self.assertNotIn('tSpoken', headline)


class ExampleTests(unittest.TestCase):
    def test_the_bundled_example_is_valid_for_every_scene(self):
        from backend.services.director import script_to_video, sentences
        narration, specs, errors = extract((ROOT / 'data/examples/tool-calling-visual.txt').read_text(encoding='utf-8'))
        self.assertEqual(errors, [])
        video = script_to_video('Tool Calling', narration, keep_paragraphs=True)
        self.assertEqual(len(video.scenes), len(specs))
        for scene, spec in zip(video.scenes, specs):
            validate(spec, sentences(scene.narration))



class MachineLearningVisualTests(unittest.TestCase):
    plot = {'id': 'p', 'type': 'plot', 'x': 960, 'y': 500, 'w': 1000, 'h': 500, 'xRange': [0, 10], 'yRange': [-50, 100]}

    def test_formula_curves_become_points_across_the_plot(self):
        spec = {'elements': [self.plot, {'type': 'curve', 'plot': 'p', 'shape': {'type': 'line', 'slope': 2, 'intercept': 1}},
                             {'type': 'curve', 'plot': 'p', 'shape': {'type': 'sigmoid', 'k': 2, 'x0': 5}}]}
        line, sigmoid = validate(spec, ['One.'])['elements'][1:]
        self.assertEqual(line['data'][0], [0, 1])
        self.assertEqual(line['data'][-1], [10, 21])
        self.assertAlmostEqual(sigmoid['data'][len(sigmoid['data']) // 2][1], .5, delta=.05)

    def test_plotted_elements_use_data_coordinates_and_must_name_a_plot(self):
        spec = {'elements': [self.plot, {'type': 'dot', 'plot': 'p', 'x': 4, 'y': -30}]}
        self.assertEqual(validate(spec, ['One.'])['elements'][1]['y'], -30)
        for bad, message in [({'type': 'points', 'plot': 'q', 'data': [[1, 2], [3, 4]]}, 'plot "q"'),
                             ({'type': 'curve', 'plot': 'p', 'data': [[1, 2], [3, 4]], 'start': [[0, 0], [1, 1], [2, 2]]}, 'as many points'),
                             ({'type': 'table', 'x': 10, 'y': 10, 'rows': [['a', 'b']], 'highlight': [[2, 0, 'red']]}, 'outside the table'),
                             ({'type': 'network', 'x': 960, 'y': 500, 'w': 600, 'h': 300, 'layers': [3, 40]}, 'neuron counts')]:
            with self.assertRaisesRegex(CanvasError, message):
                validate({'elements': [self.plot, bad]}, ['One.'])

    def test_the_linear_regression_example_is_valid(self):
        from backend.services.director import script_to_video, sentences
        narration, specs, errors = extract((ROOT / 'data/examples/ml-linear-regression-visual.txt').read_text(encoding='utf-8'))
        self.assertEqual(errors, [])
        video = script_to_video('Linear Regression', narration, keep_paragraphs=True)
        for scene, spec in zip(video.scenes, specs):
            validate(spec, sentences(scene.narration))

    def test_kmeans_is_computed_and_finds_separate_groups(self):
        groups = [[1, 1], [1.5, 2], [2, 1.2], [8, 8], [8.6, 9], [9, 8.2], [5, 1], [5.6, 1.4], [6, .8]]
        row = validate({'elements': [self.plot, {'type': 'clusters', 'plot': 'p', 'data': groups, 'k': 3}]}, ['One.'])['elements'][1]
        final = row['steps'][-1]['labels']
        self.assertEqual(len(set(final[:3])) + len(set(final[3:6])) + len(set(final[6:])), 3, 'each group is one cluster')
        self.assertEqual(len(set(final)), 3)
        self.assertNotEqual(row['steps'][0]['centroids'], row['steps'][-1]['centroids'], 'the centroids move')
        timing = timed({'elements': [self.plot | {'at': 0, 'delay': 0}, row | {'at': 0, 'delay': 0}]},
                       [{'text': 'One.', 'start': 0, 'end': 6}])['elements'][1]
        self.assertLessEqual(timing['dur'] * len(row['steps']), 6, 'every step finishes inside the scene')
        for bad, message in [({'type': 'clusters', 'plot': 'p', 'data': groups}, 'either k or init'),
                             ({'type': 'clusters', 'plot': 'p', 'data': groups, 'k': 9}, 'k must')]:
            with self.assertRaisesRegex(CanvasError, message):
                validate({'elements': [self.plot, bad]}, ['One.'])

    def test_tree_trace_and_folds_are_checked(self):
        tree = {'type': 'tree', 'x': 960, 'y': 200, 'root': {'text': 'Q?', 'children': [{'text': 'A', 'edge': 'yes'}, {'text': 'B', 'edge': 'no'}]},
                'trace': {'at': 1, 'path': [1]}}
        row = validate({'elements': [tree]}, ['One.', 'Two.'])['elements'][0]
        self.assertEqual(row['trace'], {'at': 1, 'delay': 0, 'path': [1]})
        beats = [{'text': 'One.', 'start': 0, 'end': 2}, {'text': 'Two.', 'start': 2.5, 'end': 4}]
        self.assertEqual(timed({'elements': [row]}, beats)['elements'][0]['trace'], {'t': 2.5, 'path': [1]})
        deep = {'text': 'x'}
        for _ in range(5):
            deep = {'text': 'x', 'children': [deep]}
        for bad, message in [(tree | {'trace': {'path': [2]}}, 'leaves the tree'), (tree | {'root': deep}, 'levels'),
                             ({'type': 'folds', 'x': 100, 'y': 100, 'w': 1200, 'k': 5, 'scores': [.9, .8]}, 'one score per fold')]:
            with self.assertRaisesRegex(CanvasError, message):
                validate({'elements': [bad]}, ['One.'])

    def test_grid_window_reveal_and_network_flow(self):
        image = {'type': 'grid', 'x': 100, 'y': 200, 'rows': [[0, 0, 9, 9]] * 4, 'heat': True,
                 'window': {'at': 1, 'delay': .5, 'size': [3, 3], 'step': .4}}
        output = {'type': 'grid', 'x': 900, 'y': 200, 'rows': [[27, 27], [27, 27]], 'reveal': {'at': 1, 'delay': .5, 'step': .4}}
        net = {'type': 'network', 'x': 960, 'y': 800, 'w': 600, 'h': 200, 'layers': [2, 3], 'flow': {'at': 0, 'repeat': 2}}
        rows = validate({'elements': [image, output, net]}, ['One.', 'Two.'])['elements']
        self.assertEqual(rows[0]['window']['path'], [[0, 0], [0, 1], [1, 0], [1, 1]], 'without a path the window scans every position')
        beats = [{'text': 'One.', 'start': 0, 'end': 2}, {'text': 'Two.', 'start': 2.5, 'end': 6}]
        timed_rows = timed({'elements': rows}, beats)['elements']
        self.assertEqual(timed_rows[0]['window']['t'], 3.0)
        self.assertEqual(timed_rows[1]['reveal'], {'step': .4, 't': 3.0})
        self.assertEqual(timed_rows[2]['flow'], {'repeat': 2, 'direction': 'forward', 't': 0})
        for bad, message in [(image | {'window': {'size': [5, 5]}}, 'larger than the grid'),
                             (image | {'window': {'path': [[3, 3]]}}, 'leaves the grid'),
                             (image | {'rows': [[1, 2], [3]]}, 'equal rows'),
                             (image | {'rowLabels': ['a']}, 'one label per row'),
                             (net | {'reveal': {'at': 0}}, 'unknown reveal')]:
            with self.assertRaisesRegex(CanvasError, message):
                validate({'elements': [bad]}, ['One.'])

    def test_relu_and_tanh_curves(self):
        plot = self.plot | {'xRange': [-2, 2], 'yRange': [-1, 2]}
        relu, leaky, tanh = validate({'elements': [plot, {'type': 'curve', 'plot': 'p', 'shape': {'type': 'relu'}},
                                                   {'type': 'curve', 'plot': 'p', 'shape': {'type': 'relu', 'slope': .1}},
                                                   {'type': 'curve', 'plot': 'p', 'shape': {'type': 'tanh'}}]}, ['One.'])['elements'][1:]
        self.assertIn([0.0, 0.0], relu['data'], 'the corner is sampled exactly')
        self.assertEqual(relu['data'][0][1], 0)
        self.assertAlmostEqual(leaky['data'][0][1], -.2)
        self.assertAlmostEqual(tanh['data'][-1][1], .964, places=3)

    def test_upcoming_topic_skips_topics_that_already_have_a_video(self):
        from backend.services.workspaces import MACHINE_LEARNING_TOPICS as topics, upcoming_topic
        made = ['AI vs ML vs Deep Learning', 'Supervised Learning', 'Unsupervised Learning', 'what is machine learning?',
                'Reinforcement Learning', 'Features and Labels', 'Training vs Testing Data']
        self.assertEqual(upcoming_topic({'topics': topics}, made), 'Overfitting and Underfitting')
        self.assertEqual(upcoming_topic({'topics': topics}, []), 'What is Machine Learning?')
        self.assertIsNone(upcoming_topic({'topics': ['A', 'B']}, ['A', 'B']))

    def test_viewer_confusions_reach_the_claude_prompt(self):
        from backend.services.claude_prompt import episode_prompt
        from backend.services.series import recognise
        from backend.services.workspaces import MACHINE_LEARNING_TOPICS as topics
        self.assertEqual(recognise(topics), 'machine-learning')
        self.assertIsNone(recognise(['Cooking', 'Gardening']))
        own = ('Overfitting and Underfitting: A viewer asked why their model fails on new data.\n'
               'Supervised Learning: only for that episode.\nUse an analogy before every term.')
        prompt = episode_prompt('Overfitting and Underfitting', 5, 'Machine Learning', topics, series='machine-learning', questions=own)
        block = prompt[prompt.index('BEGINNER CONFUSION TO FIX'):]
        self.assertIn('A viewer asked why their model fails', block)
        self.assertIn('the truth is a perfect training score', block)
        self.assertIn('Use an analogy before every term.', block)
        self.assertNotIn('only for that episode', block)
        self.assertNotIn('BEGINNER CONFUSION', episode_prompt('Cooking basics', 3))

    def test_series_guides_reach_the_claude_prompt(self):
        from backend.services.claude_prompt import episode_prompt
        from backend.services.series import PRESETS
        prompt = episode_prompt('Backpropagation', 5, 'Deep Learning Visualized', PRESETS['deep-learning']['topics'], series='deep-learning')
        self.assertIn('"flow"', prompt)
        self.assertIn('episode 8 of 20', prompt)
        self.assertIn('yellow = the model', episode_prompt('Backpropagation', 5, 'Any', ['Backpropagation', 'Next']))

    def test_the_deep_learning_example_is_valid(self):
        from backend.services.director import script_to_video, sentences
        narration, specs, errors = extract((ROOT / 'data/examples/dl-neurons-convolution-attention-visual.txt').read_text(encoding='utf-8'))
        self.assertEqual(errors, [])
        video = script_to_video('Deep learning', narration, keep_paragraphs=True)
        for scene, spec in zip(video.scenes, specs):
            validate(spec, sentences(scene.narration))

    def test_neuron_descent_and_sequence_elements(self):
        neuron = validate({'elements': [{'type': 'neuron', 'x': 960, 'y': 540, 'inputs': [2, 1, 3], 'weights': [.5, -1, .25],
                                         'bias': .5, 'activation': 'relu'}]}, ['One.'])['elements'][0]
        self.assertEqual((neuron['products'], neuron['sum'], neuron['output']), ([1, -1, .75], 1.25, 1.25))
        sigmoid = validate({'elements': [{'type': 'neuron', 'x': 960, 'y': 540, 'inputs': [0], 'weights': [1], 'activation': 'sigmoid'}]}, ['One.'])['elements'][0]
        self.assertEqual(sigmoid['output'], .5)
        plot = self.plot | {'xRange': [-4, 4], 'yRange': [-4, 4]}
        calm, wild = validate({'elements': [plot, {'type': 'descent', 'plot': 'p', 'center': [0, 0], 'origin': [3, 3], 'rate': .1, 'moves': 10},
                                            {'type': 'descent', 'plot': 'p', 'center': [0, 0], 'origin': [3, 3], 'scale': [1, 3], 'rate': .3, 'moves': 6}]}, ['One.'])['elements'][1:]
        losses = [s[2] for s in calm['path']]
        self.assertEqual(losses, sorted(losses, reverse=True), 'a small learning rate always goes downhill')
        self.assertLess(losses[-1], losses[0] / 10)
        ys = [s[1] for s in wild['path']]
        self.assertTrue(any(a * b < 0 for a, b in zip(ys, ys[1:])), 'a large learning rate overshoots across the valley')
        flow = validate({'elements': [{'type': 'network', 'x': 960, 'y': 540, 'w': 600, 'h': 300, 'layers': [2, 2],
                                       'flow': {'at': 0, 'direction': 'backward'}}]}, ['One.'])['elements'][0]['flow']
        self.assertEqual(flow['direction'], 'backward')
        for bad, message in [({'type': 'neuron', 'x': 960, 'y': 540, 'inputs': [1, 2], 'weights': [1]}, 'one weight per input'),
                             ({'type': 'attention', 'x': 100, 'y': 700, 'w': 1200, 'tokens': ['a', 'b'], 'focus': 5, 'weights': [.5, .5]}, 'focus'),
                             ({'type': 'denoise', 'x': 100, 'y': 100, 'image': [[0, 2], [1, 1]]}, 'brightness'),
                             ({'type': 'rnn', 'x': 100, 'y': 500, 'w': 1200, 'tokens': ['a'], 'unit': 'CNN'}, 'RNN, LSTM or GRU')]:
            with self.assertRaisesRegex(CanvasError, message):
                validate({'elements': [bad]}, ['One.'])

    def test_compare_panels_and_verdict(self):
        from backend.services.canvas import layout_issues
        spec = validate({'elements': [
            {'type': 'compare', 'left': {'title': 'Before'}, 'right': {'title': 'After', 'color': 'green'},
             'verdict': {'at': 1, 'delay': .5, 'winner': 'right', 'right': 'Better'}},
            {'type': 'box', 'x': 500, 'y': 500, 'text': 'inside the left panel'}]}, ['One.', 'Two.'])
        self.assertEqual(layout_issues(spec), [], 'what sits inside the panels is not an overlap')
        beats = [{'text': 'One.', 'start': 0, 'end': 2}, {'text': 'Two.', 'start': 2.5, 'end': 4}]
        self.assertEqual(timed(spec, beats)['elements'][0]['verdict'], {'winner': 'right', 'right': 'Better', 't': 3.0})
        for bad, message in [({'type': 'compare', 'left': {'title': 'A'}, 'right': {'title': 'B'}, 'verdict': {'winner': 'middle'}}, 'verdict'),
                             ({'type': 'compare', 'left': 'A', 'right': {'title': 'B'}}, 'title'),
                             ({'type': 'box', 'x': 500, 'y': 500, 'verdict': {'winner': 'left'}}, 'unknown verdict|on a compare')]:
            with self.assertRaisesRegex(CanvasError, message):
                validate({'elements': [bad]}, ['One.'])

    def test_the_compare_example_is_valid(self):
        from backend.services.director import script_to_video, sentences
        narration, specs, errors = extract((ROOT / 'data/examples/ml-compare-visual.txt').read_text(encoding='utf-8'))
        self.assertEqual(errors, [])
        video = script_to_video('Compare', narration, keep_paragraphs=True)
        for scene, spec in zip(video.scenes, specs):
            validate(spec, sentences(scene.narration))

    def test_the_neuron_descent_sequence_example_is_valid(self):
        from backend.services.director import script_to_video, sentences
        narration, specs, errors = extract((ROOT / 'data/examples/dl-neuron-descent-sequence-visual.txt').read_text(encoding='utf-8'))
        self.assertEqual(errors, [])
        video = script_to_video('Deep learning 2', narration, keep_paragraphs=True)
        for scene, spec in zip(video.scenes, specs):
            validate(spec, sentences(scene.narration))

    def test_the_trees_clusters_and_folds_example_is_valid(self):
        from backend.services.director import script_to_video, sentences
        narration, specs, errors = extract((ROOT / 'data/examples/ml-trees-clusters-folds-visual.txt').read_text(encoding='utf-8'))
        self.assertEqual(errors, [])
        video = script_to_video('Trees', narration, keep_paragraphs=True)
        for scene, spec in zip(video.scenes, specs):
            validate(spec, sentences(scene.narration))


class LayoutCheckTests(unittest.TestCase):
    def test_tidy_moves_the_later_element_clear_and_keeps_it_on_screen(self):
        from backend.services.canvas import layout_issues, tidy
        spec = validate({'elements': [{'type': 'network', 'x': 960, 'y': 560, 'w': 1200, 'h': 520, 'layers': [3, 2], 'at': 0},
                                      {'type': 'pill', 'id': 'tag', 'x': 1640, 'y': 300, 'text': 'prediction', 'at': 1},
                                      {'type': 'arrow', 'from': 'tag', 'to': [1500, 600], 'at': 1}]}, ['One.', 'Two.'])
        spec, notes = tidy(spec)
        self.assertEqual(layout_issues(spec), [])
        self.assertEqual(len(notes), 1)
        self.assertIn('pill "prediction"', notes[0])
        self.assertEqual(spec['elements'][0]['x'], 960, 'the earlier, larger element stays put')
        # Nowhere to go: two full-stage boxes stay where they are and are still reported.
        crowded, notes = tidy(validate({'elements': [{'type': 'box', 'x': 960, 'y': 540, 'w': 1700, 'h': 700, 'text': 'A', 'at': 0},
                                                     {'type': 'box', 'x': 960, 'y': 540, 'w': 1600, 'h': 650, 'text': 'B', 'at': 1}]}, ['One.', 'Two.']))
        self.assertEqual(notes, [])
        self.assertTrue(layout_issues(crowded))

    def issues(self, *elements):
        from backend.services.canvas import layout_issues
        return layout_issues(validate({'elements': list(elements)}, ['One.', 'Two.']))

    def test_clashes_off_frame_and_caption_area_are_reported(self):
        a = {'type': 'box', 'x': 600, 'y': 500, 'w': 400, 'h': 150, 'text': 'Data', 'at': 0}
        b = {'type': 'box', 'x': 700, 'y': 520, 'w': 400, 'h': 150, 'text': 'Model', 'at': 1}
        self.assertTrue(any('overlaps' in m for m in self.issues(a, b)))
        self.assertTrue(any('caption' in m for m in self.issues({**a, 'y': 900})))
        self.assertTrue(any('edge' in m for m in self.issues({**a, 'x': 1850})))

    def test_intended_overlays_are_not_reported(self):
        box = {'id': 'm', 'type': 'box', 'x': 600, 'y': 500, 'w': 400, 'h': 150, 'text': 'Model', 'at': 0}
        later = {**box, 'id': 'n', 'at': 1, 'fill': 'tint'}             # the same box redrawn to recolour it
        badge = {'type': 'check', 'x': 790, 'y': 430, 'at': 1}           # a badge on its corner
        gone = {'type': 'pill', 'x': 600, 'y': 500, 'text': 'Old', 'at': 0, 'out': {'at': 1}}
        self.assertEqual(self.issues(box, later, badge), [])
        self.assertEqual(self.issues({**box, 'at': 1}, gone), [], 'one leaves before the other arrives')
        self.assertEqual(self.issues({'type': 'text', 'x': 960, 'y': 300, 'text': 'What is Machine Learning?', 'size': 'title', 'at': 0}), [],
                         'oversized text is drawn smaller to fit')



class AnimationActionTests(unittest.TestCase):
    sentences = ['One.', 'Two.', 'Three.']

    def test_actions_validate_and_time_on_sentences(self):
        spec = {'elements': [{'id': 'm', 'type': 'box', 'x': 500, 'y': 400, 'text': 'Model', 'at': 0,
                              'moveTo': {'at': 1, 'x': 900, 'y': 300}, 'dim': {'at': 2}},
                             {'type': 'bubble', 'x': 100, 'y': 600, 'text': 'typed text', 'typing': True, 'at': 1}],
                'camera': [{'at': 2, 'x': 900, 'y': 300, 'zoom': 1.5}]}
        beats = [{'text': t, 'start': i * 2.0, 'end': i * 2.0 + 1.5, 'words': []} for i, t in enumerate(self.sentences)]
        result = timed(validate(spec, self.sentences), beats)
        box = result['elements'][0]
        self.assertEqual(box['move']['t'], 2.0)
        self.assertEqual((box['move']['x'], box['move']['y'], box['move']['dur']), (900, 300, .9))
        self.assertEqual(box['tDim'], 4.0)
        self.assertTrue(result['elements'][1]['typing'])
        self.assertEqual(result['camera'][0]['t'], 4.0)
        self.assertEqual(result['camera'][0]['zoom'], 1.5)

    def test_invalid_actions_are_explained(self):
        for element, message in [({'type': 'box', 'x': 1, 'y': 1, 'moveTo': {'x': 3000, 'y': 1}}, 'moveTo x'),
                                 ({'type': 'pill', 'x': 1, 'y': 1, 'text': 'a', 'typing': True}, 'bubble and text'),
                                 ({'type': 'arrow', 'from': [1, 1], 'to': [2, 2], 'moveTo': {'x': 3, 'y': 3}}, 'x and y can move')]:
            with self.assertRaisesRegex(CanvasError, message):
                validate({'elements': [element]}, self.sentences)
        with self.assertRaisesRegex(CanvasError, 'zoom'):
            validate({'elements': [{'type': 'box', 'x': 1, 'y': 1}], 'camera': [{'zoom': 9}]}, self.sentences)


class EpisodePromptTests(unittest.TestCase):
    def test_copy_prompt_teaches_visual_storytelling_and_scene_quality(self):
        from backend.services.claude_prompt import episode_prompt
        prompt = episode_prompt('Retrieval-Augmented Generation')
        for instruction in (
            'identify its one teaching point',
            'starting state, the action or change,',
            'Reuse one concrete example across related scenes',
            'Do not default to cards',
            'Time each reveal, movement, highlight,',
            'the visual proves the spoken point',
        ):
            self.assertIn(instruction, prompt)

    def test_copy_prompt_defaults_to_seven_minutes_and_supports_thirty(self):
        from backend.services.claude_prompt import episode_prompt
        prompt = episode_prompt('Tokens')
        self.assertIn('about 945 words (about 7 minutes)', prompt)
        long_prompt = episode_prompt('Tokens', 30)
        self.assertIn('about 4050 words (about 30 minutes)', long_prompt)
        self.assertIn('34–55 words in total', long_prompt)

    def test_the_prompt_places_the_episode_in_its_playlist(self):
        from backend.services.claude_prompt import episode_prompt
        from backend.services.workspaces import MACHINE_LEARNING_TOPICS as topics
        prompt = episode_prompt('Linear Regression', 4, 'Machine Learning', topics)
        self.assertIn('about: Linear Regression', prompt.splitlines()[0])
        self.assertIn('episode 9 of 20', prompt)
        self.assertIn('The next episode is "Logistic Regression"', prompt)
        self.assertIn('Overfitting and Underfitting', prompt)
        self.assertIn('"type": "plot"', prompt.replace('plot: {"id"', '"type": "plot"'))
        first = episode_prompt('What is Machine Learning?', 4, 'Machine Learning', topics)
        self.assertIn('first episode', first)
        self.assertNotIn('SERIES CONTEXT', episode_prompt('Anything', 3))


if __name__ == '__main__':
    unittest.main()


class PastedFormatTests(unittest.TestCase):
    NARRATION = 'Models learn from many examples each day. They improve with practice over time.'
    VISUAL = '{\n  "elements": [{"type": "pill", "x": 300, "y": 300, "text": "Data", "at": 0}]\n}'
    PUBLISH = '{"titles": ["How Models Learn"], "description": "About models.", "tags": ["ml"], "hashtags": ["ML"]}'

    def test_blocks_are_found_however_a_chat_app_pasted_them(self):
        from backend.services.seo import extract as extract_publish
        for label in ('Code snippet\n', 'JSON\n', '', 'visual\n'):
            for fence in (('', ''), ('```json\n', '\n```'), ('```\n', '\n```')):
                if label and fence[0]:
                    continue
                text = (f'{self.NARRATION}\n\n{label}{fence[0]}{self.VISUAL}{fence[1]}\n'
                        f'{label}{fence[0]}{self.PUBLISH}{fence[1]}\n')
                rest, seo, problem = extract_publish(text)
                self.assertIsNone(problem, (label, fence))
                self.assertEqual(seo['titles'], ['How Models Learn'], (label, fence))
                narration, specs, errors = extract(rest)
                self.assertEqual((narration, errors), (self.NARRATION, []), (label, fence))
                self.assertEqual(specs[0]['elements'][0]['text'], 'Data')

    def test_other_json_and_braces_in_narration_are_left_alone(self):
        from backend.services.canvas import normalize_blocks
        text = 'A dictionary looks like {"name": "Ada"} in Python.\n\n{"something": "else"}\n'
        self.assertEqual(normalize_blocks(text), text)


class ChatCleanupTests(unittest.TestCase):
    def test_what_chat_apps_add_around_a_script_is_removed(self):
        from backend.services.canvas import clean_chat_text
        text = ("Sure! Here's your complete script:\n\n## Scene 1: The idea\n\n**Scene 1**\n\n"
                "Models learn from **many** examples.[1] They improve over *time*.[2, 3]\n\n---\n\n"
                '```visual\n{"elements": [{"type": "pill", "x": 1, "y": 1, "text": "[2, 3]", "at": 0}], "scenes": [2, 3]}\n```\n\n'
                "Narration: Then they predict.\n\n**Sources**\n1. https://example.org\n\nLet me know if you'd like changes!")
        cleaned = clean_chat_text(text)
        self.assertIn('Models learn from many examples. They improve over time.', cleaned)
        self.assertIn('"text": "[2, 3]"', cleaned, 'blocks are never touched')
        self.assertIn('"scenes": [2, 3]', cleaned)
        self.assertIn('Then they predict.', cleaned)
        for gone in ('Sure!', '## Scene', '**Scene 1**', '---', 'Sources', 'example.org', 'Let me know', 'Narration:', '[1]'):
            self.assertNotIn(gone, cleaned, gone)

    def test_real_narration_is_kept(self):
        from backend.services.canvas import clean_chat_text
        text = ("Here's the thing: models only learn from examples.\n\nPart 2 of the data is kept for testing.\n\n"
                "Sure, a model can memorise answers, so we test it on new data.")
        self.assertEqual(clean_chat_text(text), text)


class CutOffAnswerTests(unittest.TestCase):
    def test_an_answer_cut_off_inside_a_block_says_so(self):
        from backend.services.script_check import check
        text = ('Imagine a medical test for a rare disease. A lazy model could predict that everyone is healthy. '
                'It would be right ninety five times out of a hundred, yet it would miss every sick patient in the test.\n\nCode snippet\n{"elements": [\n'
                '  {"type": "bar", "x": 760, "y": 400, "w": 400, "h": 80, "text": "95 Healthy", "at": 0},\n  {"type": "headlin')
        errors = [i for i in check(text, 'Accuracy')['issues'] if i['level'] == 'error']
        self.assertEqual(len(errors), 1)
        self.assertIn('cut off', errors[0]['message'])
        self.assertNotIn('validation error', errors[0]['message'])

    def test_technical_validation_messages_are_put_plainly(self):
        from backend.services.script_check import plain_error
        message = ("1 validation error for VideoScript\nscenes.1.narration\n  Value error, narration must end as a complete sentence "
                   "[type=value_error, input_value='Code snippet {\"elements\"...', input_type=str]")
        self.assertTrue(plain_error(message, '').startswith('Scene 2 contains part of a visual block'))
        self.assertEqual(plain_error('Plain words already.', ''), 'Plain words already.')
