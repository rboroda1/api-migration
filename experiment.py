"""Run shared, reproducible-budget API migration experiments."""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time
import uuid
import hashlib

from llm import generate
from provenance import digest_text, image_id, machine, model_id
from protocol_lock import validate_args, verify_files, verify_model

from executor import run
from methods import level1, level2, level3
from metrics import changes
from verifier import verify

ROOT = Path(__file__).resolve().parent
METHODS = {"level1": level1.migrate, "level2": level2.migrate, "level3": level3.migrate}


def save(result, directory):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ') + '-' + uuid.uuid4().hex[:8] + '.json')
    path.write_text(json.dumps(result, indent=2) + '\n')
    print(f'Results: {path}', flush=True)


def resolve_images(problem, old_override=None, target_override=None):
    """Each problem declares images; older sklearn development records use defaults."""
    old = old_override or problem.get('old_image')
    target = target_override or problem.get('target_image')
    if (problem.get('library'), problem.get('old_version'), problem.get('target_version')) == ('scikit-learn', '1.1.3', '1.4.2'):
        old = old or 'api-migration-sklearn:1.1.3'
        target = target or 'api-migration-sklearn:1.4.2'
    if not old or not target:
        raise ValueError('Problem must specify old_image and target_image, or provide CLI overrides')
    return old, target


def discover_problems(root, suite, library=None):
    base = root / 'benchmark' if suite == 'development' else root / 'benchmark' / suite
    found = []
    for path in sorted(base.rglob('problem.json')):
        if suite == 'development' and ({'final', 'evaluation'} & set(path.relative_to(base).parts)):
            continue
        if library and library != 'all' and not path.parent.name.startswith(library + '_'):
            continue
        found.append(path.parent)
    return found


def method_order(methods, problem_id):
    if not methods:
        return []
    offset = int(hashlib.sha256(problem_id.encode()).hexdigest(), 16) % len(methods)
    return methods[offset:] + methods[:offset]


def prepare(problem, source, harness, args):
    def execute(image, program, inputs):
        return run(image, program, inputs, harness, args.execution_timeout)
    reference = execute(args.old_image, source, problem['development_cases'])
    broken = execute(args.target_image, source, problem['development_cases']) if reference.ok else None
    error = ''
    if not reference.ok:
        error = 'original_environment_failed'
    elif broken.ok or broken.failure != 'runtime_error':
        error = 'benchmark_not_eligible_or_target_unavailable'
    elif problem.get('expected_error_contains') and problem['expected_error_contains'] not in broken.traceback:
        error = 'unexpected_target_error'
    return execute, reference, broken, error


def evaluate(problem, source, args, method, execute, reference, broken, setup_failure=''):
    start = time.monotonic()
    result = {'schema_version': 2, 'problem': problem['id'], 'method': method, 'config': vars(args),
              'reference': asdict(reference), 'original_in_target': asdict(broken) if broken else None,
              'problem_metadata': {k: problem.get(k) for k in ('library', 'category', 'difficulty', 'api_change_id', 'old_version', 'target_version')},
              'provenance': getattr(args, 'provenance', None),
              'attempts': [], 'failure': setup_failure, 'llm_calls': 0,
              'first_attempt_execution_success': False, 'first_attempt_behavioral_success': False,
              'overall_execution_success': False, 'overall_behavioral_success': False,
              'held_out_success': None, 'held_out': None}
    feedback = None
    if not setup_failure:
        for index in range(args.max_attempts):
            attempt = {'number': index + 1, 'migration': None, 'candidate': None, 'verification': None,
                       'failure': '', 'changes': None, 'verification_seconds': 0.0}
            result['attempts'].append(attempt)
            try:
                migration = METHODS[method](source, broken.traceback, problem['library'], problem['old_version'],
                                            problem['target_version'], args, feedback=feedback)
                # Level 3 stops before inference on ambiguous localization.
                if migration.inference or migration.raw_response:
                    result['llm_calls'] += 1
                attempt['migration'] = asdict(migration)
                attempt['failure'] = migration.failure
                if not migration.failure:
                    attempt['changes'] = changes(source, migration.source)
                    try:
                        compile(migration.source, 'candidate.py', 'exec')
                    except (SyntaxError, ValueError, TypeError) as error:
                        attempt['failure'] = 'syntax_error'
                        attempt['error'] = str(error)
                    else:
                        began = time.monotonic()
                        candidate = execute(args.target_image, migration.source, problem['development_cases'])
                        attempt['candidate'] = asdict(candidate)
                        attempt['verification'] = verify(reference, candidate, problem['comparison'])
                        attempt['verification_seconds'] = time.monotonic() - began
                        attempt['failure'] = attempt['verification']['failure']
                        result['overall_execution_success'] |= attempt['verification']['execution_success']
                        result['overall_behavioral_success'] |= attempt['verification']['behavioral_success']
            except Exception as error:
                # An exception during the call still consumed an attempted model request.
                result['llm_calls'] += 1
                attempt['failure'] = 'llm_or_method_error'
                attempt['error'] = f'{type(error).__name__}: {error}'
            if index == 0 and attempt['verification']:
                result['first_attempt_execution_success'] = attempt['verification']['execution_success']
                result['first_attempt_behavioral_success'] = attempt['verification']['behavioral_success']
            if result['overall_behavioral_success']:
                held_start = time.monotonic()
                held_reference = execute(args.old_image, source, problem['held_out_cases'])
                held_candidate = execute(args.target_image, migration.source, problem['held_out_cases'])
                held_verification = verify(held_reference, held_candidate, problem['comparison'])
                result['held_out'] = {'reference': asdict(held_reference), 'candidate': asdict(held_candidate),
                                      'verification': held_verification,
                                      'seconds': time.monotonic() - held_start}
                result['held_out_success'] = held_verification['behavioral_success']
                result['failure'] = '' if result['held_out_success'] else 'held_out_failed'
                break
            details = attempt.get('error') or (attempt['migration'] or {}).get('method_info', {}).get('error', '')
            if attempt['candidate']:
                details = attempt['candidate'].get('traceback', '')
            feedback = json.dumps({'failure': attempt['failure'], 'details': details}, ensure_ascii=False)
            if attempt['failure'] == 'ambiguous_error_localization':
                result['failure'] = attempt['failure']
                break
        else:
            result['failure'] = 'exhausted_retry_budget'
    result['retries'] = max(0, result['llm_calls'] - 1)
    result['total_seconds'] = time.monotonic() - start
    result['input_tokens'] = sum((a['migration'] or {}).get('inference', {}).get('input_tokens') or 0 for a in result['attempts'])
    result['output_tokens'] = sum((a['migration'] or {}).get('inference', {}).get('output_tokens') or 0 for a in result['attempts'])
    result['tokens_missing'] = any((a['migration'] or {}).get('inference', {}).get('input_tokens') is None or
                                   (a['migration'] or {}).get('inference', {}).get('output_tokens') is None
                                   for a in result['attempts'])
    result['total_tokens'] = None if result['tokens_missing'] else result['input_tokens'] + result['output_tokens']
    result['llm_inference_seconds'] = sum((a['migration'] or {}).get('inference', {}).get('seconds') or 0 for a in result['attempts'])
    result['symbolic_analysis_seconds'] = sum((a['migration'] or {}).get('method_info', {}).get('symbolic_analysis_seconds') or 0 for a in result['attempts'])
    result['transformation_seconds'] = sum((a['migration'] or {}).get('method_info', {}).get('transformation_seconds') or 0 for a in result['attempts'])
    result['verification_seconds'] = sum(a['verification_seconds'] for a in result['attempts']) + ((result['held_out'] or {}).get('seconds') or 0)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--method', choices=[*METHODS, 'all'], default='level1')
    selector = parser.add_mutually_exclusive_group()
    selector.add_argument('--problem', default=None)
    selector.add_argument('--benchmark', choices=['numpy', 'pandas', 'sklearn', 'all'])
    parser.add_argument('--suite', choices=['development', 'final', 'evaluation'], default='development')
    parser.add_argument('--frozen-protocol', help='Enforce an existing protocol manifest')
    parser.add_argument('--capture-environment', action='store_true', help='Record model digest, image IDs, and machine details')
    parser.add_argument('--warmup', action='store_true', help='Make one shared model warm-up call before the run')
    parser.add_argument('--max-attempts', type=int, default=3)
    parser.add_argument('--model', default='qwen2.5-coder:7b')
    parser.add_argument('--host', default='http://127.0.0.1:11434')
    parser.add_argument('--temperature', type=float, default=0.0)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--llm-timeout', type=int, default=600)
    parser.add_argument('--execution-timeout', type=int, default=30)
    parser.add_argument('--old-image', help='Override the problem old environment image')
    parser.add_argument('--target-image', help='Override the problem target environment image')
    parser.add_argument('--results-dir', default=str(ROOT / 'results'))
    args = parser.parse_args()
    if args.max_attempts < 1:
        parser.error('--max-attempts must be positive')
    frozen = None
    if args.frozen_protocol:
        try:
            manifest_path = Path(args.frozen_protocol)
            frozen = json.loads(manifest_path.read_text())
            validate_args(frozen, args)
            verify_files(frozen)
            verify_model(frozen)
            if any(Path(args.results_dir).glob('*.json')):
                raise ValueError('Frozen runs require a fresh results directory')
            for tag, item in frozen['images'].items():
                if image_id(item['id']).get('id') != item['id']:
                    raise ValueError('Frozen Docker image ID not available: ' + tag)
        except (OSError, ValueError, KeyError, TypeError) as error:
            print(f'Frozen protocol check failed: {error}', file=sys.stderr)
            return 1
    available = discover_problems(ROOT, args.suite, args.benchmark)
    if args.benchmark:
        folders = available
    else:
        wanted = args.problem or 'sklearn_001'
        folders = [p for p in available if p.name == wanted]
    if not folders:
        print('No matching benchmark problems found.', file=sys.stderr)
        return 1
    methods = list(METHODS) if args.method == 'all' else [args.method]
    environment = {'machine': machine(), 'model': model_id(args.host, args.model)} if args.capture_environment else None
    warmup = {'enabled': args.warmup}
    if args.warmup:
        try:
            warm = generate('Reply with OK.', args.model, args.host, args.temperature, args.seed, args.llm_timeout)
            warmup.update({'success': True, 'seconds': warm.seconds})
            if frozen:
                verify_model(frozen)
        except Exception as error:
            print(f'Model warm-up failed: {error}', file=sys.stderr)
            return 1
    success = True
    for folder in folders:
        problem_id = folder.name
        try:
            problem = json.loads((folder / 'problem.json').read_text())
            source = (folder / 'source.py').read_text()
            harness = (folder / 'harness.py').read_text()
        except (OSError, ValueError) as error:
            print(f'Cannot load {problem_id}: {error}', file=sys.stderr)
            success = False
            continue
        try:
            old_image, target_image = resolve_images(problem, args.old_image, args.target_image)
        except ValueError as error:
            print(f'Cannot configure {problem_id}: {error}', file=sys.stderr)
            success = False
            continue
        if frozen:
            try:
                verify_files(frozen)
                old_image = frozen['images'][old_image]['id']
                target_image = frozen['images'][target_image]['id']
            except (ValueError, KeyError, OSError) as error:
                print(f'Frozen protocol violation: {error}', file=sys.stderr)
                return 1
        problem_args = argparse.Namespace(**vars(args))
        problem_args.old_image, problem_args.target_image = old_image, target_image
        problem_args.provenance = {'capture_enabled': args.capture_environment,
            'environment': environment, 'warmup': warmup,
            'images': {'old': image_id(old_image), 'target': image_id(target_image)} if args.capture_environment else None,
            'inputs_sha256': {'source': digest_text(source), 'harness': digest_text(harness),
                              'metadata': digest_text((folder / 'problem.json').read_text())}}
        execute, reference, broken, failure = prepare(problem, source, harness, problem_args)
        # Rotate method order reproducibly per problem to limit fixed-order bias.
        problem_methods = method_order(methods, problem_id)
        problem_args.provenance['method_order'] = problem_methods
        if frozen:
            problem_args.provenance['protocol_sha256'] = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
            problem_args.provenance['frozen_model_digest'] = frozen['model']['digest']
        for method in problem_methods:
            print(f'Running {problem_id} / {method}', flush=True)
            if frozen:
                try:
                    verify_model(frozen)
                except ValueError as error:
                    print(f'Frozen protocol violation: {error}', file=sys.stderr)
                    return 1
            result = evaluate(problem, source, problem_args, method, execute, reference, broken, failure)
            if frozen:
                try:
                    verify_model(frozen)
                    verify_files(frozen)
                except (ValueError, OSError) as error:
                    result['protocol_violation'] = str(error)
                    save(result, Path(args.results_dir))
                    print(f'Frozen protocol violation; result is invalid: {error}', file=sys.stderr)
                    return 1
            save(result, Path(args.results_dir))
            print(f"Development: {result['overall_behavioral_success']}; held-out: {result['held_out_success']}; failure: {result['failure'] or 'none'}", flush=True)
            success &= result['held_out_success'] is True
    return 0 if success else 1


if __name__ == '__main__':
    sys.exit(main())
