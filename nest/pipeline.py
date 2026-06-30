from __future__ import annotations

from pathlib import Path

from .agent_client import AgentClient
from .dataset import CaseData, load_case
from .decomposition import DecompositionAgent
from .dependency import DependencyAgent
from .models import ChangeKey, PipelineResult
from .probing import ProbingAgent
from .specification import SpecificationAgent
from .synthesis import SynthesisAgent


class NestPipeline:
    """Four-stage NEST implementation matching the paper pipeline."""

    def __init__(
        self,
        decomposition: DecompositionAgent | None = None,
        specification: SpecificationAgent | None = None,
        dependency: DependencyAgent | None = None,
        probing: ProbingAgent | None = None,
        synthesis: SynthesisAgent | None = None,
        mode: str = "agent",
        agent_client: AgentClient | None = None,
    ) -> None:
        if mode not in {"agent", "static"}:
            raise ValueError("mode must be 'agent' or 'static'")
        shared_agent_client = agent_client or AgentClient()
        self.mode = mode
        self.decomposition = decomposition or DecompositionAgent()
        self.specification = specification or SpecificationAgent(mode=mode, agent_client=shared_agent_client)
        self.dependency = dependency or DependencyAgent()
        self.probing = probing or ProbingAgent(mode=mode, agent_client=shared_agent_client)
        self.synthesis = synthesis or SynthesisAgent()

    def run_case(self, case_or_path: CaseData | Path | str) -> PipelineResult:
        case = load_case(Path(case_or_path)) if not isinstance(case_or_path, CaseData) else case_or_path
        units = self.decomposition.decompose(case)
        specification = self.specification.build(case, units)
        graph = self.dependency.build(units)
        judgments = self.probing.probe(units, graph, specification)
        selected_unit_ids = self.synthesis.synthesize(units, graph, specification, judgments)
        selected_change_keys = self._selected_change_keys(units, selected_unit_ids)
        return PipelineResult(
            case_id=case.case_id,
            case_path=case.path,
            specification=specification,
            units=units,
            dependency_graph=graph,
            judgments=judgments,
            selected_unit_ids=selected_unit_ids,
            selected_change_keys=selected_change_keys,
        )

    @staticmethod
    def _selected_change_keys(units: list, selected_unit_ids: set[str]) -> set[ChangeKey]:
        keys: set[ChangeKey] = set()
        for unit in units:
            if unit.unit_id in selected_unit_ids:
                keys.update(unit.change_keys)
        return keys
