import unittest

from backend.services.canvas import extract, validate
from backend.services.director import sentences
from backend.services.script_check import check, clarity_score
from backend.services.script_export import editable, script_text


class ScriptExportTests(unittest.TestCase):
    def test_a_finished_project_pastes_back_as_the_same_script(self):
        narration = 'Gradient descent walks downhill on the error. Each step makes the error a little smaller.'
        spec = {'elements': [{'type': 'plot', 'id': 'loss', 'x': 960, 'y': 590, 'w': 1100, 'h': 580, 'xRange': [-4, 4], 'yRange': [-3, 3]},
                             {'type': 'descent', 'plot': 'loss', 'center': [0, 0], 'origin': [-3.2, 2.4], 'scale': [1, 2], 'rate': 0.15,
                              'moves': 10, 'step': 0.6, 'at': 1}]}
        stored = validate(spec, sentences(narration))   # what the project keeps, with computed fields
        project = {'document': {'scenes': [{'narration': narration, 'visual': {'canvas': stored}}]},
                   'source': {'seo': {'titles': ['Gradient Descent'], 'description': '', 'tags': [], 'hashtags': []}}}
        text = script_text(project)
        self.assertIn('```visual\n', text)
        self.assertIn('```publish\n', text)
        narration_back, specs, errors = extract(text.split('```publish')[0])
        self.assertEqual((narration_back, errors), (narration, []))
        validate(specs[0], sentences(narration))  # pastes back without errors
        self.assertNotIn('path', editable(stored)['elements'][1], 'computed fields are not written back')

    def test_the_clarity_score(self):
        self.assertEqual(clarity_score([])['value'], 100)
        issues = [{'level': 'error', 'message': 'x'}, {'level': 'warning', 'message': 'Layout: y'},
                  {'level': 'info', 'message': 'Clarity: z'}, {'level': 'info', 'message': 'Animations: not counted'}]
        score = clarity_score(issues, {'terms': 4, 'explained': 2})
        self.assertEqual((score['value'], score['label']), (100 - 20 - 5 - 2 - 10, 'Needs work'))
        report = check('Models learn from many examples every day. They improve with practice over time and get better.\n\n'
                       'A label is the right answer for one example. Labels guide the model towards the answer.')
        self.assertIn('score', report)
        self.assertGreaterEqual(report['score']['value'], 0)


if __name__ == '__main__':
    unittest.main()
