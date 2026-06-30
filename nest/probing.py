from __future__ import annotations

from .agent_client import AgentClient
from .models import ChangeUnit, DependencyGraph, Judgment, Specification


class ProbingAgent:
    """Algorithm 1: dependency-aware counterfactual probing."""

    def __init__(self, mode: str = "agent", agent_client: AgentClient | None = None) -> None:
        self.mode = mode
        self.agent_client = agent_client or AgentClient()

    def probe(
        self,
        units: list[ChangeUnit],
        graph: DependencyGraph,
        specification: Specification,
    ) -> list[Judgment]:
        by_id = {unit.unit_id: unit for unit in units}
        all_ids = set(by_id)
        seeds = set(specification.security_seed_units)
        if not seeds and units:
            seeds = {max(units, key=lambda unit: unit.security_score).unit_id}

        judgments: list[Judgment] = []
        for unit in units:
            closure = {unit.unit_id} | graph.downstream(unit.unit_id)
            remaining = all_ids - closure
            static_judgment = self._static_judgment(
                unit=unit,
                closure=closure,
                remaining=remaining,
                graph=graph,
                specification=specification,
                seeds=seeds,
            )
            if self.mode == "agent":
                agent_judgment = self._agent_judgment(unit, closure, specification, static_judgment)
                judgments.append(agent_judgment or static_judgment)
            else:
                judgments.append(static_judgment)
        return judgments

    def _static_judgment(
        self,
        unit: ChangeUnit,
        closure: set[str],
        remaining: set[str],
        graph: DependencyGraph,
        specification: Specification,
        seeds: set[str],
    ) -> Judgment:
        evidence: list[str] = []

        removed_seeds = seeds & closure
        security_preserved = not removed_seeds
        if removed_seeds:
            evidence.append("counterfactual removes security-effect unit(s): " + ", ".join(sorted(removed_seeds)))
        elif not (seeds & remaining):
            security_preserved = False
            evidence.append("no security-effect unit remains after removal")
        else:
            evidence.append("security-effect seed remains reachable")

        applicability_preserved = True
        removed_structural = specification.structural_required_units & closure
        if removed_structural and seeds & remaining:
            applicability_preserved = False
            evidence.append("counterfactual removes structural support: " + ", ".join(sorted(removed_structural)))

        dangling = self._dangling_dependencies(remaining, closure, graph)
        if dangling:
            applicability_preserved = False
            evidence.append("dangling dependency after removal: " + "; ".join(dangling[:5]))

        necessary = (not security_preserved) or (not applicability_preserved)
        return Judgment(
            unit_id=unit.unit_id,
            removal_closure=closure,
            security_preserved=security_preserved,
            applicability_preserved=applicability_preserved,
            executable_preserved=None,
            necessary=necessary,
            evidence=evidence,
        )

    def _agent_judgment(
        self,
        unit: ChangeUnit,
        closure: set[str],
        specification: Specification,
        fallback: Judgment,
    ) -> Judgment | None:
        if not self.agent_client.available:
            return None
        system_prompt = (
            "You are the NEST Probing Agent from the paper. "
            "Judge whether removing a change unit together with its downstream closure "
            "breaks the security effect Se or applicability Sa. Return only JSON."
        )
        user_prompt = f"""
Specification Se:
{specification.context_summary}

Specification Sa:
{specification.applicability_summary}

Target unit:
id={unit.unit_id}
file={unit.file_path}
kind={unit.kind}
scope={unit.scope}
text:
{unit.changed_text[:3000]}

Removal closure:
{", ".join(sorted(closure))}

Return JSON with:
- security_preserved: boolean
- applicability_preserved: boolean
- necessary: boolean
- evidence: array of short strings
"""
        payload = self.agent_client.complete_json(system_prompt, user_prompt)
        if payload is None:
            return None
        security_preserved = self._bool_or(payload.get("security_preserved"), fallback.security_preserved)
        applicability_preserved = self._bool_or(payload.get("applicability_preserved"), fallback.applicability_preserved)
        necessary = self._bool_or(
            payload.get("necessary"),
            (not security_preserved) or (not applicability_preserved),
        )
        raw_evidence = payload.get("evidence")
        evidence = [str(item) for item in raw_evidence if str(item).strip()] if isinstance(raw_evidence, list) else []
        if not evidence:
            evidence = fallback.evidence
        return Judgment(
            unit_id=unit.unit_id,
            removal_closure=closure,
            security_preserved=security_preserved,
            applicability_preserved=applicability_preserved,
            executable_preserved=None,
            necessary=necessary,
            evidence=evidence,
        )

    @staticmethod
    def _bool_or(value, fallback: bool) -> bool:
        return value if isinstance(value, bool) else fallback

    @staticmethod
    def _dangling_dependencies(
        remaining: set[str],
        removed: set[str],
        graph: DependencyGraph,
    ) -> list[str]:
        dangling: list[str] = []
        for edge in graph.edges:
            if edge.source in removed and edge.target in remaining and edge.kind in {"symbol", "declaration"}:
                dangling.append(f"{edge.target} needs {edge.source} ({edge.kind}:{edge.evidence})")
        return dangling
