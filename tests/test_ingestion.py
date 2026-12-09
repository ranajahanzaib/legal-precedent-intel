import bz2
from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from precedent.ingestion.bulk import IngestionError, stream_cluster_rows
from precedent.ingestion.clusters import ingest_clusters


def test_cluster_csv_streams_in_bounded_chunks(tmp_path):
    source = tmp_path / "clusters.csv.bz2"
    source.write_bytes(bz2.compress(b'id,date_filed,case_name,docket_id\n1,2020-01-01,"Example, Inc. v. State",10\n2,2021-02-03,Second v. State,20\n'))
    chunks = list(stream_cluster_rows(source, chunk_size=1))
    assert len(chunks) == 2
    assert chunks[0][0]["case_name"] == "Example, Inc. v. State"
    assert chunks[1][0]["id"] == "2"


def test_cluster_csv_schema_drift_is_rejected(tmp_path):
    source = tmp_path / "bad.csv.bz2"
    source.write_bytes(bz2.compress(b"cluster_id,case_name\n1,Example\n"))
    with pytest.raises(IngestionError, match="schema missing required fields"):
        list(stream_cluster_rows(source))


def test_cluster_import_resolves_court_from_docket_and_is_idempotent(monkeypatch, tmp_path):
    from precedent.db import Base
    from precedent.models import Court, Docket, OpinionCluster
    from precedent.settings import settings

    source = tmp_path / "clusters.csv.bz2"
    source.write_bytes(bz2.compress(b"id,date_filed,case_name,docket_id\n101,2020-01-01,Example v State,17\n"))
    database_url = f"sqlite:///{tmp_path / 'ingestion.sqlite'}"
    engine = create_engine(database_url)
    Base.metadata.create_all(engine)
    monkeypatch.setattr(settings, "database_url", database_url)
    with Session(engine) as session, session.begin():
        session.add(Court(id="ca9", name="U.S. Court of Appeals for the Ninth Circuit"))

    calls = []

    async def fake_resolve(docket_ids, request_limit):
        calls.extend(docket_ids[:request_limit])
        return ([{"id": 17, "court": "ca9", "case_name": "Example v State",
                  "docket_number": "20-1", "absolute_url": "https://example.invalid/docket/17"}], 1)

    monkeypatch.setattr("precedent.ingestion.clusters.resolve_dockets", fake_resolve)
    first = ingest_clusters(source, "ca9", date(2020, 1, 1), date(2026, 12, 31), 5000,
                            request_budget=5)
    second = ingest_clusters(source, "ca9", date(2020, 1, 1), date(2026, 12, 31), 5000,
                             request_budget=5)
    with Session(engine) as session:
        assert session.get(Docket, 17) is not None
        cluster = session.get(OpinionCluster, 101)
        assert cluster is not None
        assert cluster.docket_id == 17
        assert session.query(OpinionCluster).count() == 1
    assert first["records_imported"] == 1
    assert second["records_imported"] == 1
    assert calls == [17]
    engine.dispose()
