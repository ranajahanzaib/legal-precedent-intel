from fastapi.testclient import TestClient

from services.api.main import app

client = TestClient(app)


def test_health_and_coverage_are_explicit_about_missing_corpus():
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
