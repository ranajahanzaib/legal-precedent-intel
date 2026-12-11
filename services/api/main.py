import hashlib
from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from precedent.citations.extract import extract_citations, get_citations
from precedent.courtlistener.client import CourtListenerError, lookup_citations
from precedent.db import make_engine, session_factory
from precedent.models import (
    Alert,
    BriefAudit,
    BriefCitation,
    CitationMention,
    CitationResolutionAttempt,
    Court,
    DatasetSnapshot,
    IngestionJob,
    Opinion,
    OpinionCluster,
    PrecedentRelationship,
    ResearchWorkspace,
    ReviewDecision,
    TreatmentEvent,
    Watchlist,
    WatchlistCase,
)
from precedent.settings import settings
from precedent.treatment.rules import classify_passage
from services.worker.tasks import inspect_snapshot

app = FastAPI(
    title="Precedent API",
    version="0.1.0",
    description="Evidence-first citation research; not legal advice.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip() for origin in settings.cors_allowed_origins.split(",") if origin.strip()
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(SQLAlchemyError)
def handle_database_error(_request: Request, _exc: SQLAlchemyError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": "Database is unavailable"})


class TextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=settings.max_input_characters)
    jurisdiction: str = "ca9"
    as_of_date: date = Field(default_factory=date.today)


class AuditRequest(TextRequest):
    title: str | None = Field(default=None, max_length=255)


class DecisionRequest(BaseModel):
    citation_id: str
    decision: str = Field(pattern="^(keep|drop|replace|investigate|pending)$")
    reason: str | None = Field(default=None, max_length=4000)


class CandidateSelectionRequest(BaseModel):
    cluster_id: int


class IngestionRequest(BaseModel):
    kind: str = Field(default="snapshot_metadata", pattern="^snapshot_metadata$")
    snapshot: str = "2026-06-30"


class ReportRequest(BaseModel):
    audit_id: str
    format: str = Field(default="json", pattern="^(json|markdown|csv)$")


class WatchlistRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class WatchlistCaseRequest(BaseModel):
    cluster_id: int
    proposition: str | None = Field(default=None, max_length=4000)


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    court: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    limit: int = Field(default=20, ge=1, le=100)


class CompareRequest(BaseModel):
    cluster_ids: list[int] = Field(min_length=2, max_length=4)
    as_of_date: date | None = None


def _session_factory():
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="Persistent storage is unavailable; configure DATABASE_URL")
    try:
        return session_factory(make_engine())
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc


@app.get("/api/v1/health")
def health():
    database = "not_configured"
    if settings.database_url:
        try:
            with make_engine().connect() as connection:
                connection.exec_driver_sql("SELECT 1")
            database = "ok"
        except SQLAlchemyError:
            database = "unavailable"
    return {
        "status": "ok",
        "citation_parser": "eyecite" if get_citations else "regex-fallback",
        "provider_configured": bool(settings.provider_token),
        "database": database,
    }


@app.get("/api/v1/coverage")
def coverage():
    indexed_opinions = None
    indexed_clusters = None
    start_date = end_date = None
    corpus_status = "not_ingested"
    if settings.database_url:
        try:
            factory = session_factory(make_engine())
            with factory() as session:
                indexed_opinions = session.query(func.count(Opinion.id)).scalar() or 0
                indexed_clusters = session.query(func.count(OpinionCluster.id)).scalar() or 0
                start_date, end_date = session.query(
                    func.min(OpinionCluster.date_filed), func.max(OpinionCluster.date_filed)
                ).one()
                corpus_status = "partially_indexed" if indexed_opinions or indexed_clusters else "not_ingested"
        except SQLAlchemyError:
            corpus_status = "storage_unavailable"
    return {
        "provider": "CourtListener",
        "provider_configured": bool(settings.provider_token),
        "external_lookup_enabled": settings.enable_external_citation_lookup,
        "primary_corpus": {
            "court": settings.default_court,
            "start_date": str(settings.default_start_date),
            "end_date": str(settings.default_end_date),
            "target_opinions": settings.max_primary_opinions,
            "indexed_opinions": indexed_opinions,
            "indexed_clusters": indexed_clusters,
            "date_coverage": {"from": start_date, "to": end_date},
            "status": corpus_status,
        },
        "snapshot": str(settings.dataset_snapshot_date),
        "coverage_note": "Counts reflect imported local records only. Missing dates or opinions indicate incomplete coverage; no corpus completeness is implied.",
    }


@app.post("/api/v1/citations/extract")
def extract(request: TextRequest):
    return {
        "citations": extract_citations(request.text),
        "jurisdiction": request.jurisdiction,
        "as_of_date": request.as_of_date,
        "persistence": "not_stored",
    }


@app.post("/api/v1/citations/resolve")
async def resolve(request: TextRequest):
    citations = extract_citations(request.text)
    if not settings.enable_external_citation_lookup:
        return {
            "citations": [
                {**citation, "resolution_status": "unresolved", "candidates": []}
                for citation in citations
            ],
            "resolution": "disabled",
            "provider": None,
            "persistence": "not_stored",
        }
    try:
        # Send only the extracted citation strings. User brief text and context stay local.
        remote_by_text = {}
        for citation in citations:
            citation_text = citation["text"]
            if citation_text not in remote_by_text:
                if len(remote_by_text) >= settings.api_request_budget:
                    continue
                payload = await lookup_citations(citation_text)
                remote_by_text[citation_text] = payload[0] if payload else None
    except CourtListenerError as exc:
        return {
            "citations": citations,
            "resolution": "unavailable",
            "detail": str(exc),
            "provider": "CourtListener",
        }
    results = []
    for citation in citations:
        source = remote_by_text.get(citation["text"])
        if source is None:
            # Keep unmatched parser/API occurrences unresolved; never fuzzy-assign a case.
            results.append({**citation, "resolution_status": "unresolved", "candidates": [],
                            "detail": "Citation lookup request budget reached" if citation["text"] not in remote_by_text else None})
            continue
        status = source.get("status")
        candidates = source.get("clusters", [])
        label = (
            "exact_match"
            if status == 200 and len(candidates) == 1
            else "ambiguous"
            if status == 300 or len(candidates) > 1
            else "unresolved"
        )
        results.append(
            {
                **citation,
                "resolution_status": label,
                "candidates": candidates,
                "provider_status": status,
                "provider_error": source.get("error_message"),
            }
        )
    return {
        "citations": results,
        "provider": "CourtListener",
        "as_of_date": request.as_of_date,
        "persistence": "not_stored",
    }


@app.post("/api/v1/audits", status_code=201)
def create_audit(request: AuditRequest):
    factory = _session_factory()
    citations = extract_citations(request.text)
    audit_id = str(uuid4())
    now = datetime.now(UTC)
    with factory.begin() as session:
        workspace = session.query(ResearchWorkspace).order_by(ResearchWorkspace.created_at).first()
        if workspace is None:
            workspace = ResearchWorkspace(name="Personal research")
            session.add(workspace)
            session.flush()
        audit = BriefAudit(
            id=audit_id, workspace_id=workspace.id, title=request.title,
            jurisdiction=request.jurisdiction, as_of_date=request.as_of_date,
            source_text_hash=hashlib.sha256(request.text.encode("utf-8")).hexdigest(),
            status="created", expires_at=now + timedelta(days=settings.brief_retention_days or 30),
        )
        session.add(audit)
        for citation in citations:
            session.add(BriefCitation(
                audit_id=audit_id, citation_key=str(citation["start"]),
                    text=citation["text"], start_offset=citation["start"],
                end_offset=citation["end"], context=citation["context"],
                resolution_status="unresolved", candidate_data=[],
            ))
    return {"id": audit_id, "title": request.title, "jurisdiction": request.jurisdiction,
            "as_of_date": request.as_of_date, "status": "created", "citation_count": len(citations),
            "source_text_retained": False, "retention_days": settings.brief_retention_days}


@app.get("/api/v1/audits")
def list_audits(limit: int = 50, offset: int = 0):
    factory = _session_factory()
    with factory() as session:
        rows = session.query(BriefAudit).order_by(BriefAudit.created_at.desc()).offset(offset).limit(min(limit, 100)).all()
        return [{"id": row.id, "title": row.title, "jurisdiction": row.jurisdiction,
                 "as_of_date": row.as_of_date, "status": row.status, "created_at": row.created_at}
                for row in rows]


@app.get("/api/v1/audits/{audit_id}")
def get_audit(audit_id: str):
    factory = _session_factory()
    with factory() as session:
        row = session.get(BriefAudit, audit_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Audit not found")
        return {"id": row.id, "title": row.title, "jurisdiction": row.jurisdiction,
                "as_of_date": row.as_of_date, "status": row.status,
                "created_at": row.created_at, "expires_at": row.expires_at}


@app.get("/api/v1/audits/{audit_id}/findings")
def audit_findings(audit_id: str):
    factory = _session_factory()
    with factory() as session:
        audit = session.get(BriefAudit, audit_id)
        if audit is None:
            raise HTTPException(status_code=404, detail="Audit not found")
        citations = session.query(BriefCitation).filter_by(audit_id=audit_id).order_by(BriefCitation.start_offset).all()
        decisions = {item.citation_id: item for item in session.query(ReviewDecision).filter_by(audit_id=audit_id)}
        return [{"id": row.id, "citation": row.text, "start": row.start_offset,
                 "end": row.end_offset, "context": row.context,
                 "resolution_status": row.resolution_status, "candidates": row.candidate_data,
                 "selected_cluster_id": row.selected_cluster_id,
                 "proposition": row.proposition,
                 "decision": decisions[row.id].decision if row.id in decisions else "pending"}
                for row in citations]


@app.post("/api/v1/audits/{audit_id}/citations/{citation_id}/resolve")
def select_citation_candidate(audit_id: str, citation_id: str, request: CandidateSelectionRequest):
    factory = _session_factory()
    with factory.begin() as session:
        if not session.get(BriefAudit, audit_id):
            raise HTTPException(status_code=404, detail="Audit not found")
        citation = session.get(BriefCitation, citation_id)
        if citation is None or citation.audit_id != audit_id:
            raise HTTPException(status_code=404, detail="Citation not found in this audit")
        selected = next((item for item in citation.candidate_data
                         if item.get("id") == request.cluster_id), None)
        if selected is None:
            raise HTTPException(status_code=422, detail="Selected candidate is not among the provider results")
        citation.selected_cluster_id = request.cluster_id
        citation.resolution_status = "manually_resolved"
    return {"citation_id": citation_id, "cluster_id": request.cluster_id,
            "resolution_status": "manually_resolved"}


@app.post("/api/v1/audits/{audit_id}/refresh")
async def refresh_audit(audit_id: str):
    factory = _session_factory()
    with factory() as session:
        audit = session.get(BriefAudit, audit_id)
        if audit is None:
            raise HTTPException(status_code=404, detail="Audit not found")
        citations = session.query(BriefCitation).filter_by(audit_id=audit_id).order_by(BriefCitation.start_offset).all()
        citation_data = [(row.id, row.text) for row in citations]
    results = []
    lookup_cache: dict[str, tuple[list[dict], str | None]] = {}
    for citation_id, citation_text in citation_data:
        if citation_text in lookup_cache:
            payload, error = lookup_cache[citation_text]
        elif not settings.enable_external_citation_lookup:
            payload, error = [], None
            lookup_cache[citation_text] = (payload, error)
        elif len(lookup_cache) >= settings.api_request_budget:
            payload, error = [], "Citation lookup request budget reached"
        else:
            try:
                payload = await lookup_citations(citation_text)
                error = None
            except CourtListenerError as exc:
                payload, error = [], str(exc)
            lookup_cache[citation_text] = (payload, error)
        source = payload[0] if payload else None
        candidates = source.get("clusters", []) if source else []
        status = source.get("status") if source else None
        resolution = "exact_match" if status == 200 and len(candidates) == 1 else (
            "ambiguous" if status == 300 or len(candidates) > 1 else (
                "unavailable" if error and error != "Citation lookup request budget reached" else "unresolved"))
        if source and source.get("error_message"):
            error = source["error_message"]
        with factory.begin() as session:
            citation = session.get(BriefCitation, citation_id)
            if citation:
                citation.candidate_data = candidates
                citation.resolution_status = resolution
                session.add(CitationResolutionAttempt(
                    brief_citation_id=citation_id,
                    provider="CourtListener",
                    status=resolution,
                    candidate_data=candidates,
                    error_code="lookup_error" if error else None,
                ))
        results.append({"id": citation_id, "text": citation_text,
                        "resolution_status": resolution, "candidates": candidates, "detail": error})
    return {"audit_id": audit_id, "citations": results,
            "provider": "CourtListener" if settings.enable_external_citation_lookup else None,
            "persistence": "stored"}


@app.post("/api/v1/audits/{audit_id}/decisions")
def record_decision(audit_id: str, request: DecisionRequest):
    factory = _session_factory()
    with factory.begin() as session:
        if session.get(BriefAudit, audit_id) is None:
            raise HTTPException(status_code=404, detail="Audit not found")
        citation = session.get(BriefCitation, request.citation_id)
        if citation is None or citation.audit_id != audit_id:
            raise HTTPException(status_code=404, detail="Citation not found in this audit")
        decision = session.query(ReviewDecision).filter_by(citation_id=citation.id).one_or_none()
        if decision is None:
            decision = ReviewDecision(audit_id=audit_id, citation_id=citation.id,
                                      decision=request.decision, reason=request.reason)
            session.add(decision)
        else:
            decision.decision = request.decision
            decision.reason = request.reason
    return {"citation_id": request.citation_id, "decision": request.decision,
            "reason": request.reason, "recorded": True}


@app.get("/api/v1/ingestion/jobs")
def ingestion_jobs(limit: int = 50):
    factory = _session_factory()
    with factory() as session:
        return [{"id": job.id, "kind": job.kind, "status": job.status,
                 "progress": job.progress, "error": job.error, "created_at": job.created_at}
                for job in session.query(IngestionJob).order_by(IngestionJob.created_at.desc()).limit(min(limit, 100))]


@app.get("/api/v1/datasets")
def list_datasets(limit: int = 50):
    factory = _session_factory()
    with factory() as session:
        return [{"id": item.id, "source_url": item.source_url,
                 "snapshot_date": item.snapshot_date, "retrieved_at": item.retrieved_at,
                 "sha256": item.sha256, "status": item.status,
                 "records_scanned": item.records_scanned,
                 "records_imported": item.records_imported,
                 "records_rejected": item.records_rejected}
                for item in session.query(DatasetSnapshot).order_by(
                    DatasetSnapshot.snapshot_date.desc()).limit(min(max(limit, 1), 200))]


@app.get("/api/v1/datasets/{dataset_id}/manifest")
def get_dataset_manifest(dataset_id: str):
    factory = _session_factory()
    with factory() as session:
        item = session.get(DatasetSnapshot, dataset_id)
        if not item:
            raise HTTPException(status_code=404, detail="Dataset snapshot not found")
        return {"id": item.id, "source_url": item.source_url,
                "snapshot_date": item.snapshot_date, "retrieved_at": item.retrieved_at,
                "sha256": item.sha256, "status": item.status,
                "records_scanned": item.records_scanned,
                "records_imported": item.records_imported,
                "records_rejected": item.records_rejected,
                "manifest": item.manifest}


@app.post("/api/v1/ingestion/jobs", status_code=202)
def start_ingestion(request: IngestionRequest):
    factory = _session_factory()
    job_id = str(uuid4())
    try:
        with factory.begin() as session:
            session.add(IngestionJob(id=job_id, kind=request.kind, status="queued",
                                     progress={"stage": "queued", "snapshot": request.snapshot}))
        inspect_snapshot.delay(job_id, request.snapshot)
    except Exception as exc:
        # Keep job marked failed if queue dispatch fails; never report a queued job as started.
        with factory.begin() as session:
            job = session.get(IngestionJob, job_id)
            if job:
                job.status = "failed"
                job.error = "Background queue unavailable; start Redis and the worker"
        raise HTTPException(status_code=503, detail="Background queue unavailable; start Redis and the worker") from exc
    return {"id": job_id, "status": "queued", "stage": "metadata_discovery"}


@app.get("/api/v1/ingestion/jobs/{job_id}/events")
def ingestion_job_events(job_id: str):
    factory = _session_factory()
    with factory() as session:
        job = session.get(IngestionJob, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Ingestion job not found")
        return {"id": job.id, "status": job.status, "progress": job.progress,
                "error": job.error, "updated_at": job.updated_at}


@app.get("/api/v1/courts")
def list_supported_courts(limit: int = 100):
    factory = _session_factory()
    with factory() as session:
        courts = session.query(Court).order_by(Court.name).limit(min(max(limit, 1), 500)).all()
        return [{"id": court.id, "name": court.name, "jurisdiction": court.jurisdiction,
                 "source_url": court.source_url} for court in courts]


@app.get("/api/v1/courts/{court_id}")
def get_court(court_id: str):
    from precedent.models import Court

    factory = _session_factory()
    with factory() as session:
        court = session.get(Court, court_id)
        if not court:
            raise HTTPException(status_code=404, detail="Court is not in the imported directory")
        count = session.query(func.count(OpinionCluster.id)).filter_by(court_id=court_id).scalar() or 0
        return {"id": court.id, "name": court.name, "jurisdiction": court.jurisdiction,
                "source_url": court.source_url, "indexed_clusters": count,
                "coverage_status": "partially_indexed" if count else "directory_only"}


@app.get("/api/v1/courts/{court_id}/coverage")
def court_coverage(court_id: str):
    from precedent.models import Court

    factory = _session_factory()
    with factory() as session:
        if not session.get(Court, court_id):
            raise HTTPException(status_code=404, detail="Court is not in the imported directory")
        row = session.query(func.min(OpinionCluster.date_filed), func.max(OpinionCluster.date_filed),
                            func.count(OpinionCluster.id)).filter_by(court_id=court_id).one()
        return {"court_id": court_id, "indexed_clusters": row[2],
                "date_from": row[0], "date_to": row[1], "corpus_complete": False}


@app.get("/api/v1/cases")
def list_cases(court: str | None = None, limit: int = 50, offset: int = 0):
    factory = _session_factory()
    with factory() as session:
        query = session.query(OpinionCluster)
        if court:
            query = query.filter_by(court_id=court)
        rows = query.order_by(OpinionCluster.date_filed.desc().nullslast()).offset(offset).limit(min(max(limit, 1), 100)).all()
        return [{"id": row.id, "case_name": row.case_name, "court_id": row.court_id,
                 "date_filed": row.date_filed, "precedential_status": row.precedential_status,
                 "source_url": row.source_url} for row in rows]


@app.get("/api/v1/cases/{cluster_id}")
def get_case(cluster_id: int):
    factory = _session_factory()
    with factory() as session:
        row = session.get(OpinionCluster, cluster_id)
        if not row:
            raise HTTPException(status_code=404, detail="Case cluster not found")
        opinions = session.query(Opinion).filter_by(cluster_id=cluster_id).all()
        return {"id": row.id, "case_name": row.case_name, "court_id": row.court_id,
                "date_filed": row.date_filed, "precedential_status": row.precedential_status,
                "source_url": row.source_url, "opinions": [{"id": opinion.id,
                "opinion_type": opinion.opinion_type, "source_url": opinion.source_url,
                "text_available": bool(opinion.text)} for opinion in opinions],
                "treatment_assessment": "insufficient_evidence"}


@app.get("/api/v1/cases/{cluster_id}/opinions")
def case_opinions(cluster_id: int):
    factory = _session_factory()
    with factory() as session:
        if not session.get(OpinionCluster, cluster_id):
            raise HTTPException(status_code=404, detail="Case cluster not found")
        rows = session.query(Opinion).filter_by(cluster_id=cluster_id).all()
        return [{"id": row.id, "opinion_type": row.opinion_type,
                 "author_id": row.author_id, "text": row.text, "source_url": row.source_url} for row in rows]


@app.get("/api/v1/cases/{cluster_id}/treatments")
def case_treatments(cluster_id: int, limit: int = 100):
    factory = _session_factory()
    with factory() as session:
        if not session.get(OpinionCluster, cluster_id):
            raise HTTPException(status_code=404, detail="Case cluster not found")
        opinion_ids = [item.id for item in session.query(Opinion.id).filter_by(cluster_id=cluster_id)]
        events = session.query(TreatmentEvent).filter(TreatmentEvent.cited_opinion_id.in_(opinion_ids)).order_by(
            TreatmentEvent.decision_date.desc().nullslast()).limit(min(max(limit, 1), 500)).all() if opinion_ids else []
        return [{"id": event.id, "category": event.category, "speaker": event.speaker,
                 "opinion_type": event.opinion_type, "passage": event.passage,
                 "source_url": event.source_url, "decision_date": event.decision_date,
                 "confidence": event.confidence} for event in events]


@app.get("/api/v1/cases/{cluster_id}/history")
def case_history(cluster_id: int):
    from precedent.models import DirectCaseHistory

    factory = _session_factory()
    with factory() as session:
        if not session.get(OpinionCluster, cluster_id):
            raise HTTPException(status_code=404, detail="Case cluster not found")
        events = session.query(DirectCaseHistory).filter(
            (DirectCaseHistory.parent_cluster_id == cluster_id) |
            (DirectCaseHistory.related_cluster_id == cluster_id)
        ).order_by(DirectCaseHistory.decision_date.desc().nullslast()).all()
        return [{"id": event.id, "event_type": event.event_type,
                 "decision_date": event.decision_date, "evidence_url": event.evidence_url,
                 "evidence_text": event.evidence_text, "verified": event.verified} for event in events]


@app.get("/api/v1/cases/{cluster_id}/citations")
def case_citations(cluster_id: int, direction: str = "both", limit: int = 100):
    if direction not in {"both", "incoming", "outgoing"}:
        raise HTTPException(status_code=422, detail="direction must be both, incoming, or outgoing")
    factory = _session_factory()
    with factory() as session:
        if not session.get(OpinionCluster, cluster_id):
            raise HTTPException(status_code=404, detail="Case cluster not found")
        opinion_ids = [item.id for item in session.query(Opinion.id).filter_by(cluster_id=cluster_id)]
        if not opinion_ids:
            return {"cluster_id": cluster_id, "edges": [], "coverage": "no_opinions_indexed"}
        query = session.query(CitationMention)
        if direction == "incoming":
            query = query.filter(CitationMention.cited_opinion_id.in_(opinion_ids))
        elif direction == "outgoing":
            query = query.filter(CitationMention.citing_opinion_id.in_(opinion_ids))
        else:
            query = query.filter((CitationMention.cited_opinion_id.in_(opinion_ids)) |
                                 (CitationMention.citing_opinion_id.in_(opinion_ids)))
        rows = query.limit(min(max(limit, 1), 500)).all()
        return {"cluster_id": cluster_id, "edges": [{"citing_opinion_id": row.citing_opinion_id,
                 "cited_opinion_id": row.cited_opinion_id, "citation_text": row.citation_text,
                 "resolution_status": row.resolution_status, "context": row.context,
                 "source_url": row.source_url} for row in rows],
                "coverage": "partial_indexed_mentions"}


@app.get("/api/v1/cases/{cluster_id}/graph")
def case_graph(cluster_id: int, limit: int = 100):
    factory = _session_factory()
    with factory() as session:
        if not session.get(OpinionCluster, cluster_id):
            raise HTTPException(status_code=404, detail="Case cluster not found")
        opinion_ids = [item.id for item in session.query(Opinion.id).filter_by(cluster_id=cluster_id)]
        if not opinion_ids:
            return {"nodes": [], "edges": [], "status": "no_opinions_indexed"}
        edges = session.query(PrecedentRelationship).filter(
            (PrecedentRelationship.cited_opinion_id.in_(opinion_ids)) |
            (PrecedentRelationship.citing_opinion_id.in_(opinion_ids))
        ).limit(min(max(limit, 1), 500)).all()
        neighbor_ids = {edge.cited_opinion_id for edge in edges} | {edge.citing_opinion_id for edge in edges}
        opinions = session.query(Opinion).filter(Opinion.id.in_(neighbor_ids)).all()
        clusters = session.query(OpinionCluster).filter(
            OpinionCluster.id.in_([row.cluster_id for row in opinions])
        ).all()
        cluster_by_id = {row.id: row for row in clusters}
        nodes = [{"opinion_id": opinion.id, "cluster_id": opinion.cluster_id,
                  "case_name": cluster_by_id[opinion.cluster_id].case_name if opinion.cluster_id in cluster_by_id else None,
                  "court_id": cluster_by_id[opinion.cluster_id].court_id if opinion.cluster_id in cluster_by_id else None}
                 for opinion in opinions]
        return {"nodes": nodes, "edges": [{"citing_opinion_id": edge.citing_opinion_id,
                 "cited_opinion_id": edge.cited_opinion_id, "relationship": edge.relationship,
                 "direct": edge.direct} for edge in edges], "status": "indexed_neighborhood",
                "limit": min(max(limit, 1), 500)}


@app.post("/api/v1/search")
def search_cases(request: SearchRequest):
    factory = _session_factory()
    with factory() as session:
        query = session.query(OpinionCluster).filter(OpinionCluster.case_name.ilike(f"%{request.query}%"))
        if request.court:
            query = query.filter(OpinionCluster.court_id == request.court)
        if request.date_from:
            query = query.filter(OpinionCluster.date_filed >= request.date_from)
        if request.date_to:
            query = query.filter(OpinionCluster.date_filed <= request.date_to)
        rows = query.order_by(OpinionCluster.date_filed.desc().nullslast()).limit(request.limit).all()
        corpus_indexed = (session.query(func.count(OpinionCluster.id)).scalar() or 0) > 0
        return {"mode": "case_name_lexical", "corpus_indexed": corpus_indexed,
                "results": [{"id": row.id, "case_name": row.case_name,
                             "court_id": row.court_id, "date_filed": row.date_filed,
                             "source_url": row.source_url} for row in rows],
                "coverage_note": "Search is limited to indexed case names; opinion full text and semantic retrieval are not enabled."}


@app.post("/api/v1/compare")
def compare_cases(request: CompareRequest):
    factory = _session_factory()
    with factory() as session:
        clusters = session.query(OpinionCluster).filter(
            OpinionCluster.id.in_(set(request.cluster_ids))
        ).all()
        by_id = {cluster.id: cluster for cluster in clusters}
        missing = [cluster_id for cluster_id in request.cluster_ids if cluster_id not in by_id]
        if missing:
            raise HTTPException(status_code=404, detail={"missing_cluster_ids": missing})
        output = []
        for cluster_id in request.cluster_ids:
            cluster = by_id[cluster_id]
            opinions = session.query(Opinion).filter_by(cluster_id=cluster_id).all()
            opinion_ids = [opinion.id for opinion in opinions]
            treatment_rows = []
            if opinion_ids:
                treatments = session.query(TreatmentEvent).filter(
                    TreatmentEvent.cited_opinion_id.in_(opinion_ids)
                )
                if request.as_of_date:
                    treatments = treatments.filter(TreatmentEvent.decision_date <= request.as_of_date)
                treatment_rows = treatments.order_by(
                    TreatmentEvent.decision_date.desc().nullslast()
                ).limit(100).all()
            output.append({"id": cluster.id, "case_name": cluster.case_name,
                           "court_id": cluster.court_id, "date_filed": cluster.date_filed,
                           "precedential_status": cluster.precedential_status,
                           "source_url": cluster.source_url,
                           "opinions": [{"id": opinion.id, "type": opinion.opinion_type,
                                         "text_available": bool(opinion.text)} for opinion in opinions],
                           "treatments": [{"category": event.category, "passage": event.passage,
                                           "source_url": event.source_url,
                                           "decision_date": event.decision_date} for event in treatment_rows],
                           "assessment": "insufficient_evidence" if not treatment_rows else "observed_evidence_requires_review"})
        return {"as_of_date": request.as_of_date, "cases": output,
                "comparison_scope": "Indexed metadata and stored treatment passages only. Similarity or recency does not establish authority."}


@app.get("/api/v1/watchlists")
def list_watchlists():
    factory = _session_factory()
    with factory() as session:
        return [{"id": item.id, "name": item.name, "workspace_id": item.workspace_id,
                 "created_at": item.created_at} for item in session.query(Watchlist).order_by(Watchlist.created_at.desc())]


@app.post("/api/v1/watchlists", status_code=201)
def create_watchlist(request: WatchlistRequest):
    factory = _session_factory()
    with factory.begin() as session:
        workspace = session.query(ResearchWorkspace).order_by(ResearchWorkspace.created_at).first()
        if not workspace:
            workspace = ResearchWorkspace(name="Personal research")
            session.add(workspace)
            session.flush()
        item = Watchlist(workspace_id=workspace.id, name=request.name)
        session.add(item)
        session.flush()
        return {"id": item.id, "name": item.name, "workspace_id": item.workspace_id}


@app.post("/api/v1/watchlists/{watchlist_id}/cases", status_code=201)
def add_watchlist_case(watchlist_id: str, request: WatchlistCaseRequest):
    factory = _session_factory()
    with factory.begin() as session:
        if not session.get(Watchlist, watchlist_id):
            raise HTTPException(status_code=404, detail="Watchlist not found")
        if not session.get(OpinionCluster, request.cluster_id):
            raise HTTPException(status_code=404, detail="Case cluster not found")
        current = session.get(WatchlistCase, (watchlist_id, request.cluster_id))
        if not current:
            session.add(WatchlistCase(watchlist_id=watchlist_id, cluster_id=request.cluster_id,
                                      proposition=request.proposition))
    return {"watchlist_id": watchlist_id, "cluster_id": request.cluster_id, "added": True}


@app.delete("/api/v1/watchlists/{watchlist_id}/cases/{cluster_id}")
def remove_watchlist_case(watchlist_id: str, cluster_id: int):
    factory = _session_factory()
    with factory.begin() as session:
        current = session.get(WatchlistCase, (watchlist_id, cluster_id))
        if not current:
            raise HTTPException(status_code=404, detail="Watchlist case not found")
        session.delete(current)
    return {"watchlist_id": watchlist_id, "cluster_id": cluster_id, "removed": True}


@app.get("/api/v1/alerts")
def list_alerts(limit: int = 100):
    factory = _session_factory()
    with factory() as session:
        return [{"id": item.id, "watchlist_id": item.watchlist_id, "cluster_id": item.cluster_id,
                 "event_type": item.event_type, "evidence_event_id": item.evidence_event_id,
                 "detected_at": item.detected_at, "acknowledged_at": item.acknowledged_at,
                 "previous_state": item.previous_state, "current_state": item.current_state}
                for item in session.query(Alert).order_by(Alert.detected_at.desc()).limit(min(max(limit, 1), 500))]


@app.post("/api/v1/alerts/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: str):
    factory = _session_factory()
    with factory.begin() as session:
        item = session.get(Alert, alert_id)
        if not item:
            raise HTTPException(status_code=404, detail="Alert not found")
        item.acknowledged_at = datetime.now(UTC)
    return {"id": alert_id, "acknowledged": True}


@app.post("/api/v1/reports")
def create_report(request: ReportRequest):
    factory = _session_factory()
    with factory() as session:
        audit = session.get(BriefAudit, request.audit_id)
        if not audit:
            raise HTTPException(status_code=404, detail="Audit not found")
        citations = session.query(BriefCitation).filter_by(audit_id=audit.id).order_by(BriefCitation.start_offset).all()
        decisions = {item.citation_id: item for item in session.query(ReviewDecision).filter_by(audit_id=audit.id)}
        rows = [{"citation": item.text, "resolution": item.resolution_status,
                 "candidates": item.candidate_data,
                 "decision": decisions[item.id].decision if item.id in decisions else "pending",
                 "reason": decisions[item.id].reason if item.id in decisions else None}
                for item in citations]
        metadata = {"audit_id": audit.id, "title": audit.title,
                    "jurisdiction": audit.jurisdiction, "as_of_date": str(audit.as_of_date),
                    "created_at": str(audit.created_at), "findings": rows,
                    "dataset_scope": "No local opinion corpus currently ingested.",
                    "disclaimer": "Findings may be incomplete and require independent legal verification."}
    if request.format == "json":
        return {"format": "json", "report": metadata}
    if request.format == "csv":
        import csv
        import io
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=["citation", "resolution", "decision", "reason"])
        writer.writeheader()
        writer.writerows([{k: item[k] for k in writer.fieldnames} for item in metadata["findings"]])
        return {"format": "csv", "content": output.getvalue(), "metadata": {k: v for k, v in metadata.items() if k != "findings"}}
    lines = ["# Citation audit", "", f"Audit: `{metadata['audit_id']}`",
             f"Jurisdiction: {metadata['jurisdiction']} · As of: {metadata['as_of_date']}", "",
             "## Citation inventory", ""]
    for item in rows:
        lines.extend([f"- **{item['citation']}** — {item['resolution']}; decision: {item['decision']}"])
        for candidate in item["candidates"]:
            url = candidate.get("absolute_url")
            name = candidate.get("case_name", "CourtListener candidate")
            lines.append(f"  - [{name}]({url})" if url else f"  - {name} (source URL unavailable)")
    lines.extend(["", metadata["dataset_scope"], "", metadata["disclaimer"]])
    return {"format": "markdown", "content": "\n".join(lines), "metadata": {k: v for k, v in metadata.items() if k != "findings"}}


@app.post("/api/v1/treatments/classify")
def classify(request: TextRequest):
    return classify_passage(request.text)
