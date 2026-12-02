"""Generate, validate, or repair an educational production script without changing saved episodes."""
import argparse
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.services.production_generation import generate_episode
from backend.services.production_repair import repair_production
from backend.services.production_validation import validate_production
from backend.services.script_generator import write_json_atomic


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--topic', required=True)
    parser.add_argument('--generate', action='store_true')
    parser.add_argument('--repair', action='store_true')
    parser.add_argument('--compatibility', action='store_true', help='Keep legacy publishing/style limits.')
    parser.add_argument('--minutes', type=float, default=7)
    parser.add_argument('--attempts', type=int, default=2)
    parser.add_argument('--measured-props', type=Path, help='Actual render-props.json with recorded sentence times.')
    args = parser.parse_args(argv)
    if args.generate and (args.input or args.repair) or not args.generate and not args.input:
        parser.error('Choose --generate, or supply --input with optional --repair.')
    if (args.generate or args.repair) and not args.output:
        parser.error('--output is required for generation or repair.')
    paths = [p.resolve() for p in (args.input, args.output, args.report, args.measured_props) if p]
    if len(paths) != len(set(paths)):
        parser.error('Input, output, report and measured-props paths must be different.')
    if args.output and args.output.exists():
        parser.error('Choose a new output path; existing files are preserved.')
    engine = None
    try:
        measured, data = None, None
        if args.measured_props:
            data = json.loads(args.measured_props.read_text(encoding='utf-8'))['videoData']
            measured = {s['id']: s['beats'] for s in data['scenes']}
        if args.generate or args.repair:
            from backend.llm.gguf_llm import create_local_llm
            engine = create_local_llm(offline=True, on_progress=lambda message: print(message, flush=True))
        if args.generate:
            report = generate_episode(args.topic, args.output, engine, minutes=args.minutes, attempts=args.attempts,
                                      on_progress=lambda message: print(message, flush=True))
        else:
            text = args.input.read_text(encoding='utf-8')
            if args.repair:
                from backend.services.prompt_context import PRIORITIES, episode_context
                from backend.services.claude_prompt import rules
                def regenerate(request):
                    # Scope capabilities to the failed block instead of feeding the whole episode.
                    section = rules()
                    from backend.services.production_generation import canvas_contract
                    section = section.split('PUBLISHING (YouTube title, description and tags)', 1)[1] if request['kind'] == 'publish' else canvas_contract()
                    return engine.generate(f'{PRIORITIES}\n{episode_context(args.topic, compact=True)}\n'
                                           f'{section}\nRepair request:\n{json.dumps(request, ensure_ascii=False)}',
                                           max_new_tokens=1800, temperature=0)
                result = repair_production(text, regenerate, args.topic, attempts=args.attempts,
                                           strict=not args.compatibility, measured=measured)
                report = {**result['report'], 'repairs': result['repairs']}
                if report['valid']:
                    args.output.parent.mkdir(parents=True, exist_ok=True)
                    with args.output.open('x', encoding='utf-8') as stream:
                        stream.write(result['text'])
            else:
                report = validate_production(text, args.topic, strict=not args.compatibility, measured=measured)
        if data and report.get('timing') == 'measured':
            from backend.services.bookends import seconds, FPS
            style = data.get('style', {})
            report['measured_video_seconds'] = round(sum(math.ceil((s['duration'] + .5)*FPS)/FPS for s in data['scenes']) +
                seconds(style, 'intro') + seconds(style, 'outro') + (20 if style.get('endScreen') else 0), 3)
        elif data:
            report['audio_regeneration_required'] = True
        write_json_atomic(args.report, report)
        print(json.dumps({'valid': report['valid'], 'scenes': report['scenes'], 'words': report['words'], 'report': str(args.report)}))
        return 0 if report['valid'] else 2
    except (ValueError, OSError, RuntimeError) as exc:
        write_json_atomic(args.report, {'valid': False, 'error': str(exc)})
        print(str(exc), file=sys.stderr)
        return 2
    finally:
        if engine is not None:
            engine.close()


if __name__ == '__main__':
    raise SystemExit(main())
