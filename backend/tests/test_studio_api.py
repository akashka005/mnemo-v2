"""Integration tests for the live MNEMO Studio API adapter (/api/v1/studio/*)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_studio_live_workflow_without_mock_data(client: TestClient) -> None:
    # Starts completely empty (zero mock data)
    ov0 = client.get("/api/v1/studio/overview?range=30d")
    assert ov0.status_code == 200
    body0 = ov0.json()
    assert body0["dataMode"] == "live"
    assert body0["stats"]["totalFacts"] == 0

    # Ingest a novel fact via Studio endpoint
    ing1 = client.post(
        "/api/v1/studio/sources/ingest",
        json={
            "title": "Corporate Registry 2024",
            "type": "document",
            "origin": "https://registry.example.org/apex",
            "reliabilityTier": "verified_internal",
            "content": "Apex Labs is headquartered in London.",
            "validFrom": "2024-01-01T00:00:00Z",
        },
    )
    assert ing1.status_code == 200
    assert len(ing1.json()["createdDecisions"]) == 1
    assert ing1.json()["createdDecisions"][0]["ckeState"] == "novel"

    # Ingest weak contradiction -> quarantined conflict
    ing2 = client.post(
        "/api/v1/studio/sources/ingest",
        json={
            "title": "Forum Rumor",
            "type": "conversation",
            "origin": "forum://thread-99",
            "reliabilityTier": "unverified_transcript",
            "content": "Apex Labs is headquartered in Paris.",
            "validFrom": "2024-06-01T00:00:00Z",
        },
    )
    assert ing2.status_code == 200
    assert len(ing2.json()["createdConflicts"]) == 1
    conflict_id = ing2.json()["createdConflicts"][0]["id"]

    # Check graph, decisions, conflicts, sources, timeline, search, playground, settings, evaluation
    assert client.get("/api/v1/studio/graph").json()["totalEdgesAvailable"] == 2
    assert client.get("/api/v1/studio/decisions").json()["distribution"]["contested"] == 1
    assert client.get("/api/v1/studio/conflicts").json()["summary"]["unresolved"] == 1
    assert len(client.get("/api/v1/studio/sources").json()["sources"]) == 2
    assert len(client.get("/api/v1/studio/timeline?axis=valid").json()["events"]) >= 2
    assert len(client.get("/api/v1/studio/search?q=Apex").json()["results"]) >= 1

    # Playground query
    pg = client.post(
        "/api/v1/studio/playground/query",
        json={"query": "Where is Apex Labs headquartered?", "temporalContext": "current"},
    )
    assert pg.status_code == 200
    assert len(pg.json()["unresolvedConflicts"]) == 1

    # Resolve conflict through Studio
    res = client.post(
        f"/api/v1/studio/conflicts/{conflict_id}/resolve",
        json={
            "action": "retain_existing",
            "rationale": "Confirmed via registry that London remains valid.",
            "resolvedBy": "research_lead",
        },
    )
    assert res.status_code == 200
    assert res.json()["conflict"]["status"] == "resolved"

    # Evaluation runs real CKE benchmark (isDemonstrationFixture=False)
    ev = client.get("/api/v1/studio/evaluation?dataset=cke_builtin_v1")
    assert ev.status_code == 200
    assert ev.json()["isDemonstrationFixture"] is False
    assert len(ev.json()["baselines"]) >= 4
    assert len(ev.json()["ablations"]) >= 4

    # Settings read & update
    st = client.patch(
        "/api/v1/studio/settings",
        json={"llmProvider": {"model": "openai/gpt-oss-20b"}},
    )
    assert st.status_code == 200
    assert st.json()["settings"]["llmProvider"]["model"] == "openai/gpt-oss-20b"
