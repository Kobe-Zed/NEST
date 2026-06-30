from __future__ import annotations

import unittest
from pathlib import Path

from nest.dataset import discover_cases, ground_truth_keys, load_case


ROOT = Path(__file__).resolve().parents[1]


class DatasetTests(unittest.TestCase):
    def test_discover_cases(self) -> None:
        cases = discover_cases(ROOT / "dataset")
        self.assertGreaterEqual(len(cases), 1)
        self.assertTrue(any(path.name == "pq" for path in cases))

    def test_load_case_and_ground_truth(self) -> None:
        case = load_case(ROOT / "dataset" / "openssl" / "pq")
        self.assertGreater(len(case.file_diffs), 0)
        self.assertGreater(len(case.all_change_keys()), 0)
        self.assertGreater(len(ground_truth_keys(case)), 0)


if __name__ == "__main__":
    unittest.main()
