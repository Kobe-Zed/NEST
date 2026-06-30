from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .diff_parser import iter_change_lines, parse_unified_diff
from .models import ChangeKey, FileDiff, GroundTruthEntry, normalize_path, normalize_text


@dataclass
class CaseData:
    case_id: str
    path: Path
    diff_path: Path
    full_diff_path: Path | None
    ground_truth_path: Path | None
    pre_dir: Path | None
    post_dir: Path | None
    file_diffs: list[FileDiff]
    ground_truth: dict[tuple[str, str, int, str], GroundTruthEntry]
    commit_context: str

    def all_change_keys(self) -> set[ChangeKey]:
        keys: set[ChangeKey] = set()
        for _, _, line in iter_change_lines(self.file_diffs):
            if line.change_key:
                keys.add(line.change_key)
        return keys


def _parse_ground_truth_line(line: str, current_is_security: bool) -> GroundTruthEntry | None:
    if not line.strip() or line.lstrip().startswith("#"):
        return None
    if not (line.startswith("A") or line.startswith("D")):
        return None
    first = line.rstrip("\n").split(",", 4)
    if len(first) < 5:
        return None
    change_id, file_path, line_no, sign, rest = first
    if "," in rest:
        text, patch_id = rest.rsplit(",", 1)
    else:
        text, patch_id = rest, ""
    try:
        line_int = int(line_no.strip())
    except ValueError:
        return None
    key = ChangeKey(
        file_path=normalize_path(file_path),
        sign=sign.strip(),
        line_no=line_int,
        text=text.strip(),
    )
    return GroundTruthEntry(
        change_id=change_id.strip(),
        key=key,
        patch_id=patch_id.strip(),
        is_security=current_is_security,
    )


def parse_ground_truth(path: Path) -> dict[tuple[str, str, int, str], GroundTruthEntry]:
    entries: dict[tuple[str, str, int, str], GroundTruthEntry] = {}
    if not path.exists():
        return entries

    current_is_security = False
    patch_security: dict[str, bool] = {}
    pending: list[GroundTruthEntry] = []

    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = raw_line.strip()
        if stripped.lower().startswith("patch"):
            current_is_security = "sec" in stripped.lower()
            patch_id = ""
            if ":" in stripped:
                left = stripped.split(":", 1)[0]
                parts = left.split()
                if len(parts) > 1:
                    patch_id = parts[1]
            if patch_id:
                patch_security[patch_id] = current_is_security
            continue
        entry = _parse_ground_truth_line(raw_line, current_is_security)
        if entry is None:
            continue
        pending.append(entry)

    for entry in pending:
        if entry.patch_id in patch_security:
            entry.is_security = patch_security[entry.patch_id]
        entries[entry.key.normalized()] = entry
    return entries


def _read_commit_context(case_path: Path, max_chars: int = 20000) -> str:
    parts: list[str] = []
    commits = case_path / "commits"
    if commits.exists():
        for path in sorted(commits.glob("*.txt"))[:20]:
            text = path.read_text(encoding="utf-8", errors="replace")
            parts.append(text[:max_chars])
    meta_path = case_path / "metadata.json"
    if meta_path.exists():
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8", errors="replace"))
            parts.append(json.dumps(data, ensure_ascii=True))
        except json.JSONDecodeError:
            parts.append(meta_path.read_text(encoding="utf-8", errors="replace")[:max_chars])
    return "\n\n".join(parts)[:max_chars]


def load_case(case_path: Path, prefer_clean: bool = True) -> CaseData:
    case_path = case_path.resolve()
    clean_diff = case_path / "diff_clean.txt"
    full_diff = case_path / "diff.txt"
    diff_path = clean_diff if prefer_clean and clean_diff.exists() else full_diff
    if not diff_path.exists():
        raise FileNotFoundError(f"No diff file found in {case_path}")
    gt_path = case_path / "ground_truth.txt"
    text = diff_path.read_text(encoding="utf-8", errors="replace")
    file_diffs = parse_unified_diff(text)
    ground_truth = parse_ground_truth(gt_path) if gt_path.exists() else {}

    return CaseData(
        case_id=case_path.name,
        path=case_path,
        diff_path=diff_path,
        full_diff_path=full_diff if full_diff.exists() else None,
        ground_truth_path=gt_path if gt_path.exists() else None,
        pre_dir=case_path / "a" if (case_path / "a").exists() else None,
        post_dir=case_path / "b" if (case_path / "b").exists() else None,
        file_diffs=file_diffs,
        ground_truth=ground_truth,
        commit_context=_read_commit_context(case_path),
    )


def discover_cases(root: Path) -> list[Path]:
    root = root.resolve()
    cases: list[Path] = []
    for path in [root, *root.rglob("*")]:
        if not path.is_dir():
            continue
        has_diff = (path / "diff_clean.txt").exists() or (path / "diff.txt").exists()
        if has_diff and (path / "ground_truth.txt").exists():
            cases.append(path)
    return sorted(cases)


def ground_truth_keys(case: CaseData) -> set[ChangeKey]:
    keys = set()
    diff_keys = {key.normalized(): key for key in case.all_change_keys()}
    for key_tuple, entry in case.ground_truth.items():
        if entry.is_security and key_tuple in diff_keys:
            keys.add(diff_keys[key_tuple])
    return keys


def match_ground_truth(case: CaseData, key: ChangeKey) -> GroundTruthEntry | None:
    entry = case.ground_truth.get(key.normalized())
    if entry is not None:
        return entry
    fallback = (
        normalize_path(key.file_path),
        key.sign,
        key.line_no,
        normalize_text(key.text),
    )
    return case.ground_truth.get(fallback)
