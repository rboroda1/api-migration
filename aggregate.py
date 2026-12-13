"""Summarize Phase 4 per-problem JSON records, including failures."""
import argparse
from collections import defaultdict
import json
from pathlib import Path


def summarize(records):
    groups = defaultdict(list)
    for record in records:
        if record.get("schema_version") == 2:
            groups[record["method"]].append(record)
    result = {}
    for method, rows in groups.items():
        successes = [r for r in rows if r.get("overall_behavioral_success")]
        result[method] = {"problems": len(rows),
            "first_attempt_execution_successes": sum(r.get("first_attempt_execution_success", False) for r in rows),
            "first_attempt_behavioral_successes": sum(r.get("first_attempt_behavioral_success", False) for r in rows),
            "overall_execution_successes": sum(r.get("overall_execution_success", False) for r in rows),
            "overall_behavioral_successes": len(successes),
            "held_out_successes": sum(r.get("held_out_success") is True for r in rows),
            "llm_calls": sum(r.get("llm_calls", 0) for r in rows),
            "total_seconds_all": sum(r.get("total_seconds", 0) for r in rows),
            "mean_seconds_all": sum(r.get("total_seconds", 0) for r in rows) / len(rows),
            "mean_seconds_successful": (sum(r.get("total_seconds", 0) for r in successes) / len(successes) if successes else None)}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('paths', nargs='+', help='Result JSON files or directories')
    args = parser.parse_args()
    paths = []
    for arg in args.paths:
        path = Path(arg)
        paths.extend(sorted(path.glob('*.json')) if path.is_dir() else [path])
    records = []
    for path in paths:
        try:
            record = json.loads(path.read_text())
            if isinstance(record, dict):
                records.append(record)
        except (OSError, ValueError):
            pass
    print(json.dumps(summarize(records), indent=2))


if __name__ == '__main__':
    main()
