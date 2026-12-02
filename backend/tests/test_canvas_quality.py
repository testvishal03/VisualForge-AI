import copy
import unittest

from backend.services.canvas import validate
from backend.services.canvas_quality import demonstrates_change, issues
from backend.services.director import sentences


NARRATION = ('A search system retrieves the relevant passage from a document collection. '
             'The question passes to the model along with that passage. '
             'The model uses the supplied context to write an answer to the question.')


def canvas():
    return {'elements': [
        {'id': 'question', 'type': 'box', 'x': 350, 'y': 400, 'text': 'Question', 'at': 0},
        {'id': 'passage', 'type': 'box', 'x': 960, 'y': 400, 'text': 'Passage', 'at': 0},
        {'id': 'model', 'type': 'box', 'x': 1550, 'y': 400, 'text': 'Model', 'at': 1},
        {'type': 'arrow', 'from': 'question', 'to': 'model', 'at': 1},
    ]}


class CanvasQualityTests(unittest.TestCase):
    def test_static_process_is_flagged_but_panning_and_typing_do_not_hide_it(self):
        spec = canvas()
        spec['camera'] = [{'at': 1, 'x': 960, 'y': 540, 'zoom': 1.2, 'dur': 1}]
        spec['elements'].append({'type': 'bubble', 'x': 120, 'y': 650, 'text': 'Question', 'typing': True, 'at': 0})
        clean = validate(spec, sentences(NARRATION))
        self.assertEqual(issues(clean, sentences(NARRATION), 1)[0]['code'], 'canvas_static_process')

    def test_spoken_packet_operation_clears_process_warning(self):
        spec = canvas()
        spec['elements'].append({'type': 'mover', 'from': 'question', 'to': 'model',
                                 'text': 'Question', 'at': 1, 'word': 'passes', 'dur': 1.2})
        clean = validate(spec, sentences(NARRATION))
        self.assertFalse(issues(clean, sentences(NARRATION), 1))

    def test_static_dot_and_no_op_move_are_not_demonstrations(self):
        self.assertFalse(demonstrates_change({'type': 'dot', 'x': 2, 'y': 3}))
        self.assertFalse(demonstrates_change({'type': 'dot', 'path': [[2, 3], [2, 3]]}))
        self.assertFalse(demonstrates_change({'type': 'box', 'x': 100, 'y': 200,
                                             'moveTo': {'x': 100, 'y': 200, 'at': 1}}))
        self.assertTrue(demonstrates_change({'type': 'dot', 'path': [[2, 3], [4, 5]]}))

    def test_short_definitions_and_deliberate_comparisons_can_be_still(self):
        self.assertFalse(issues(canvas(), ['A passage is a short section of a document.'], 1))
        comparison = ' '.join(['The left side is the old version; the right side is the new version.'] * 3)
        self.assertFalse(issues(canvas(), [comparison], 1))

    def test_repetition_uses_actual_canvas_geometry_not_changed_labels(self):
        prior = canvas()
        current = copy.deepcopy(prior)
        current['elements'][0]['text'] = 'Different label'
        codes = {r['code'] for r in issues(current, sentences(NARRATION), 3, [prior, prior])}
        self.assertIn('canvas_repeated_composition', codes)
        current['elements'][0]['x'] += 500
        self.assertNotIn('canvas_repeated_composition',
                         {r['code'] for r in issues(current, sentences(NARRATION), 3, [prior, prior])})

    def test_import_and_export_review_both_inspect_the_authored_canvas(self):
        from backend.services.script_check import check
        from backend.services.scene_direction import visual_issues
        import json
        script = NARRATION + '\n\n```visual\n' + json.dumps(canvas()) + '\n```'
        report = check(script, 'Retrieval')
        self.assertIn('canvas_static_process', {r.get('code') for r in report['issues']})
        doc = {'scenes': [{'narration': NARRATION, 'visual': {'kind': 'explanation',
                            'items': ['Unused fallback'], 'canvas': validate(canvas(), sentences(NARRATION))}}]}
        found = visual_issues(doc)
        self.assertIn('canvas_static_process', {r['code'] for r in found})
        self.assertTrue(all(r['severity'] == 'warning' for r in found))


if __name__ == '__main__':
    unittest.main()
