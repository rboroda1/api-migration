"""Check benchmark eligibility without calling the model or proposing a repair."""
import argparse
import json
from pathlib import Path
import sys
from executor import run
from experiment import ROOT, discover_problems, resolve_images
from provenance import digest_text, image_id
from verifier import verify


def audit(folder, timeout=30, check_reference=False):
    problem = json.loads((folder / 'problem.json').read_text())
    source = (folder / 'source.py').read_text()
    harness = (folder / 'harness.py').read_text()
    old, target = resolve_images(problem)
    report = {'problem': problem['id'], 'library': problem['library'],
              'api_change_id': problem.get('api_change_id'),
              'source_sha256': digest_text(source), 'harness_sha256': digest_text(harness),
              'metadata_sha256': digest_text((folder / 'problem.json').read_text()),
              'images': {'old': image_id(old), 'target': image_id(target)}, 'splits': {}}
    reference_source = (folder / 'reference.py').read_text() if check_reference else None
    if reference_source is not None:
        report['reference_sha256'] = digest_text(reference_source)
    for field in ('development_cases', 'held_out_cases'):
        cases = problem[field]
        original = run(old, source, cases, harness, timeout)
        broken = run(target, source, cases, harness, timeout)
        expected = problem.get('expected_error_contains')
        eligible = bool(cases) and original.ok and not broken.ok and broken.failure == 'runtime_error' and bool(expected) and expected in broken.traceback
        reference_check = None
        if reference_source is not None:
            repaired = run(target, reference_source, cases, harness, timeout)
            reference_check = verify(original, repaired, problem['comparison'])
            eligible = eligible and reference_check['behavioral_success']
        report['splits'][field] = {'case_count': len(cases), 'eligible': eligible,
                                   'reference_verification': reference_check,
                                   'old_failure': original.failure, 'target_failure': broken.failure,
                                   'target_traceback': broken.traceback}
    report['eligible'] = all(x['eligible'] for x in report['splits'].values())
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--suite', choices=['development', 'final', 'evaluation'], default='final')
    parser.add_argument('--benchmark', choices=['numpy', 'pandas', 'sklearn', 'all'], default='all')
    parser.add_argument('--output', required=True, help='Save JSON report to this path')
    parser.add_argument('--execution-timeout', type=int, default=30)
    parser.add_argument('--check-reference', action='store_true', help='Also compare a reference.py repair with old behavior')
    args = parser.parse_args()
    folders = discover_problems(ROOT, args.suite, args.benchmark)
    if not folders:
        print('No matching problems found', file=sys.stderr)
        return 1
    reports = []
    for folder in folders:
        try:
            report = audit(folder, args.execution_timeout, args.check_reference)
        except (OSError, ValueError, KeyError, TypeError) as error:
            report = {'problem': folder.name, 'eligible': False, 'error': str(error)}
        reports.append(report)
        print(folder.name, 'PASS' if report['eligible'] else 'FAIL', flush=True)
    ids = [r['problem'] for r in reports]
    duplicate_ids = sorted({x for x in ids if ids.count(x) > 1})
    result = {'suite': args.suite, 'benchmark': args.benchmark, 'reports': reports,
              'duplicate_problem_ids': duplicate_ids, 'eligible': not duplicate_ids and all(r['eligible'] for r in reports),
              'note': 'Checks old success and expected target error; optional reference comparisons are finite tests, not proof of equivalence.'}
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + '\n')
    print('Report:', output)
    return 0 if result['eligible'] else 1


if __name__ == '__main__':
    sys.exit(main())
