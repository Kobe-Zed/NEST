from __future__ import annotations

from .models import ChangeUnit, DependencyGraph, Judgment, Specification


class SynthesisAgent:
    """Refine per-unit judgments into a deployable patch boundary."""

    def synthesize(
        self,
        units: list[ChangeUnit],
        graph: DependencyGraph,
        specification: Specification,
        judgments: list[Judgment],
    ) -> set[str]:
        by_id = {unit.unit_id: unit for unit in units}
        selected = {judgment.unit_id for judgment in judgments if judgment.necessary}

        if not selected:
            selected = set(specification.security_seed_units)
        if not selected and units:
            selected = {max(units, key=lambda unit: unit.security_score).unit_id}

        selected |= self._interaction_units(selected, units, graph, specification)
        selected |= self._dependency_support(selected, units, graph)
        selected = self._minimize(selected, by_id, graph, specification)
        return selected

    def _interaction_units(
        self,
        selected: set[str],
        units: list[ChangeUnit],
        graph: DependencyGraph,
        specification: Specification,
    ) -> set[str]:
        by_id = {unit.unit_id: unit for unit in units}
        additions: set[str] = set()
        selected_symbols = set(specification.effect_symbols)
        for unit_id in selected:
            unit = by_id[unit_id]
            selected_symbols |= unit.symbols_used | unit.symbols_defined

        for unit in units:
            if unit.unit_id in selected:
                continue
            symbol_overlap = selected_symbols & (unit.symbols_used | unit.symbols_defined)
            interacts = bool(symbol_overlap) or any(
                edge.source in selected and edge.target == unit.unit_id and edge.kind in {"same-hunk", "shared-symbol"}
                for edge in graph.edges
            )
            if interacts and unit.kind not in {"doc", "test", "build"} and (unit.support_score >= 1.0 or unit.security_score >= 3.0):
                additions.add(unit.unit_id)
        return additions

    def _dependency_support(
        self,
        selected: set[str],
        units: list[ChangeUnit],
        graph: DependencyGraph,
    ) -> set[str]:
        by_id = {unit.unit_id: unit for unit in units}
        additions: set[str] = set()
        worklist = list(selected)
        while worklist:
            unit_id = worklist.pop()
            for support_id in graph.upstream(unit_id):
                if support_id in selected or support_id in additions:
                    continue
                support = by_id[support_id]
                if support.kind in {"doc", "test", "build"}:
                    continue
                if support.support_score >= 1.0 or support.security_score >= 3.0:
                    additions.add(support_id)
                    worklist.append(support_id)
        return additions

    @staticmethod
    def _minimize(
        selected: set[str],
        by_id: dict[str, ChangeUnit],
        graph: DependencyGraph,
        specification: Specification,
    ) -> set[str]:
        minimized = set(selected)
        for unit_id in list(selected):
            unit = by_id[unit_id]
            if unit_id in specification.security_seed_units:
                continue
            if unit.kind in {"doc", "test", "build"}:
                minimized.discard(unit_id)
                continue
            if unit.security_score < 2.0 and unit.support_score < 1.0:
                has_selected_dependent = any(
                    edge.source == unit_id and edge.target in minimized and edge.kind in {"symbol", "declaration"}
                    for edge in graph.edges
                )
                if not has_selected_dependent:
                    minimized.discard(unit_id)
        return minimized
