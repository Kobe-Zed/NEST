from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nest.dataset import load_case
from nest.diff_parser import export_selected_patch
from nest.models import ChangeKey
from nest.pipeline import NestPipeline


def _keys_from_prediction(path: Path, case) -> set[ChangeKey]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    wanted = set(payload.get("selected_change_keys", []))
    keys = set()
    for key in case.all_change_keys():
        if key.stable_id() in wanted:
            keys.add(key)
    return keys


def main() -> int:
    parser = argparse.ArgumentParser(description="Export a recovered patch from a NEST prediction.")
    parser.add_argument("--case", type=Path, required=True, help="Benchmark case directory.")
    parser.add_argument("--prediction", type=Path, help="prediction.json produced by run_nest.py.")
    parser.add_argument("--output", type=Path, required=True, help="Patch output path.")
    parser.add_argument(
        "--mode",
        choices=("agent", "static"),
        default="agent",
        help="Recovery mode used when --prediction is omitted.",
    )
    args = parser.parse_args()

    case = load_case(args.case)
    if args.prediction:
        selected_keys = _keys_from_prediction(args.prediction, case)
    else:
        selected_keys = NestPipeline(mode=args.mode).run_case(case).selected_change_keys
    patch_text = export_selected_patch(case.path, case.file_diffs, selected_keys)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(patch_text, encoding="utf-8")
    print(f"wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
