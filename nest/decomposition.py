from __future__ import annotations

from .dataset import CaseData, match_ground_truth
from .heuristics import (
    classify_path,
    extract_defined_symbols,
    extract_used_symbols,
    score_security,
    score_support,
    tokenize,
)
from .models import ChangeKey, ChangeUnit


class DecompositionAgent:
    """Construct semantic-ish change units from unified diff hunks."""

    def decompose(self, case: CaseData) -> list[ChangeUnit]:
        context_tokens = tokenize(case.commit_context)
        units: list[ChangeUnit] = []
        next_id = 1

        for file_diff in case.file_diffs:
            for hunk in file_diff.hunks:
                groups: list[list] = []
                current: list = []
                for line in hunk.lines:
                    if line.change_key is None:
                        if current:
                            groups.append(current)
                            current = []
                        continue
                    current.append(line)
                if current:
                    groups.append(current)

                for group in groups:
                    change_keys = [line.change_key for line in group if line.change_key is not None]
                    if not change_keys:
                        continue
                    changed_text = "\n".join(f"{line.prefix}{line.content}" for line in group)
                    file_kind = classify_path(file_diff.file_path)
                    sec_score, sec_reasons = score_security(changed_text, file_kind, context_tokens)
                    sup_score, sup_reasons = score_support(changed_text, file_kind)
                    unit = ChangeUnit(
                        unit_id=f"U{next_id:04d}",
                        file_path=file_diff.file_path,
                        hunk_index=hunk.index,
                        scope=hunk.section,
                        change_indices=[line.index for line in group],
                        change_keys=change_keys,
                        changed_text=changed_text,
                        kind=file_kind,
                        old_start=group[0].old_lineno,
                        new_start=group[0].new_lineno,
                        symbols_defined=extract_defined_symbols(changed_text),
                        symbols_used=extract_used_symbols(changed_text),
                        security_score=sec_score,
                        support_score=sup_score,
                        reasons=sec_reasons + sup_reasons,
                        gold_security=any(self._is_gold_security(case, key) for key in change_keys),
                    )
                    units.append(unit)
                    next_id += 1

        return units

    @staticmethod
    def _is_gold_security(case: CaseData, key: ChangeKey) -> bool:
        entry = match_ground_truth(case, key)
        return bool(entry and entry.is_security)
