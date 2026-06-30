from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nest.dataset import discover_cases, load_case
from nest.diff_parser import export_selected_patch
from nest.pipeline import NestPipeline


def write_case_outputs(case_path: Path, output_dir: Path, pipeline: NestPipeline) -> None:
    case = load_case(case_path)
    result = pipeline.run_case(case)
    case_out = output_dir / result.case_id
    case_out.mkdir(parents=True, exist_ok=True)

    (case_out / "prediction.json").write_text(
        json.dumps(result.to_jsonable(), indent=2, ensure_ascii=True),
        encoding="utf-8",
    )
    patch_text = export_selected_patch(case.path, case.file_diffs, result.selected_change_keys)
    (case_out / "recovered.patch").write_text(patch_text, encoding="utf-8")
    report = [
        f"case: {result.case_id}",
        f"units: {len(result.units)}",
        f"selected_units: {len(result.selected_unit_ids)}",
        f"selected_changes: {len(result.selected_change_keys)}",
        "selected_unit_ids: " + ", ".join(sorted(result.selected_unit_ids)),
        "",
        "specification:",
        result.specification.context_summary,
        result.specification.applicability_summary,
    ]
    (case_out / "report.txt").write_text("\n".join(report) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the NEST security patch recovery pipeline.")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--case", type=Path, help="Path to one benchmark case directory.")
    target.add_argument("--dataset", type=Path, help="Path to a dataset root; all cases are discovered recursively.")
    parser.add_argument("--output", type=Path, default=Path("outputs/nest"), help="Output directory.")
    parser.add_argument(
        "--mode",
        choices=("agent", "static"),
        default="agent",
        help="Recovery mode. 'agent' is the paper-aligned default and uses a networked LLM Agent when configured.",
    )
    args = parser.parse_args()

    pipeline = NestPipeline(mode=args.mode)
    args.output.mkdir(parents=True, exist_ok=True)
    cases = [args.case] if args.case else discover_cases(args.dataset)
    if not cases:
        raise SystemExit("No cases found.")
    for case_path in cases:
        write_case_outputs(case_path, args.output, pipeline)
        print(f"wrote {case_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
