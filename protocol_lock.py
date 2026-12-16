"""Capture and check a specific local evaluation protocol; no model calls."""
from datetime import datetime, timezone
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

from provenance import image_id, machine, model_id

ROOT = Path(__file__).resolve().parent
CODE = ('experiment.py', 'executor.py', 'llm.py', 'metrics.py', 'verifier.py',
        'provenance.py', 'protocol_lock.py', 'freeze_protocol.py', 'benchmark_audit.py', 'aggregate.py')
CONFIG = {'suite': 'evaluation', 'benchmark': 'all', 'method': 'all',
          'model': 'qwen2.5-coder:7b', 'host': 'http://127.0.0.1:11434',
          'temperature': 0.0, 'seed': 42, 'max_attempts': 3,
          'llm_timeout': 600, 'execution_timeout': 30, 'warmup': True,
          'capture_environment': True, 'old_image': None, 'target_image': None}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tracked_files(root=ROOT):
    paths = [root / name for name in CODE]
    for directory in ('methods', 'symbolic', 'harnesses', 'environments', 'benchmark/evaluation'):
        paths.extend(p for p in (root / directory).rglob('*')
                     if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc')
    return {str(p.relative_to(root)): sha(p) for p in sorted(paths)}


def packages(image):
    script = ('import importlib.metadata as m,json,platform; '
              'print(json.dumps({"python":platform.python_version(),'
              '"packages":{x.metadata["Name"]:x.version for x in m.distributions()}}))')
    p = subprocess.run(['docker', 'run', '--rm', '--network', 'none', '--entrypoint', 'python',
                        image, '-I', '-c', script], capture_output=True, text=True,
                       check=True, timeout=30)
    return json.loads(p.stdout)


def capture(audit_path, root=ROOT):
    audit = json.loads(Path(audit_path).read_text())
    problems = sorted((root / 'benchmark/evaluation').glob('*/*/problem.json'))
    if len(problems) != 30 or not audit.get('eligible') or len(audit.get('reports', [])) != 30:
        raise ValueError('Expected 30 eligible reserved problems and a passing audit')
    reports = {item['problem']: item for item in audit['reports']}
    if len(reports) != 30 or audit.get('suite') != 'evaluation' or audit.get('benchmark') != 'all':
        raise ValueError('Audit must cover every reserved problem exactly once')
    tags = set()
    library_counts = Counter()
    seen_ids = set()
    for path in problems:
        p = json.loads(path.read_text())
        library_counts[p['library']] += 1
        if p['id'] in seen_ids:
            raise ValueError('Duplicate problem ID: ' + p['id'])
        seen_ids.add(p['id'])
        report = reports.get(p['id'])
        if not report or not report.get('eligible'):
            raise ValueError('Missing or failed audit: ' + p['id'])
        for filename, field in (('source.py', 'source_sha256'), ('harness.py', 'harness_sha256'),
                                ('problem.json', 'metadata_sha256'), ('reference.py', 'reference_sha256')):
            if report.get(field) != sha(path.parent / filename):
                raise ValueError('Audit input changed or reference was not checked: ' + p['id'] + '/' + filename)
        if set(report.get('splits', {})) != {'development_cases', 'held_out_cases'}:
            raise ValueError('Audit must check both input splits: ' + p['id'])
        if any(not part.get('eligible') or not (part.get('reference_verification') or {}).get('behavioral_success') for part in report['splits'].values()):
            raise ValueError('Reference validation missing: ' + p['id'])
        tags.update((p['old_image'], p['target_image']))
    if library_counts != Counter({'numpy': 10, 'pandas': 10, 'scikit-learn': 10}) or seen_ids != set(reports):
        raise ValueError('Evaluation requires ten unique problems per library matching the audit')
    model = model_id(CONFIG['host'], CONFIG['model'])
    if not model.get('digest'):
        raise ValueError('Could not resolve local Ollama model digest: ' + str(model.get('error')))
    images = {}
    for tag in sorted(tags):
        info = image_id(tag)
        if not info['id']:
            raise ValueError('Cannot inspect image: ' + tag)
        images[tag] = {'id': info['id'], 'runtime': packages(info['id'])}
    for path in problems:
        p = json.loads(path.read_text()); r = reports[p['id']]
        for key, tag in (('old', p['old_image']), ('target', p['target_image'])):
            if r['images'][key]['id'] != images[tag]['id']:
                raise ValueError('Image changed since eligibility audit: ' + tag)
    return {'format_version': 1, 'created_utc': datetime.now(timezone.utc).isoformat(),
            'config': dict(CONFIG), 'model': model, 'images': images, 'machine': machine(),
            'files': tracked_files(root), 'eligibility_audit_sha256': sha(Path(audit_path)),
            'protocol_notes': ['One shared warm-up call', 'Deterministic per-problem method rotation',
             'Each retry restarts from original source and traceback with previous feedback',
             'No API documentation or held-out inputs are given to the model',
             'Finite tests do not prove equivalence',
             'Model digest checked before and after method execution; no atomic model pin in Ollama',
             'Docker images executed by local immutable image ID; retain or export images for reuse']}


def verify_files(lock, root=ROOT):
    actual = tracked_files(root)
    expected = lock.get('files', {})
    changed = sorted(k for k in actual.keys() | expected.keys() if actual.get(k) != expected.get(k))
    if changed:
        raise ValueError('Frozen files changed: ' + ', '.join(changed[:10]))


def verify_model(lock):
    config = lock['config']
    current = model_id(config['host'], config['model'])
    if current.get('digest') != lock['model']['digest'] or not current.get('digest'):
        raise ValueError('Ollama model digest differs from frozen protocol or cannot be read')


def validate_args(lock, args):
    for key, value in lock['config'].items():
        if getattr(args, key, None) != value:
            raise ValueError(f'Frozen protocol requires --{key.replace("_", "-")}={value!r}')
    if args.problem is not None:
        raise ValueError('Frozen run must include the entire reserved suite')
