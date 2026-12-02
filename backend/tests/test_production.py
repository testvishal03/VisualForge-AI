import copy
import json
import tempfile
import unittest
from pathlib import Path

from backend.services.production_validation import validate_production, timing_issues
from backend.services.production_repair import repair_production
from backend.services import canvas
from backend.services.director import sentences

PARAGRAPH = ('A search system retrieves the relevant passage from the policy document. '
             'The question passes to the model with that passage so the answer can use the supplied evidence.')


def visual():
    return {'elements': [
        {'id': 'question', 'type': 'box', 'x': 350, 'y': 400, 'text': 'Question', 'at': 0},
        {'id': 'model', 'type': 'box', 'x': 1500, 'y': 400, 'text': 'Model', 'at': 1},
        {'type': 'mover', 'from': 'question', 'to': 'model', 'text': 'Question', 'at': 1, 'word': 'passes', 'dur': 1},
    ]}


def publishing():
    return {'titles': [f'RAG Explained Visually: A Clear Guide for Beginners {n}' for n in range(1, 6)],
            'description': ' '.join(['This lesson explains retrieval and context using a fictional policy example.'] * 15),
            'tags': [f'rag topic {n}' for n in range(15)], 'hashtags': ['RAG', 'AI', 'Learn'],
            'thumbnail': {'text': 'OPEN BOOK AI', 'scene': 1},
            'hook': {'line': 'Does RAG retrain the model?', 'scene': 1},
            'parts': [{'title': 'The question', 'from': 1}, {'title': 'The answer', 'from': 2}]}


def script(first=None, second=None, metadata=None):
    return '\n\n'.join([PARAGRAPH, '```visual\n' + json.dumps(first or visual()) + '\n```',
                           PARAGRAPH.replace('A search system', 'The search system'),
                           '```visual\n' + json.dumps(second or visual()) + '\n```',
                           '```publish\n' + json.dumps(metadata or publishing()) + '\n```'])


class ProductionTests(unittest.TestCase):
    def test_cli_measured_duration_matches_frame_rounded_renderer_timeline(self):
        from backend.scripts.production_script import main
        from contextlib import redirect_stdout
        import io
        beats = [{'text': p, 'start': i*5.6, 'end': 4 if i == 0 else 12.001}
                 for i,p in enumerate(sentences(PARAGRAPH))]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'script.txt').write_text(script(), encoding='utf-8')
            (root/'props.json').write_text(json.dumps({'videoData': {
                'scenes': [{'id': n, 'duration':12.001, 'beats':beats} for n in (1,2)],
                'style': {'showIntro':True, 'intro':{'duration':2}, 'showOutro':False}}}), encoding='utf-8')
            with redirect_stdout(io.StringIO()):
                result = main(['--input',str(root/'script.txt'),'--topic','Retrieval',
                               '--report',str(root/'report.json'),'--measured-props',str(root/'props.json')])
            report = json.loads((root/'report.json').read_text(encoding='utf-8'))
        self.assertEqual(result, 0, report)
        self.assertEqual(report['timing'], 'measured')
        self.assertEqual(report['measured_video_seconds'], 28.067)

    def test_complete_production_import_enables_measured_timing_gate(self):
        from backend.services.script_projects import create
        from backend.services.editor_store import EditorStore
        from backend.services.seo import extract
        root = Path(__file__).resolve().parents[2]
        raw = (root/'data/examples/rag-policy-visual.txt').read_text(encoding='utf-8')
        rest, metadata, error = extract(raw)
        self.assertIsNone(error)
        narration, specs, errors = canvas.extract(rest)
        self.assertFalse(errors)
        with tempfile.TemporaryDirectory() as directory:
            project = create(EditorStore(Path(directory)), 'RAG', narration,
                             {'mode': 'script', 'seo': metadata}, specs)
        self.assertEqual(project['source']['production_contract'], 1)

    def test_actual_geometry_and_measured_short_lengths_are_checked(self):
        bad = visual(); bad['elements'][0]['x'] = 1850
        self.assertIn('canvas_geometry', {r['code'] for r in validate_production(script(first=bad), strict=True)['issues']})
        metadata = publishing(); metadata['shorts'] = [{'scenes':[1,2], 'hook':'Can context help?'}]
        beats = [{'text':p, 'start':n*20, 'end':(n+1)*20} for n,p in enumerate(sentences(PARAGRAPH))]
        result = validate_production(script(metadata=metadata), strict=True, measured={1:beats,2:beats})
        self.assertIn('short_duration', {r['code'] for r in result['issues']})

    def test_reference_rag_episode_passes_the_real_strict_contract(self):
        root = Path(__file__).resolve().parents[2]
        result = validate_production((root/'data/examples/rag-policy-visual.txt').read_text(encoding='utf-8'), 'RAG', strict=True)
        self.assertTrue(result['valid'], result['issues'])
        self.assertEqual(result['scenes'], 22)
        self.assertGreater(result['words'], 945)

    def test_generation_reuses_accepted_checkpoints_after_a_later_scene_fails(self):
        from backend.services.production_generation import generate_episode
        def draft(subject):
            return {'narration': PARAGRAPH.replace('A search system', subject), 'visual': visual()}
        class Engine:
            cache_identity = 'test-production-model'
            def __init__(self, responses): self.responses = iter(responses); self.calls = 0; self.schemas = []
            def generate(self, prompt, **kwargs):
                self.calls += 1
                return json.dumps(next(self.responses))
            def generate_json(self, prompt, schema, **kwargs):
                self.schemas.append(schema)
                return self.generate(prompt, **kwargs)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)/'script.txt'
            initial = Engine([{'points':['First useful idea','Second useful idea','Third useful idea']},
                              draft('A search system'), {'narration':'Broken.', 'visual':{'elements':[]}}])
            with self.assertRaisesRegex(ValueError, 'scene-2'):
                generate_episode('Retrieval basics', out, initial, minutes=.5, attempts=1)
            self.assertFalse(out.exists())
            resumed = Engine([draft('The retrieval application'), draft('This document search tool'), publishing()])
            report = generate_episode('Retrieval basics', out, resumed, minutes=.5, attempts=1)
            self.assertTrue(report['valid'])
            self.assertEqual(resumed.calls, 3)  # scene 2, scene 3, metadata; outline and scene 1 reused
            self.assertEqual(len(resumed.schemas), 2)
            self.assertIn('visual', resumed.schemas[0]['properties'])
            self.assertTrue(out.exists())

    def test_complete_script_and_legacy_metadata_have_different_contracts(self):
        self.assertTrue(validate_production(script(), 'RAG', strict=True)['valid'])
        old = publishing(); old['titles'] = ['RAG']; old['tags'] = []; old['hashtags'] = []
        self.assertTrue(validate_production(script(metadata=old), 'RAG')['valid'])
        self.assertFalse(validate_production(script(metadata=old), 'RAG', strict=True)['valid'])

    def test_invalid_schema_and_publishing_references_are_named(self):
        for mutate in (lambda s: s['elements'][0].update(type='magic'),
                       lambda s: s['elements'][0].pop('x'),
                       lambda s: s['elements'][1].update(id='question'),
                       lambda s: s['elements'][0].update(at=99),
                       lambda s: s['elements'][2].update(to='missing')):
            spec = visual(); mutate(spec)
            report = validate_production(script(first=spec), 'RAG', strict=True)
            self.assertFalse(report['valid'])
            self.assertTrue(any(r['scene'] == 1 and r['path'].startswith('scenes.1.visual') for r in report['issues']))

    def test_camera_survives_nested_network_flow_validation(self):
        spec = {'elements': [{'type': 'network', 'x': 200, 'y': 250, 'w': 1200, 'h': 400,
                              'layers': [2, 2], 'at': 0, 'flow': {'at': 1}}],
                'camera': [{'at': 1, 'x': 960, 'y': 540, 'zoom': 1.2, 'dur': .5}]}
        clean = canvas.validate(spec, sentences(PARAGRAPH))
        self.assertEqual(clean['camera'][0]['zoom'], 1.2)
        metadata = publishing(); metadata['hook']['scene'] = 3
        self.assertIn('scene_reference', {r['code'] for r in validate_production(script(metadata=metadata))['issues']})

    def test_measured_mover_overrun_and_expired_endpoint_are_rejected(self):
        spec = visual(); spec['elements'][0]['out'] = {'at': 1, 'delay': .2}
        beats = [{'text': sentences(PARAGRAPH)[0], 'start': 0, 'end': 4, 'words': []},
                 {'text': sentences(PARAGRAPH)[1], 'start': 5.6, 'end': 6, 'words': []}]
        clean = canvas.validate(spec, sentences(PARAGRAPH))
        codes = {r['code'] for r in timing_issues(clean, sentences(PARAGRAPH), 1, beats)}
        self.assertIn('animation_overrun', codes)
        self.assertIn('endpoint_visibility', codes)

    def test_missing_spoken_word_and_persistent_type_are_reported(self):
        wrong = visual(); wrong['elements'][2]['word'] = 'teleports'
        self.assertIn('missing_word_cue', {r['code'] for r in validate_production(script(first=wrong), strict=True)['issues']})
        changed = visual(); changed['elements'][0]['type'] = 'bubble'
        result = validate_production(script(second=changed), strict=True)
        self.assertIn('persistent_type', {r['code'] for r in result['issues']})

    def test_targeted_repair_preserves_valid_scene_and_publishing_spans(self):
        bad = visual(); bad['elements'][2]['to'] = 'missing'
        source = script(first=bad)
        seen = []
        def regenerate(request):
            seen.append(request)
            return visual()
        result = repair_production(source, regenerate, 'RAG')
        self.assertTrue(result['report']['valid'])
        self.assertEqual([(r['kind'], r['scene']) for r in seen], [('visual', 1)])
        self.assertEqual(source[source.index('The search system'):], result['text'][result['text'].index('The search system'):])

    def test_broken_json_gets_local_repair_and_failures_are_bounded(self):
        source = script().replace(json.dumps(visual()), '{"elements": [invalid]}', 1)
        result = repair_production(source, lambda r: visual(), 'RAG')
        self.assertTrue(result['report']['valid'])
        calls = []
        def broken(request):
            calls.append(request)
            return {'elements': [{'type': 'magic'}]}
        failed = repair_production(source, broken, 'RAG', attempts=2)
        self.assertFalse(failed['report']['valid'])
        self.assertEqual(len(calls), 2)
        self.assertEqual(failed['text'], source)

    def test_paragraph_budget_cannot_be_overridden_by_editorial_review(self):
        source = script().replace(PARAGRAPH, 'Word ' * 61 + '.', 1)
        result = validate_production(source, 'RAG', strict=True)
        self.assertFalse(result['valid'])
        self.assertIn('paragraph_length', {r['code'] for r in result['issues']})
        self.assertEqual(result['educational_review']['factual_accuracy'], 'requires_review')

    def test_three_prompt_layers_share_the_configured_rag_example(self):
        from backend.services.claude_prompt import prompt_layers
        from backend.llm.prompts import factual_guidance
        layers = prompt_layers('RAG', playlist='Generative AI', topics=['Embeddings', 'RAG', 'Prompt Engineering'])
        self.assertEqual(list(layers), ['master', 'series', 'episode'])
        self.assertIn('INSTRUCTION PRIORITIES', layers['master'])
        self.assertNotIn('Company Leave Policy, Section 3', layers['master'])
        self.assertIn('"annual_leave_days": 20', layers['episode'])
        self.assertIn('"carry_forward_limit": 5', factual_guidance('RAG'))
        self.assertIn('Prompt Engineering', layers['series'])
        self.assertNotIn('Company Leave Policy', factual_guidance('Photosynthesis'))


if __name__ == '__main__':
    unittest.main()
