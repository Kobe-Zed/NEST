from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


def normalize_path(path: str) -> str:
    path = path.strip().replace("\\", "/")
    if path.startswith("a/") or path.startswith("b/"):
        path = path[2:]
    return path


def normalize_text(text: str) -> str:
    return " ".join(text.strip().split())


@dataclass(frozen=True)
class ChangeKey:
    file_path: str
    sign: str
    line_no: int
    text: str

    def normalized(self) -> tuple[str, str, int, str]:
        return (
            normalize_path(self.file_path),
            self.sign,
            int(self.line_no),
            normalize_text(self.text),
        )

    def stable_id(self) -> str:
        file_path, sign, line_no, text = self.normalized()
        return f"{file_path}:{line_no}:{sign}:{text}"


@dataclass
class DiffLine:
    index: int
    prefix: str
    content: str
    old_lineno: int | None
    new_lineno: int | None
    change_key: ChangeKey | None = None

    @property
    def is_change(self) -> bool:
        return self.prefix in {"+", "-"}


@dataclass
class Hunk:
    file_path: str
    old_start: int
    old_count: int
    new_start: int
    new_count: int
    section: str
    index: int
    lines: list[DiffLine] = field(default_factory=list)


@dataclass
class FileDiff:
    old_path: str
    new_path: str
    hunks: list[Hunk] = field(default_factory=list)

    @property
    def file_path(self) -> str:
        return normalize_path(self.new_path if self.new_path != "/dev/null" else self.old_path)


@dataclass
class GroundTruthEntry:
    change_id: str
    key: ChangeKey
    patch_id: str
    is_security: bool


@dataclass
class ChangeUnit:
    unit_id: str
    file_path: str
    hunk_index: int
    scope: str
    change_indices: list[int]
    change_keys: list[ChangeKey]
    changed_text: str
    kind: str
    old_start: int | None
    new_start: int | None
    symbols_defined: set[str] = field(default_factory=set)
    symbols_used: set[str] = field(default_factory=set)
    security_score: float = 0.0
    support_score: float = 0.0
    reasons: list[str] = field(default_factory=list)
    gold_security: bool = False


@dataclass(frozen=True)
class DependencyEdge:
    source: str
    target: str
    kind: str
    evidence: str


@dataclass
class DependencyGraph:
    node_ids: set[str]
    edges: list[DependencyEdge] = field(default_factory=list)

    def downstream(self, unit_id: str) -> set[str]:
        seen: set[str] = set()
        stack = [unit_id]
        adjacency: dict[str, list[str]] = {}
        for edge in self.edges:
            adjacency.setdefault(edge.source, []).append(edge.target)
        while stack:
            current = stack.pop()
            for nxt in adjacency.get(current, []):
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        return seen

    def upstream(self, unit_id: str) -> set[str]:
        seen: set[str] = set()
        stack = [unit_id]
        reverse: dict[str, list[str]] = {}
        for edge in self.edges:
            reverse.setdefault(edge.target, []).append(edge.source)
        while stack:
            current = stack.pop()
            for prev in reverse.get(current, []):
                if prev not in seen:
                    seen.add(prev)
                    stack.append(prev)
        return seen

    def direct_edges_to(self, unit_id: str) -> list[DependencyEdge]:
        return [edge for edge in self.edges if edge.target == unit_id]


@dataclass
class Specification:
    effect_keywords: set[str]
    effect_symbols: set[str]
    security_seed_units: set[str]
    structural_required_units: set[str]
    context_summary: str
    applicability_summary: str


@dataclass
class Judgment:
    unit_id: str
    removal_closure: set[str]
    security_preserved: bool
    applicability_preserved: bool
    executable_preserved: bool | None
    necessary: bool
    evidence: list[str]


@dataclass
class PipelineResult:
    case_id: str
    case_path: Path
    specification: Specification
    units: list[ChangeUnit]
    dependency_graph: DependencyGraph
    judgments: list[Judgment]
    selected_unit_ids: set[str]
    selected_change_keys: set[ChangeKey]

    def to_jsonable(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "case_path": str(self.case_path),
            "specification": {
                "effect_keywords": sorted(self.specification.effect_keywords),
                "effect_symbols": sorted(self.specification.effect_symbols),
                "security_seed_units": sorted(self.specification.security_seed_units),
                "structural_required_units": sorted(self.specification.structural_required_units),
                "context_summary": self.specification.context_summary,
                "applicability_summary": self.specification.applicability_summary,
            },
            "units": [
                {
                    **asdict(unit),
                    "symbols_defined": sorted(unit.symbols_defined),
                    "symbols_used": sorted(unit.symbols_used),
                    "change_keys": [key.stable_id() for key in unit.change_keys],
                }
                for unit in self.units
            ],
            "dependency_edges": [asdict(edge) for edge in self.dependency_graph.edges],
            "judgments": [
                {
                    **asdict(judgment),
                    "removal_closure": sorted(judgment.removal_closure),
                }
                for judgment in self.judgments
            ],
            "selected_unit_ids": sorted(self.selected_unit_ids),
            "selected_change_keys": sorted(key.stable_id() for key in self.selected_change_keys),
        }
