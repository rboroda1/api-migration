"""Create a local experiment manifest after successful reserved-suite audit."""
import argparse
import json
from pathlib import Path
from protocol_lock import capture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit', default='results/reserved-eligibility.json')
    parser.add_argument('--output', default='protocol/frozen-v1.json')
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists():
        parser.error('Refusing to overwrite an existing protocol manifest')
    manifest = capture(args.audit)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n')
    print('Frozen protocol:', output)
    print('Model digest:', manifest['model']['digest'])
    print('Images:', len(manifest['images']), 'Files:', len(manifest['files']))


if __name__ == '__main__':
    main()
