from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nest.dataset import discover_cases, load_case
from nest.metrics import evaluate_case, metrics_to_jsonable
from nest.pipeline import NestPipeline


def main() -> int:
    parser = argparse.ArgumentParser(description="Run NEST and evaluate against ground_truth.txt labels.")
    parser.add_argument("--dataset", type=Path, default=Path("dataset"), help="Dataset root.")
    parser.add_argument("--case", type=Path, help="Evaluate one case instead of discovering all cases.")
    parser.add_argument("--output", type=Path, default=Path("outputs/evaluation.json"), help="Metrics JSON path.")
    parser.add_argument(
        "--mode",
        choices=("agent", "static"),
        default="agent",
        help="Recovery mode. 'agent' is the paper-aligned default and uses a networked LLM Agent when configured.",
    )
    args = parser.parse_args()

    cases = [args.case] if args.case else discover_cases(args.dataset)
    if not cases:
        raise SystemExit("No cases found.")

    pipeline = NestPipeline(mode=args.mode)
    metrics = []
    for case_path in cases:
        case = load_case(case_path)
        result = pipeline.run_case(case)
        case_metrics = evaluate_case(case, result)
        metrics.append(case_metrics)
        print(
            f"{case.case_id}: P={case_metrics.precision:.3f} "
            f"R={case_metrics.recall:.3f} F1={case_metrics.f1:.3f}"
        )

    payload = metrics_to_jsonable(metrics)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2, ensure_ascii=True), encoding="utf-8")
    aggregate = payload["aggregate"]
    print(
        "aggregate: "
        f"P={aggregate['precision']:.3f} R={aggregate['recall']:.3f} "
        f"F1={aggregate['f1']:.3f} EBM={aggregate['exact_boundary_match']:.3f} "
        f"BPR={aggregate['bloated_patch']:.3f} FPR={aggregate['fragmented_patch']:.3f}"
    )
    print(f"wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
