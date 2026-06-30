from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nest.dataset import discover_cases, ground_truth_keys, load_case
from nest.diff_parser import iter_change_lines


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize local NEST benchmark cases.")
    parser.add_argument("--dataset", type=Path, default=Path("dataset"))
    args = parser.parse_args()

    cases = discover_cases(args.dataset)
    total_changes = 0
    total_security = 0
    for path in cases:
        case = load_case(path)
        changes = sum(1 for _ in iter_change_lines(case.file_diffs))
        security = len(ground_truth_keys(case))
        total_changes += changes
        total_security += security
        print(f"{path}: changes={changes} security_changes={security}")
    print(f"total_cases={len(cases)} changes={total_changes} security_changes={total_security}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
