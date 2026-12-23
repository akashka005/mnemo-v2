"""Extraction Agent: extracts structured FactCandidates and temporal cues from text."""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import List, Optional, Tuple

from app.agents.base import AgentTokenAccounting, BaseAgent
from app.core.temporal import parse_temporal_expression
from app.llm.base import LLMProvider
from app.llm.prompts import EXTRACTION_SYSTEM_PROMPT, build_extraction_prompt
from app.schemas.fact import FactCandidate

# Deterministic extraction patterns for offline / fallback mode
EXTRACTION_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("headquartered_in", re.compile(r"^(?P<subj>.+?)\s+is\s+(?:now\s+)?headquartered\s+in\s+(?P<obj>.+)$", re.I)),
    ("located_in", re.compile(r"^(?P<subj>.+?)\s+is\s+(?:now\s+)?located\s+in\s+(?P<obj>.+)$", re.I)),
    ("works_at", re.compile(r"^(?P<subj>.+?)\s+(?:works|is working|joined)\s+(?:at|for)\s+(?P<obj>.+)$", re.I)),
    ("ceo_of", re.compile(r"^(?P<subj>.+?)\s+is\s+(?:now\s+)?(?:the\s+)?CEO\s+of\s+(?P<obj>.+)$", re.I)),
    ("role_at", re.compile(r"^(?P<subj>.+?)\s+serves\s+as\s+(?P<obj>.+)$", re.I)),
    ("founded_in", re.compile(r"^(?P<subj>.+?)\s+was\s+founded\s+in\s+(?P<obj>.+)$", re.I)),
    ("lives_in", re.compile(r"^(?P<subj>.+?)\s+(?:lives|resides|moved\s+to)\s+(?:in\s+)?(?P<obj>.+)$", re.I)),
    ("has_status", re.compile(r"^(?P<subj>.+?)\s+has\s+status\s+(?P<obj>.+)$", re.I)),
    ("has_version", re.compile(r"^(?P<subj>.+?)\s+uses\s+(?P<obj>.+)$", re.I)),
    ("is_a", re.compile(r"^(?P<subj>.+?)\s+is\s+(?:now\s+)?(?P<obj>.+)$", re.I)),
]

TRAILING_TEMPORAL_RE = re.compile(
    r"\s+(?:since|from|as of|starting|in)\s+((?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+\d{4}|\d{4}-\d{2}-\d{2}|\d{4})$",
    re.I,
)


class ExtractionAgent(BaseAgent):
    """Converts unstructured text into structured FactCandidate objects."""

    agent_name = "extraction_agent"

    def __init__(self, llm: LLMProvider) -> None:
        self.llm = llm

    def run(
        self,
        sanitized_content: str,
        *,
        structured_facts: Optional[List[FactCandidate]] = None,
        default_valid_from: Optional[datetime] = None,
        allow_llm: bool = True,
        tokens: Optional[AgentTokenAccounting] = None,
    ) -> List[FactCandidate]:
        if structured_facts:
            enriched: List[FactCandidate] = []
            for cand in structured_facts:
                if cand.valid_from is None:
                    parsed = parse_temporal_expression(cand.temporal_expression or cand.statement)
                    cand = cand.model_copy(update={"valid_from": parsed or default_valid_from})
                enriched.append(cand)
            return enriched

        if allow_llm and self.llm.is_available:
            llm_candidates = self._extract_via_llm(
                sanitized_content, default_valid_from=default_valid_from, tokens=tokens
            )
            if llm_candidates:
                return llm_candidates

        return self._extract_deterministic(sanitized_content, default_valid_from=default_valid_from)

    def _extract_via_llm(
        self,
        sanitized_content: str,
        *,
        default_valid_from: Optional[datetime],
        tokens: Optional[AgentTokenAccounting],
    ) -> List[FactCandidate]:
        resp = self.llm.complete(
            system_prompt=EXTRACTION_SYSTEM_PROMPT,
            user_prompt=build_extraction_prompt(sanitized_content),
            json_mode=True,
        )
        if tokens is not None:
            tokens.add(resp.prompt_tokens, resp.completion_tokens)
        if resp.used_fallback or not resp.content.strip():
            return []

        try:
            data = json.loads(resp.content)
            raw_facts = data.get("facts", []) if isinstance(data, dict) else []
            candidates: List[FactCandidate] = []
            for item in raw_facts:
                if not isinstance(item, dict):
                    continue
                if not item.get("subject") or not item.get("predicate") or not item.get("object"):
                    continue
                temporal_expr = item.get("temporal_expression")
                valid_from = parse_temporal_expression(temporal_expr) or default_valid_from
                candidates.append(
                    FactCandidate(
                        subject=str(item["subject"]).strip(),
                        subject_type=str(item.get("subject_type", "Entity")),
                        predicate=str(item["predicate"]).strip().lower().replace(" ", "_"),
                        object=str(item["object"]).strip(),
                        object_is_entity=bool(item.get("object_is_entity", False)),
                        statement=item.get("statement"),
                        confidence=float(item.get("confidence", 0.78)),
                        valid_from=valid_from,
                        temporal_expression=temporal_expr,
                    )
                )
            return candidates
        except (ValueError, TypeError, KeyError):
            return []

    def _extract_deterministic(
        self,
        text: str,
        *,
        default_valid_from: Optional[datetime],
    ) -> List[FactCandidate]:
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]
        candidates: List[FactCandidate] = []

        for raw_sentence in sentences:
            sentence = raw_sentence.rstrip(".!?").strip()
            if not sentence:
                continue

            temporal_expr: Optional[str] = None
            parsed_dt = parse_temporal_expression(sentence)
            temp_match = TRAILING_TEMPORAL_RE.search(sentence)
            clean_sentence = sentence
            if temp_match:
                temporal_expr = temp_match.group(1)
                clean_sentence = sentence[: temp_match.start()].strip()
                parsed_dt = parse_temporal_expression(temporal_expr) or parsed_dt

            matched = False
            for predicate, pattern in EXTRACTION_PATTERNS:
                m = pattern.match(clean_sentence)
                if m:
                    subj = m.group("subj").strip()
                    obj = m.group("obj").strip()
                    if subj and obj:
                        candidates.append(
                            FactCandidate(
                                subject=subj,
                                predicate=predicate,
                                object=obj,
                                statement=f"{subj} {predicate.replace('_', ' ')} {obj}.",
                                confidence=0.78,
                                valid_from=parsed_dt or default_valid_from,
                                temporal_expression=temporal_expr,
                            )
                        )
                        matched = True
                        break

            if not matched and len(clean_sentence.split()) >= 3:
                # Fallback structured assertion preserving full statement
                words = clean_sentence.split()
                candidates.append(
                    FactCandidate(
                        subject=" ".join(words[:2]),
                        predicate="asserts",
                        object=" ".join(words[2:]),
                        statement=raw_sentence if raw_sentence.endswith(".") else f"{raw_sentence}.",
                        confidence=0.68,
                        valid_from=parsed_dt or default_valid_from,
                        temporal_expression=temporal_expr,
                    )
                )

        return candidates
