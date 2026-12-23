"""Evolution Agent: executes approved transactional graph mutations and logs immutable events."""

from __future__ import annotations

from typing import Optional

from app.agents.base import BaseAgent
from app.agents.resolution import ResolutionContext
from app.core.cke_engine import CKEDecisionOutput
from app.core.confidence import reinforce_confidence
from app.core.quarantine import QuarantineService
from app.core.temporal import close_validity_interval, ensure_utc
from app.graph.repositories import GraphRepository
from app.schemas.common import CKEState, EventType, FactStatus, utc_now
from app.schemas.conflict import ConflictRecord
from app.schemas.fact import FactCandidate, FactRecord
from app.schemas.memory import MemoryIngestItemResult
from app.schemas.source import SourceRecord
from app.schemas.timeline import EventRecord


class EvolutionAgent(BaseAgent):
    """Deterministic graph mutation executor with pre/post verification and event logging."""

    agent_name = "evolution_agent"

    def __init__(self, repo: GraphRepository, quarantine: QuarantineService) -> None:
        self.repo = repo
        self.quarantine = quarantine

    def run(
        self,
        candidate: FactCandidate,
        source: SourceRecord,
        resolution: ResolutionContext,
        cke_output: CKEDecisionOutput,
    ) -> MemoryIngestItemResult:
        decision = cke_output.decision
        state = decision.selected_state
        valid_from = ensure_utc(candidate.valid_from) if candidate.valid_from else utc_now()

        resulting_fact: Optional[FactRecord] = None
        superseded_fact_id: Optional[str] = None
        conflict: Optional[ConflictRecord] = None
        event: Optional[EventRecord] = None

        with self.repo.transaction():
            if state == CKEState.NOVEL:
                new_fact = FactRecord(
                    subject_id=resolution.subject_entity.entity_id,
                    subject_name=resolution.subject_entity.name,
                    predicate=candidate.predicate,
                    object=candidate.object,
                    object_id=resolution.object_entity.entity_id if resolution.object_entity else None,
                    statement=candidate.render_statement(),
                    confidence=round(min(0.95, cke_output.incoming_evidence_strength), 4),
                    evidence_strength=cke_output.incoming_evidence_strength,
                    valid_from=valid_from,
                    valid_until=ensure_utc(candidate.valid_until) if candidate.valid_until else None,
                    status=FactStatus.ACTIVE,
                    source_ids=[source.source_id],
                    independence_groups=[source.independence_group],
                    decision_id=decision.decision_id,
                    embedding=resolution.candidate_embedding,
                    metadata=dict(candidate.metadata),
                )
                self.repo.save_fact(new_fact)
                decision.incoming_fact_id = new_fact.fact_id

                event = EventRecord(
                    event_type=EventType.FACT_CREATED,
                    decision_state=state,
                    decision_id=decision.decision_id,
                    new_fact_id=new_fact.fact_id,
                    reason=decision.rationale,
                    source_ids=[source.source_id],
                    reversible=True,
                    before_snapshot={},
                    after_snapshot={"fact": new_fact.model_dump(mode="json")},
                    actor=self.agent_name,
                )
                resulting_fact = new_fact

            elif state == CKEState.REINFORCING:
                target = cke_output.target_fact
                assert target is not None
                before = {"fact": target.model_dump(mode="json")}

                if source.source_id not in target.source_ids:
                    target.source_ids.append(source.source_id)
                if source.independence_group not in target.independence_groups:
                    target.independence_groups.append(source.independence_group)

                target.confidence = reinforce_confidence(
                    target.confidence,
                    cke_output.incoming_evidence_strength,
                    is_independent=cke_output.is_independent,
                    is_authoritative=source.is_authoritative,
                )
                if cke_output.is_independent:
                    target.evidence_strength = round(
                        max(target.evidence_strength, cke_output.incoming_evidence_strength), 4
                    )

                self.repo.save_fact(target)
                decision.incoming_fact_id = target.fact_id

                event = EventRecord(
                    event_type=EventType.FACT_REINFORCED,
                    decision_state=state,
                    decision_id=decision.decision_id,
                    previous_fact_id=target.fact_id,
                    new_fact_id=target.fact_id,
                    reason=decision.rationale,
                    source_ids=[source.source_id],
                    reversible=True,
                    before_snapshot=before,
                    after_snapshot={"fact": target.model_dump(mode="json")},
                    actor=self.agent_name,
                )
                resulting_fact = target

            elif state == CKEState.SUPERSEDING:
                target = cke_output.target_fact
                assert target is not None
                before_prev = target.model_dump(mode="json")

                new_fact = FactRecord(
                    subject_id=resolution.subject_entity.entity_id,
                    subject_name=resolution.subject_entity.name,
                    predicate=candidate.predicate,
                    object=candidate.object,
                    object_id=resolution.object_entity.entity_id if resolution.object_entity else None,
                    statement=candidate.render_statement(),
                    confidence=round(min(0.97, cke_output.incoming_evidence_strength), 4),
                    evidence_strength=cke_output.incoming_evidence_strength,
                    valid_from=valid_from,
                    valid_until=ensure_utc(candidate.valid_until) if candidate.valid_until else None,
                    status=FactStatus.ACTIVE,
                    source_ids=[source.source_id],
                    independence_groups=[source.independence_group],
                    decision_id=decision.decision_id,
                    embedding=resolution.candidate_embedding,
                    metadata=dict(candidate.metadata),
                )

                close_validity_interval(target, new_fact_id=new_fact.fact_id, closed_at=valid_from)
                self.repo.save_fact(target)
                self.repo.save_fact(new_fact)
                self.repo.store.add_edge(target.fact_id, "SUPERSEDED_BY", new_fact.fact_id)

                decision.incoming_fact_id = new_fact.fact_id
                superseded_fact_id = target.fact_id

                event = EventRecord(
                    event_type=EventType.FACT_SUPERSEDED,
                    decision_state=state,
                    decision_id=decision.decision_id,
                    previous_fact_id=target.fact_id,
                    new_fact_id=new_fact.fact_id,
                    reason=decision.rationale,
                    source_ids=[source.source_id],
                    reversible=True,
                    before_snapshot={"previous_fact": before_prev},
                    after_snapshot={
                        "previous_fact": target.model_dump(mode="json"),
                        "new_fact": new_fact.model_dump(mode="json"),
                    },
                    actor=self.agent_name,
                )
                resulting_fact = new_fact

            elif state == CKEState.CONTESTED:
                target = cke_output.target_fact
                assert target is not None
                before_existing = target.model_dump(mode="json")

                incoming_fact = FactRecord(
                    subject_id=resolution.subject_entity.entity_id,
                    subject_name=resolution.subject_entity.name,
                    predicate=candidate.predicate,
                    object=candidate.object,
                    object_id=resolution.object_entity.entity_id if resolution.object_entity else None,
                    statement=candidate.render_statement(),
                    confidence=round(min(0.85, cke_output.incoming_evidence_strength), 4),
                    evidence_strength=cke_output.incoming_evidence_strength,
                    valid_from=valid_from,
                    valid_until=ensure_utc(candidate.valid_until) if candidate.valid_until else None,
                    status=FactStatus.CONTESTED,
                    source_ids=[source.source_id],
                    independence_groups=[source.independence_group],
                    decision_id=decision.decision_id,
                    embedding=resolution.candidate_embedding,
                    metadata=dict(candidate.metadata),
                )

                conflict = self.quarantine.quarantine_conflict(
                    existing_fact=target,
                    incoming_fact=incoming_fact,
                    decision_id=decision.decision_id,
                    severity=decision.evidence.contradiction_severity,
                    source_ids=[source.source_id],
                    incoming_evidence_strength=cke_output.incoming_evidence_strength,
                )
                decision.incoming_fact_id = incoming_fact.fact_id
                decision.conflict_id = conflict.conflict_id

                event = EventRecord(
                    event_type=EventType.CONFLICT_QUARANTINED,
                    decision_state=state,
                    decision_id=decision.decision_id,
                    previous_fact_id=target.fact_id,
                    new_fact_id=incoming_fact.fact_id,
                    conflict_id=conflict.conflict_id,
                    reason=decision.rationale,
                    source_ids=[source.source_id],
                    reversible=True,
                    before_snapshot={"existing_fact": before_existing},
                    after_snapshot={
                        "existing_fact": target.model_dump(mode="json"),
                        "incoming_fact": incoming_fact.model_dump(mode="json"),
                        "conflict": conflict.model_dump(mode="json"),
                    },
                    actor=self.agent_name,
                )
                resulting_fact = incoming_fact

            assert event is not None
            decision.event_id = event.event_id
            self.repo.save_event(event)
            self.repo.save_decision(decision)

        return MemoryIngestItemResult(
            candidate=candidate,
            decision=decision,
            fact=resulting_fact,
            superseded_fact_id=superseded_fact_id,
            conflict=conflict,
            event_id=event.event_id,
        )
