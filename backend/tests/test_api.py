"""End-to-end integration tests for all MNEMO v2 FastAPI endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["version"] == "2.0.0"


def test_full_memory_lifecycle_via_api(client: TestClient) -> None:
    # 1. Ingest initial NOVEL fact with idempotency key
    ingest_payload = {
        "content": "Apex Labs is headquartered in London.",
        "valid_from": "2024-01-01T00:00:00Z",
        "idempotency_key": "idem-001",
        "source": {
            "name": "Corporate Registry 2024",
            "source_type": "official_record",
            "reliability_score": 0.85,
            "is_authoritative": False,
            "independence_group": "registry_2024",
        },
    }
    r1 = client.post("/api/v1/memory/ingest", json=ingest_payload)
    assert r1.status_code == 200
    data1 = r1.json()
    assert data1["deduplicated"] is False
    assert data1["state_counts"]["NOVEL"] == 1
    fact1_id = data1["results"][0]["fact"]["fact_id"]

    # Repeat with same idempotency key -> deduplicated
    r1_dup = client.post("/api/v1/memory/ingest", json=ingest_payload)
    assert r1_dup.status_code == 200
    assert r1_dup.json()["deduplicated"] is True

    # 2. Query cognitive memory
    q1 = client.post("/api/v1/memory/query", json={"query": "Where is Apex Labs headquartered?"})
    assert q1.status_code == 200
    q1_data = q1.json()
    assert q1_data["abstention"] is False
    assert "London" in q1_data["answer"]

    # 3. Inspect fact provenance & knowledge graph
    f_resp = client.get(f"/api/v1/knowledge/facts/{fact1_id}")
    assert f_resp.status_code == 200
    assert len(f_resp.json()["sources"]) == 1
    assert len(f_resp.json()["decisions"]) == 1

    facts_list = client.get("/api/v1/knowledge/facts")
    assert facts_list.status_code == 200
    assert facts_list.json()["total"] == 1

    graph_resp = client.get("/api/v1/knowledge/graph")
    assert graph_resp.status_code == 200
    assert len(graph_resp.json()["nodes"]) >= 2

    # 4. Ingest weak contradiction -> CONTESTED & quarantined
    r_conflict = client.post(
        "/api/v1/memory/ingest",
        json={
            "content": "Apex Labs is headquartered in Paris.",
            "valid_from": "2024-06-01T00:00:00Z",
            "source": {
                "name": "Unverified Rumor",
                "source_type": "conversation",
                "reliability_score": 0.35,
                "is_authoritative": False,
                "independence_group": "rumor_1",
            },
        },
    )
    assert r_conflict.status_code == 200
    assert r_conflict.json()["state_counts"]["CONTESTED"] == 1
    conflict_id = r_conflict.json()["results"][0]["conflict"]["conflict_id"]

    # Query must explicitly surface unresolved conflict
    q_conf = client.post("/api/v1/memory/query", json={"query": "Where is Apex Labs headquartered?"})
    assert q_conf.status_code == 200
    assert len(q_conf.json()["unresolved_conflicts"]) == 1
    assert "CONTESTED" in q_conf.json()["answer"] or "quarantine" in q_conf.json()["answer"].lower()

    # 5. List and resolve conflict
    c_list = client.get("/api/v1/conflicts")
    assert c_list.status_code == 200
    assert c_list.json()["open_count"] == 1

    c_res = client.post(
        f"/api/v1/conflicts/{conflict_id}/resolve",
        json={
            "outcome": "retain_existing",
            "rationale": "Rumor disproved by official registry.",
            "reviewer": "analyst_1",
        },
    )
    assert c_res.status_code == 200
    assert c_res.json()["conflict"]["status"] == "RESOLVED"

    # 6. Inspect decisions, sources, timeline, stats, and reconstruct
    assert client.get("/api/v1/decisions").status_code == 200
    assert client.get("/api/v1/sources").status_code == 200
    tl = client.get("/api/v1/timeline")
    assert tl.status_code == 200
    assert tl.json()["total"] >= 3

    rec = client.post(
        "/api/v1/timeline/reconstruct",
        json={"as_of": "2025-01-01T00:00:00Z", "timeline": "valid"},
    )
    assert rec.status_code == 200
    assert rec.json()["total_facts"] >= 1

    stats = client.get("/api/v1/memory/stats")
    assert stats.status_code == 200
    assert stats.json()["total_facts"] == 2

    # 7. Run evaluation endpoint
    eval_resp = client.post(
        "/api/v1/evaluation/run",
        json={"dataset_name": "cke_builtin_v1", "systems": ["mnemo_v2", "vector_rag"]},
    )
    assert eval_resp.status_code == 200
    assert len(eval_resp.json()["results"]) == 2
