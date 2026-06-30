from __future__ import annotations

import unittest
from pathlib import Path

from nest.dataset import load_case
from nest.metrics import evaluate_case
from nest.pipeline import NestPipeline


ROOT = Path(__file__).resolve().parents[1]


class MetricsTests(unittest.TestCase):
    def test_pipeline_evaluates_case(self) -> None:
        case = load_case(ROOT / "dataset" / "openssl" / "pq")
        result = NestPipeline(mode="static").run_case(case)
        metrics = evaluate_case(case, result)
        self.assertGreaterEqual(metrics.precision, 0.0)
        self.assertGreaterEqual(metrics.recall, 0.0)
        self.assertGreaterEqual(metrics.f1, 0.0)
        self.assertGreater(len(result.units), 0)
        self.assertGreater(len(result.selected_unit_ids), 0)


if __name__ == "__main__":
    unittest.main()
