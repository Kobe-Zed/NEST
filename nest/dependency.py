from __future__ import annotations

from itertools import combinations

from .models import ChangeUnit, DependencyEdge, DependencyGraph


class DependencyAgent:
    """Build the typed dependency graph G used by counterfactual removal."""

    def build(self, units: list[ChangeUnit]) -> DependencyGraph:
        graph = DependencyGraph(node_ids={unit.unit_id for unit in units})
        by_id = {unit.unit_id: unit for unit in units}
        edges: set[tuple[str, str, str, str]] = set()

        for left, right in combinations(units, 2):
            if left.unit_id == right.unit_id:
                continue
            if left.file_path == right.file_path and left.hunk_index == right.hunk_index:
                self._add_bidirectional(edges, left, right, "same-hunk", "changes share a diff hunk")
            elif left.file_path == right.file_path and self._nearby(left, right, limit=8):
                self._add_ordered(edges, left, right, "locality", "nearby changes in same file")

            left_to_right = left.symbols_defined & right.symbols_used
            if left_to_right:
                self._add(edges, left.unit_id, right.unit_id, "symbol", ",".join(sorted(left_to_right)[:5]))
            right_to_left = right.symbols_defined & left.symbols_used
            if right_to_left:
                self._add(edges, right.unit_id, left.unit_id, "symbol", ",".join(sorted(right_to_left)[:5]))

            shared_symbols = (left.symbols_used | left.symbols_defined) & (right.symbols_used | right.symbols_defined)
            if shared_symbols and left.file_path == right.file_path:
                self._add_bidirectional(
                    edges,
                    left,
                    right,
                    "shared-symbol",
                    ",".join(sorted(shared_symbols)[:5]),
                )

        graph.edges = [
            DependencyEdge(source=source, target=target, kind=kind, evidence=evidence)
            for source, target, kind, evidence in sorted(edges)
            if source in by_id and target in by_id and source != target
        ]
        return graph

    @staticmethod
    def _nearby(left: ChangeUnit, right: ChangeUnit, limit: int) -> bool:
        left_line = left.new_start or left.old_start or 0
        right_line = right.new_start or right.old_start or 0
        return abs(left_line - right_line) <= limit

    @staticmethod
    def _add(edges: set[tuple[str, str, str, str]], source: str, target: str, kind: str, evidence: str) -> None:
        if source != target:
            edges.add((source, target, kind, evidence))

    def _add_bidirectional(
        self,
        edges: set[tuple[str, str, str, str]],
        left: ChangeUnit,
        right: ChangeUnit,
        kind: str,
        evidence: str,
    ) -> None:
        self._add(edges, left.unit_id, right.unit_id, kind, evidence)
        self._add(edges, right.unit_id, left.unit_id, kind, evidence)

    def _add_ordered(
        self,
        edges: set[tuple[str, str, str, str]],
        left: ChangeUnit,
        right: ChangeUnit,
        kind: str,
        evidence: str,
    ) -> None:
        left_line = left.new_start or left.old_start or 0
        right_line = right.new_start or right.old_start or 0
        if left_line <= right_line:
            self._add(edges, left.unit_id, right.unit_id, kind, evidence)
        else:
            self._add(edges, right.unit_id, left.unit_id, kind, evidence)
