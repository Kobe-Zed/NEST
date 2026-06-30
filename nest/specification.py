from __future__ import annotations

from .agent_client import AgentClient
from .dataset import CaseData
from .heuristics import SECURITY_TERMS, tokenize
from .models import ChangeUnit, Specification


class SpecificationAgent:
    """Construct Se and Sa with the paper's Agent mode, falling back to static checks."""

    def __init__(self, mode: str = "agent", agent_client: AgentClient | None = None) -> None:
        self.mode = mode
        self.agent_client = agent_client or AgentClient()

    def build(self, case: CaseData, units: list[ChangeUnit]) -> Specification:
        static_spec = self._build_static(case, units)
        if self.mode == "agent":
            agent_spec = self._build_with_agent(case, units, static_spec)
            if agent_spec is not None:
                return agent_spec
        return static_spec

    def _build_static(self, case: CaseData, units: list[ChangeUnit]) -> Specification:
        context_tokens = tokenize(case.commit_context)
        effect_keywords = (context_tokens & SECURITY_TERMS) or self._keywords_from_units(units)
        scored_units = sorted(units, key=lambda unit: unit.security_score, reverse=True)
        threshold = self._seed_threshold(scored_units)
        seeds = {
            unit.unit_id
            for unit in scored_units
            if unit.security_score >= threshold and unit.kind not in {"doc", "test", "build"}
        }
        if not seeds and scored_units:
            seeds = {scored_units[0].unit_id}

        seed_symbols: set[str] = set()
        seed_files: set[str] = set()
        for unit in units:
            if unit.unit_id in seeds:
                seed_files.add(unit.file_path)
                seed_symbols |= unit.symbols_used | unit.symbols_defined

        structural_required = {
            unit.unit_id
            for unit in units
            if unit.unit_id not in seeds
            and unit.kind in {"header", "code"}
            and (
                bool(unit.symbols_defined & seed_symbols)
                or (unit.file_path in seed_files and unit.support_score >= 1.5)
            )
        }

        context_summary = self._summarize_context(case, effect_keywords)
        applicability_summary = (
            "Preserve declarations, includes, call signatures, data/control dependencies, "
            "and reachability for selected security-effect units."
        )
        return Specification(
            effect_keywords=effect_keywords,
            effect_symbols=seed_symbols,
            security_seed_units=seeds,
            structural_required_units=structural_required,
            context_summary=context_summary,
            applicability_summary=applicability_summary,
        )

    def _build_with_agent(
        self,
        case: CaseData,
        units: list[ChangeUnit],
        fallback: Specification,
    ) -> Specification | None:
        if not self.agent_client.available:
            return None
        valid_ids = {unit.unit_id for unit in units}
        unit_summaries = "\n".join(self._unit_summary(unit) for unit in units[:80])
        system_prompt = (
            "You are the NEST Specification Agent from the paper. "
            "Construct a checkable security-effect specification Se and applicability "
            "specification Sa for security patch recovery from an entangled commit. "
            "Return only JSON."
        )
        user_prompt = f"""
Commit context:
{case.commit_context[:6000]}

Change units:
{unit_summaries}

Return JSON with these keys:
- effect_keywords: array of lowercase security behavior keywords
- effect_symbols: array of symbols central to the fix
- security_seed_units: array of unit ids that directly implement the security effect
- structural_required_units: array of unit ids required for applicability
- context_summary: concise Se statement
- applicability_summary: concise Sa statement
"""
        payload = self.agent_client.complete_json(system_prompt, user_prompt)
        if payload is None:
            return None

        seeds = self._filter_ids(payload.get("security_seed_units"), valid_ids) or fallback.security_seed_units
        structural = self._filter_ids(payload.get("structural_required_units"), valid_ids)
        keywords = self._string_set(payload.get("effect_keywords")) or fallback.effect_keywords
        symbols = self._string_set(payload.get("effect_symbols")) or fallback.effect_symbols
        context_summary = str(payload.get("context_summary") or fallback.context_summary)
        applicability_summary = str(payload.get("applicability_summary") or fallback.applicability_summary)
        return Specification(
            effect_keywords=keywords,
            effect_symbols=symbols,
            security_seed_units=seeds,
            structural_required_units=structural,
            context_summary=context_summary,
            applicability_summary=applicability_summary,
        )

    @staticmethod
    def _unit_summary(unit: ChangeUnit) -> str:
        text = unit.changed_text.replace("\n", "\\n")
        if len(text) > 900:
            text = text[:900] + "...[truncated]"
        return (
            f"{unit.unit_id} file={unit.file_path} kind={unit.kind} scope={unit.scope!r} "
            f"security_score={unit.security_score:.2f} support_score={unit.support_score:.2f} "
            f"text={text}"
        )

    @staticmethod
    def _filter_ids(value, valid_ids: set[str]) -> set[str]:
        if not isinstance(value, list):
            return set()
        return {str(item) for item in value if str(item) in valid_ids}

    @staticmethod
    def _string_set(value) -> set[str]:
        if not isinstance(value, list):
            return set()
        return {str(item).strip() for item in value if str(item).strip()}

    @staticmethod
    def _seed_threshold(units: list[ChangeUnit]) -> float:
        return 3.5

    @staticmethod
    def _keywords_from_units(units: list[ChangeUnit]) -> set[str]:
        keywords: set[str] = set()
        for unit in units:
            if unit.security_score > 0:
                keywords |= tokenize(unit.changed_text) & SECURITY_TERMS
        return keywords

    @staticmethod
    def _summarize_context(case: CaseData, keywords: set[str]) -> str:
        if case.commit_context:
            first_lines = [line.strip() for line in case.commit_context.splitlines() if line.strip()]
            summary = " ".join(first_lines[:4])
            if summary:
                return summary[:800]
        if keywords:
            return "Security effect inferred from diff keywords: " + ", ".join(sorted(keywords))
        return "Security effect inferred from code changes."
