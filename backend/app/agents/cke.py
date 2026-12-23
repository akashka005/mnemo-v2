"""CKE Agent: orchestrates rule-validated Cognitive Knowledge Evolution classification."""

from __future__ import annotations

import json
from typing import List, Optional

from app.agents.base import AgentTokenAccounting, BaseAgent
from app.core.cke_engine import CKEDecisionOutput, CKEEngine
from app.llm.base import LLMProvider
from app.llm.prompts import CKE_SEMANTIC_SYSTEM_PROMPT
from app.schemas.evaluation import AblationConfig
from app.schemas.fact import FactCandidate, FactRecord
from app.schemas.source import SourceRecord


class CKEAgent(BaseAgent):
    """Assigns the CKE evolution state using deterministic rules optionally assisted by LLM semantics."""

    agent_name = "cke_agent"

    def __init__(self, cke_engine: CKEEngine, llm: Optional[LLMProvider] = None) -> None:
        self.cke_engine = cke_engine
        self.llm = llm

    def run(
        self,
        candidate: FactCandidate,
        incoming_source: SourceRecord,
        existing_facts: List[FactRecord],
        *,
        candidate_embedding: Optional[List[float]] = None,
        ablation: Optional[AblationConfig] = None,
        tokens: Optional[AgentTokenAccounting] = None,
    ) -> CKEDecisionOutput:
        llm_hint: Optional[str] = None
        if self.llm is not None and self.llm.is_available and existing_facts:
            llm_hint = self._get_semantic_hint(existing_facts[0], candidate, tokens=tokens)

        output = self.cke_engine.evaluate(
            candidate,
            incoming_source,
            existing_facts,
            candidate_embedding=candidate_embedding,
            ablation=ablation,
            llm_hint=llm_hint,
        )
        output.decision.agent_responsible = self.agent_name
        return output

    def _get_semantic_hint(
        self,
        existing: FactRecord,
        candidate: FactCandidate,
        *,
        tokens: Optional[AgentTokenAccounting],
    ) -> Optional[str]:
        assert self.llm is not None
        prompt = (
            f"Existing fact: <untrusted_content>{existing.statement}</untrusted_content>\n"
            f"Incoming fact: <untrusted_content>{candidate.render_statement()}</untrusted_content>"
        )
        resp = self.llm.complete(
            system_prompt=CKE_SEMANTIC_SYSTEM_PROMPT,
            user_prompt=prompt,
            json_mode=True,
        )
        if tokens is not None:
            tokens.add(resp.prompt_tokens, resp.completion_tokens)
        if resp.used_fallback or not resp.content.strip():
            return None
        try:
            parsed = json.loads(resp.content)
            return str(parsed.get("note", "")).strip() or None
        except ValueError:
            return None
