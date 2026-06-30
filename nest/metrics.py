from __future__ import annotations

from dataclasses import dataclass, asdict

from .dataset import CaseData, ground_truth_keys
from .models import ChangeKey, PipelineResult


@dataclass
class CaseMetrics:
    case_id: str
    precision: float
    recall: float
    f1: float
    exact_boundary_match: float
    bloated_patch: float
    fragmented_patch: float
    predicted: int
    gold: int
    true_positive: int


def _score_sets(predicted: set[ChangeKey], gold: set[ChangeKey]) -> tuple[float, float, float, int]:
    tp = len({key.normalized() for key in predicted} & {key.normalized() for key in gold})
    precision = tp / len(predicted) if predicted else (1.0 if not gold else 0.0)
    recall = tp / len(gold) if gold else (1.0 if not predicted else 0.0)
    f1 = 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)
    return precision, recall, f1, tp


def evaluate_case(case: CaseData, result: PipelineResult) -> CaseMetrics:
    gold = ground_truth_keys(case)
    predicted = result.selected_change_keys
    precision, recall, f1, tp = _score_sets(predicted, gold)
    predicted_norm = {key.normalized() for key in predicted}
    gold_norm = {key.normalized() for key in gold}
    return CaseMetrics(
        case_id=case.case_id,
        precision=precision,
        recall=recall,
        f1=f1,
        exact_boundary_match=1.0 if predicted_norm == gold_norm else 0.0,
        bloated_patch=1.0 if predicted_norm - gold_norm else 0.0,
        fragmented_patch=1.0 if gold_norm - predicted_norm else 0.0,
        predicted=len(predicted),
        gold=len(gold),
        true_positive=tp,
    )


def aggregate_metrics(cases: list[CaseMetrics]) -> dict:
    if not cases:
        return {"cases": 0}
    keys = ["precision", "recall", "f1", "exact_boundary_match", "bloated_patch", "fragmented_patch"]
    aggregate = {"cases": len(cases)}
    for key in keys:
        aggregate[key] = sum(getattr(case, key) for case in cases) / len(cases)
    aggregate["predicted"] = sum(case.predicted for case in cases)
    aggregate["gold"] = sum(case.gold for case in cases)
    aggregate["true_positive"] = sum(case.true_positive for case in cases)
    return aggregate


def metrics_to_jsonable(cases: list[CaseMetrics]) -> dict:
    return {
        "aggregate": aggregate_metrics(cases),
        "cases": [asdict(case) for case in cases],
    }
