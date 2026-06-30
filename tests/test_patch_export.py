from __future__ import annotations

import unittest
from pathlib import Path

from nest.dataset import load_case
from nest.diff_parser import export_selected_patch
from nest.pipeline import NestPipeline


ROOT = Path(__file__).resolve().parents[1]


class PatchExportTests(unittest.TestCase):
    def test_export_patch_text(self) -> None:
        case = load_case(ROOT / "dataset" / "openssl" / "pq")
        result = NestPipeline(mode="static").run_case(case)
        patch = export_selected_patch(case.path, case.file_diffs, result.selected_change_keys)
        self.assertIn("--- a/", patch)
        self.assertIn("+++ b/", patch)


if __name__ == "__main__":
    unittest.main()
