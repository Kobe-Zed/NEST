from __future__ import annotations

import difflib
import re
from pathlib import Path

from .models import ChangeKey, DiffLine, FileDiff, Hunk, normalize_path


DIFF_RE = re.compile(r"^diff --git (.+?) (.+)$")
HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@\s?(.*)$")


def _strip_git_path(path: str) -> str:
    path = path.strip()
    if path == "/dev/null":
        return path
    return normalize_path(path)


def parse_unified_diff(text: str) -> list[FileDiff]:
    files: list[FileDiff] = []
    current_file: FileDiff | None = None
    current_hunk: Hunk | None = None
    old_lineno = 0
    new_lineno = 0
    change_index = 0
    hunk_index = 0

    for raw_line in text.splitlines():
        diff_match = DIFF_RE.match(raw_line)
        if diff_match:
            old_path = _strip_git_path(diff_match.group(1))
            new_path = _strip_git_path(diff_match.group(2))
            current_file = FileDiff(old_path=old_path, new_path=new_path)
            files.append(current_file)
            current_hunk = None
            continue

        if current_file is None:
            continue

        if raw_line.startswith("--- "):
            current_file.old_path = _strip_git_path(raw_line[4:])
            continue
        if raw_line.startswith("+++ "):
            current_file.new_path = _strip_git_path(raw_line[4:])
            continue

        hunk_match = HUNK_RE.match(raw_line)
        if hunk_match:
            old_start = int(hunk_match.group(1))
            old_count = int(hunk_match.group(2) or "1")
            new_start = int(hunk_match.group(3))
            new_count = int(hunk_match.group(4) or "1")
            section = hunk_match.group(5).strip()
            hunk_index += 1
            current_hunk = Hunk(
                file_path=current_file.file_path,
                old_start=old_start,
                old_count=old_count,
                new_start=new_start,
                new_count=new_count,
                section=section,
                index=hunk_index,
            )
            current_file.hunks.append(current_hunk)
            old_lineno = old_start
            new_lineno = new_start
            continue

        if current_hunk is None:
            continue
        if raw_line.startswith("\\ No newline"):
            continue

        prefix = raw_line[:1] if raw_line else " "
        if prefix not in {" ", "+", "-"}:
            prefix = " "
            content = raw_line
        else:
            content = raw_line[1:]

        line_old = old_lineno if prefix in {" ", "-"} else None
        line_new = new_lineno if prefix in {" ", "+"} else None
        change_key = None
        if prefix == "-":
            change_index += 1
            change_key = ChangeKey(current_file.file_path, "-", old_lineno, content)
        elif prefix == "+":
            change_index += 1
            change_key = ChangeKey(current_file.file_path, "+", new_lineno, content)

        diff_line = DiffLine(
            index=change_index if change_key else -1,
            prefix=prefix,
            content=content,
            old_lineno=line_old,
            new_lineno=line_new,
            change_key=change_key,
        )
        current_hunk.lines.append(diff_line)

        if prefix in {" ", "-"}:
            old_lineno += 1
        if prefix in {" ", "+"}:
            new_lineno += 1

    return files


def iter_change_lines(files: list[FileDiff]):
    for file_diff in files:
        for hunk in file_diff.hunks:
            for line in hunk.lines:
                if line.change_key is not None:
                    yield file_diff, hunk, line


def build_selected_files(
    case_path: Path,
    files: list[FileDiff],
    selected_keys: set[ChangeKey],
) -> dict[str, list[str]]:
    selected_norm = {key.normalized() for key in selected_keys}
    outputs: dict[str, list[str]] = {}
    pre_root = case_path / "a"

    for file_diff in files:
        rel_path = file_diff.file_path
        source_path = pre_root / rel_path
        if not source_path.exists():
            continue
        original = source_path.read_text(encoding="utf-8", errors="replace").splitlines()
        result: list[str] = []
        cursor = 1

        for hunk in file_diff.hunks:
            while cursor < hunk.old_start and cursor <= len(original):
                result.append(original[cursor - 1])
                cursor += 1
            for line in hunk.lines:
                if line.prefix == " ":
                    if cursor <= len(original):
                        result.append(original[cursor - 1])
                    else:
                        result.append(line.content)
                    cursor += 1
                    continue
                if line.prefix == "-":
                    selected = line.change_key is not None and line.change_key.normalized() in selected_norm
                    if not selected and cursor <= len(original):
                        result.append(original[cursor - 1])
                    cursor += 1
                    continue
                if line.prefix == "+":
                    selected = line.change_key is not None and line.change_key.normalized() in selected_norm
                    if selected:
                        result.append(line.content)

        while cursor <= len(original):
            result.append(original[cursor - 1])
            cursor += 1
        outputs[rel_path] = result

    return outputs


def export_selected_patch(case_path: Path, files: list[FileDiff], selected_keys: set[ChangeKey]) -> str:
    selected_norm = {key.normalized() for key in selected_keys}
    chunks: list[str] = []
    for file_diff in files:
        selected_hunks = []
        for hunk in file_diff.hunks:
            has_selected_change = any(
                line.change_key is not None and line.change_key.normalized() in selected_norm
                for line in hunk.lines
            )
            if has_selected_change:
                selected_hunks.append(hunk)
        if not selected_hunks:
            continue
        rel_path = file_diff.file_path
        chunks.append(f"--- a/{rel_path}")
        chunks.append(f"+++ b/{rel_path}")
        for hunk in selected_hunks:
            old_count = f",{hunk.old_count}" if hunk.old_count != 1 else ""
            new_count = f",{hunk.new_count}" if hunk.new_count != 1 else ""
            suffix = f" {hunk.section}" if hunk.section else ""
            chunks.append(f"@@ -{hunk.old_start}{old_count} +{hunk.new_start}{new_count} @@{suffix}")
            for line in hunk.lines:
                chunks.append(f"{line.prefix}{line.content}")
    return "\n".join(chunks) + ("\n" if chunks else "")
