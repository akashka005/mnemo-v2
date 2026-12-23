"""Annotated CKE benchmark datasets (v2.md Section 13.1)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

from app.schemas.common import CKEState
from app.schemas.evaluation import CKEDatasetItem


def get_builtin_cke_dataset() -> List[CKEDatasetItem]:
    """Return the built-in annotated CKE dataset covering all 4 states and edge cases."""
    return [
        CKEDatasetItem(
            item_id="cke_001",
            existing_fact=None,
            incoming_fact={
                "subject": "Apex Labs",
                "predicate": "headquartered_in",
                "object": "London",
                "valid_from": "2024-01-01T00:00:00Z",
                "confidence": 0.85,
            },
            existing_source=None,
            incoming_source={
                "name": "Corporate Registry",
                "source_type": "official_record",
                "reliability_score": 0.9,
                "is_authoritative": True,
                "independence_group": "uk_registry",
            },
            expected_state=CKEState.NOVEL,
            expected_action="ADD_FACT",
            category="novel",
            annotation_rationale="No prior fact exists for Apex Labs headquarters; must be added as NOVEL.",
        ),
        CKEDatasetItem(
            item_id="cke_002",
            existing_fact={
                "subject": "Apex Labs",
                "predicate": "headquartered_in",
                "object": "London",
                "valid_from": "2024-01-01T00:00:00Z",
                "confidence": 0.78,
            },
            incoming_fact={
                "subject": "Apex Labs",
                "predicate": "headquartered_in",
                "object": "London",
                "valid_from": "2024-06-01T00:00:00Z",
                "confidence": 0.82,
            },
            existing_source={
                "name": "Press Release A",
                "source_type": "document",
                "reliability_score": 0.75,
                "is_authoritative": False,
                "independence_group": "press_a",
            },
            incoming_source={
                "name": "Financial Times",
                "source_type": "document",
                "reliability_score": 0.88,
                "is_authoritative": False,
                "independence_group": "ft_news",
            },
            expected_state=CKEState.REINFORCING,
            expected_action="REINFORCE_FACT",
            category="reinforcing_independent",
            annotation_rationale="Independent second source agrees with existing London HQ fact.",
        ),
        CKEDatasetItem(
            item_id="cke_003",
            existing_fact={
                "subject": "Apex Labs",
                "predicate": "headquartered_in",
                "object": "London",
                "valid_from": "2024-01-01T00:00:00Z",
                "confidence": 0.78,
            },
            incoming_fact={
                "subject": "Apex Labs",
                "predicate": "headquartered_in",
                "object": "London",
                "valid_from": "2024-02-01T00:00:00Z",
                "confidence": 0.78,
            },
            existing_source={
                "name": "Press Release A",
                "source_type": "document",
                "reliability_score": 0.75,
                "is_authoritative": False,
                "independence_group": "press_a",
            },
            incoming_source={
                "name": "Press Release A Syndication",
                "source_type": "document",
                "reliability_score": 0.75,
                "is_authoritative": False,
                "independence_group": "press_a",
            },
            expected_state=CKEState.REINFORCING,
            expected_action="REINFORCE_FACT",
            category="duplicate_source",
            annotation_rationale="Repeated copy from same independence group; classifies REINFORCING without inflating confidence.",
        ),
        CKEDatasetItem(
            item_id="cke_004",
            existing_fact={
                "subject": "Apex Labs",
                "predicate": "headquartered_in",
                "object": "London",
                "valid_from": "2024-01-01T00:00:00Z",
                "confidence": 0.76,
            },
            incoming_fact={
                "subject": "Apex Labs",
                "predicate": "headquartered_in",
                "object": "Berlin",
                "valid_from": "2026-01-15T00:00:00Z",
                "confidence": 0.92,
            },
            existing_source={
                "name": "Blog Summary",
                "source_type": "document",
                "reliability_score": 0.70,
                "is_authoritative": False,
                "independence_group": "blog_1",
            },
            incoming_source={
                "name": "Official SEC/Registry Filing",
                "source_type": "official_record",
                "reliability_score": 0.96,
                "is_authoritative": True,
                "independence_group": "official_filing",
            },
            expected_state=CKEState.SUPERSEDING,
            expected_action="SUPERSEDE_FACT",
            category="superseding_authoritative",
            annotation_rationale="Authoritative newer record establishes HQ relocation from London to Berlin.",
        ),
        CKEDatasetItem(
            item_id="cke_005",
            existing_fact={
                "subject": "Apex Labs",
                "predicate": "headquartered_in",
                "object": "London",
                "valid_from": "2024-01-01T00:00:00Z",
                "confidence": 0.85,
            },
            incoming_fact={
                "subject": "Apex Labs",
                "predicate": "headquartered_in",
                "object": "Berlin",
                "valid_from": "2024-01-01T00:00:00Z",
                "confidence": 0.60,
            },
            existing_source={
                "name": "Annual Report 2024",
                "source_type": "official_record",
                "reliability_score": 0.90,
                "is_authoritative": True,
                "independence_group": "annual_report",
            },
            incoming_source={
                "name": "Unverified Forum Post",
                "source_type": "conversation",
                "reliability_score": 0.40,
                "is_authoritative": False,
                "independence_group": "forum_rumor",
            },
            expected_state=CKEState.CONTESTED,
            expected_action="QUARANTINE_CONFLICT",
            category="contested_weak_source",
            annotation_rationale="Weak unverified rumor contradicts authoritative fact; must quarantine as CONTESTED.",
        ),
        CKEDatasetItem(
            item_id="cke_006",
            existing_fact={
                "subject": "Dr. Maya Lin",
                "predicate": "works_at",
                "object": "Helios AI",
                "valid_from": "2025-01-01T00:00:00Z",
                "confidence": 0.80,
            },
            incoming_fact={
                "subject": "Dr. Maya Lin",
                "predicate": "works_at",
                "object": "DeepCore Research",
                "valid_from": "2026-03-01T00:00:00Z",
                "confidence": 0.90,
            },
            existing_source={
                "name": "Conference Bio 2025",
                "source_type": "document",
                "reliability_score": 0.78,
                "is_authoritative": False,
                "independence_group": "conf_2025",
            },
            incoming_source={
                "name": "DeepCore Official Announcement",
                "source_type": "official_record",
                "reliability_score": 0.94,
                "is_authoritative": True,
                "independence_group": "deepcore_pr",
            },
            expected_state=CKEState.SUPERSEDING,
            expected_action="SUPERSEDE_FACT",
            category="temporal_job_change",
            annotation_rationale="Official announcement with later valid_from supersedes prior employment.",
        ),
        CKEDatasetItem(
            item_id="cke_007",
            existing_fact={
                "subject": "Project Orion",
                "predicate": "has_status",
                "object": "Active",
                "valid_from": "2025-05-01T00:00:00Z",
                "confidence": 0.78,
            },
            incoming_fact={
                "subject": "Project Orion",
                "predicate": "has_status",
                "object": "Paused",
                "valid_from": "2025-05-01T00:00:00Z",
                "confidence": 0.72,
            },
            existing_source={
                "name": "Team Note A",
                "source_type": "research_note",
                "reliability_score": 0.72,
                "is_authoritative": False,
                "independence_group": "team_a",
            },
            incoming_source={
                "name": "Team Note B",
                "source_type": "research_note",
                "reliability_score": 0.70,
                "is_authoritative": False,
                "independence_group": "team_b",
            },
            expected_state=CKEState.CONTESTED,
            expected_action="QUARANTINE_CONFLICT",
            category="contested_tied_evidence",
            annotation_rationale="Equal-strength non-authoritative notes with same timeframe disagree; quarantine as CONTESTED.",
        ),
        CKEDatasetItem(
            item_id="cke_008",
            existing_fact={
                "subject": "Saturn Engine",
                "predicate": "uses",
                "object": "Rust 1.82",
                "valid_from": "2025-11-01T00:00:00Z",
                "confidence": 0.88,
            },
            incoming_fact={
                "subject": "Saturn Engine",
                "predicate": "uses",
                "object": "Rust 1.75",
                "valid_from": "2024-06-01T00:00:00Z",
                "confidence": 0.75,
            },
            existing_source={
                "name": "Release Notes 2025",
                "source_type": "official_record",
                "reliability_score": 0.92,
                "is_authoritative": True,
                "independence_group": "release_2025",
            },
            incoming_source={
                "name": "Archived Wiki 2024",
                "source_type": "document",
                "reliability_score": 0.70,
                "is_authoritative": False,
                "independence_group": "wiki_2024",
            },
            expected_state=CKEState.CONTESTED,
            expected_action="QUARANTINE_CONFLICT",
            category="delayed_outdated_info",
            annotation_rationale="Outdated 2024 document arriving late must NOT supersede newer 2025 authoritative fact.",
        ),
        CKEDatasetItem(
            item_id="cke_009",
            existing_fact=None,
            incoming_fact={
                "subject": "MNEMO v2",
                "predicate": "uses",
                "object": "Neo4j",
                "valid_from": "2026-12-23T00:00:00Z",
                "confidence": 0.90,
            },
            existing_source=None,
            incoming_source={
                "name": "Architecture Spec",
                "source_type": "official_record",
                "reliability_score": 0.95,
                "is_authoritative": True,
                "independence_group": "mnemo_spec",
            },
            expected_state=CKEState.NOVEL,
            expected_action="ADD_FACT",
            category="novel",
            annotation_rationale="New technical architecture assertion with no prior conflicting or matching fact.",
        ),
        CKEDatasetItem(
            item_id="cke_010",
            existing_fact={
                "subject": "Nova Biotech",
                "predicate": "ceo_of",
                "object": "Elena Vance",
                "valid_from": "2023-02-01T00:00:00Z",
                "confidence": 0.80,
            },
            incoming_fact={
                "subject": "Nova Biotech",
                "predicate": "ceo_of",
                "object": "Marcus Chen",
                "valid_from": "2026-04-10T00:00:00Z",
                "confidence": 0.91,
            },
            existing_source={
                "name": "Press Archive 2023",
                "source_type": "document",
                "reliability_score": 0.78,
                "is_authoritative": False,
                "independence_group": "archive_2023",
            },
            incoming_source={
                "name": "Board Filing 2026",
                "source_type": "official_record",
                "reliability_score": 0.95,
                "is_authoritative": True,
                "independence_group": "board_2026",
            },
            expected_state=CKEState.SUPERSEDING,
            expected_action="SUPERSEDE_FACT",
            category="superseding_leadership",
            annotation_rationale="Authoritative 2026 board filing supersedes 2023 CEO fact.",
        ),
    ]


def load_dataset(name_or_path: str) -> List[CKEDatasetItem]:
    """Load the built-in dataset or a custom JSON file of `CKEDatasetItem` records."""
    if name_or_path == "cke_builtin_v1":
        return get_builtin_cke_dataset()

    path = Path(name_or_path)
    if path.exists() and path.is_file():
        raw = json.loads(path.read_text(encoding="utf-8"))
        return [CKEDatasetItem.model_validate(item) for item in raw]

    return get_builtin_cke_dataset()
