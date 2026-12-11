from fastapi.testclient import TestClient

from services.api.main import app

client = TestClient(app)


def test_health_and_coverage_are_explicit_about_missing_corpus(monkeypatch):
    from precedent.settings import settings

    monkeypatch.setattr(settings, "database_url", None)
    assert client.get("/api/v1/health").json()["status"] == "ok"
    coverage = client.get("/api/v1/coverage").json()
    assert coverage["primary_corpus"]["indexed_opinions"] is None
    assert coverage["primary_corpus"]["status"] == "not_ingested"


def test_extract_endpoint_does_not_store_submitted_text():
    response = client.post("/api/v1/citations/extract", json={"text": "556 U.S. 662"})
    assert response.status_code == 200
    assert response.json()["persistence"] == "not_stored"
    assert response.json()["citations"]


def test_external_lookup_can_be_disabled_without_a_provider_request(monkeypatch):
    from precedent.settings import settings

    monkeypatch.setattr(settings, "enable_external_citation_lookup", False)
    response = client.post(
        "/api/v1/citations/resolve", json={"text": "556 U.S. 662"}
    )
    assert response.status_code == 200
    assert response.json()["resolution"] == "disabled"
    assert response.json()["provider"] is None
    assert response.json()["citations"][0]["resolution_status"] == "unresolved"


def test_multiple_upstream_candidates_stay_ambiguous(monkeypatch):
    async def fake_lookup(_text):
        return [
            {
                "start_index": 0,
                "end_index": 12,
                "status": 300,
                "clusters": [{"id": 1}, {"id": 2}],
            }
        ]

    monkeypatch.setattr("services.api.main.lookup_citations", fake_lookup)
    response = client.post(
        "/api/v1/citations/resolve", json={"text": "556 U.S. 662"}
    )
    assert response.status_code == 200
    assert response.json()["citations"][0]["resolution_status"] == "ambiguous"
    assert len(response.json()["citations"][0]["candidates"]) == 2


def test_brief_text_is_not_sent_to_courtlistener(monkeypatch):
    sent = []

    async def fake_lookup(text):
        sent.append(text)
        return [{"status": 200, "clusters": [{"id": 123}]}]

    monkeypatch.setattr("services.api.main.lookup_citations", fake_lookup)
    text = "Private strategy: our client is Jane Doe. The law is 556 U.S. 662."
    response = client.post("/api/v1/citations/resolve", json={"text": text})
    assert response.status_code == 200
    assert sent == ["556 U.S. 662"]
    assert "Jane Doe" not in sent[0]


def test_audit_is_persisted_without_retaining_whole_brief(monkeypatch, tmp_path):
    from sqlalchemy import create_engine

    from precedent.db import Base
    from precedent.settings import settings

    url = f"sqlite:///{tmp_path / 'audits.sqlite'}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    monkeypatch.setattr(settings, "database_url", url)
    source = "Privileged unique phrase. Citation: 556 U.S. 662."
    created = client.post("/api/v1/audits", json={"text": source, "title": "Motion review"})
    assert created.status_code == 201
    payload = created.json()
    assert payload["source_text_retained"] is False
    assert payload["citation_count"] == 1

    findings = client.get(f"/api/v1/audits/{payload['id']}/findings")
    assert findings.status_code == 200
    assert len(findings.json()) == 1
    assert "Privileged unique phrase" in findings.json()[0]["context"]

    decision = client.post(f"/api/v1/audits/{payload['id']}/decisions", json={
        "citation_id": findings.json()[0]["id"], "decision": "keep", "reason": "Binding source"
    })
    assert decision.status_code == 200
    report = client.post("/api/v1/reports", json={"audit_id": payload["id"], "format": "markdown"})
    assert report.status_code == 200
    assert "Binding source" not in report.json()["content"]  # export lists decision, not private notes
    assert "decision: keep" in report.json()["content"]
    engine.dispose()


def test_persistent_audit_reports_storage_blocker(monkeypatch):
    from precedent.settings import settings

    monkeypatch.setattr(settings, "database_url", "")
    response = client.post("/api/v1/audits", json={"text": "556 U.S. 662"})
    assert response.status_code == 503


def test_ambiguous_candidate_requires_explicit_manual_selection(monkeypatch, tmp_path):
    from sqlalchemy import create_engine

    from precedent.db import Base
    from precedent.settings import settings

    url = f"sqlite:///{tmp_path / 'manual.sqlite'}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    monkeypatch.setattr(settings, "database_url", url)
    monkeypatch.setattr(settings, "enable_external_citation_lookup", True)

    async def fake_lookup(_text):
        return [{"status": 300, "clusters": [
            {"id": 11, "case_name": "Candidate One"},
            {"id": 22, "case_name": "Candidate Two"},
        ]}]

    monkeypatch.setattr("services.api.main.lookup_citations", fake_lookup)
    created = client.post("/api/v1/audits", json={"text": "556 U.S. 662"}).json()
    refreshed = client.post(f"/api/v1/audits/{created['id']}/refresh")
    assert refreshed.json()["citations"][0]["resolution_status"] == "ambiguous"
    finding = client.get(f"/api/v1/audits/{created['id']}/findings").json()[0]
    rejected = client.post(
        f"/api/v1/audits/{created['id']}/citations/{finding['id']}/resolve",
        json={"cluster_id": 99},
    )
    assert rejected.status_code == 422
    selected = client.post(
        f"/api/v1/audits/{created['id']}/citations/{finding['id']}/resolve",
        json={"cluster_id": 22},
    )
    assert selected.status_code == 200
    assert selected.json()["resolution_status"] == "manually_resolved"
    assert client.get(f"/api/v1/audits/{created['id']}/findings").json()[0]["selected_cluster_id"] == 22
    engine.dispose()


def test_empty_catalog_and_watchlists_report_only_persisted_records(monkeypatch, tmp_path):
    from sqlalchemy import create_engine

    from precedent.db import Base
    from precedent.settings import settings

    url = f"sqlite:///{tmp_path / 'catalog.sqlite'}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    monkeypatch.setattr(settings, "database_url", url)
    assert client.get("/api/v1/cases").json() == []
    results = client.post("/api/v1/search", json={"query": "unseeded"}).json()
    assert results["corpus_indexed"] is False
    assert results["results"] == []
    assert client.get("/api/v1/courts").json() == []

    created = client.post("/api/v1/watchlists", json={"name": "Section 1983 review"})
    assert created.status_code == 201
    assert client.get("/api/v1/watchlists").json()[0]["name"] == "Section 1983 review"
    engine.dispose()


def test_unavailable_database_returns_503_with_cors(monkeypatch):
    from sqlalchemy.exc import OperationalError

    from precedent.settings import settings

    monkeypatch.setattr(settings, "database_url", "sqlite:///nonexistent")

    def broken_session_factory():
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    monkeypatch.setattr("services.api.main._session_factory", broken_session_factory)
    response = client.get("/api/v1/audits", headers={"Origin": "http://localhost:3000"})
    assert response.status_code == 503
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"
