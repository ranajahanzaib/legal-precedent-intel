"""Core normalized records. Upstream IDs remain distinct for clusters and opinions."""

from datetime import date, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from precedent.db import Base


def uid() -> str:
    return str(uuid4())


class Court(Base):
    __tablename__ = "courts"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    jurisdiction: Mapped[str | None] = mapped_column(String(64))
    court_type: Mapped[str | None] = mapped_column(String(64))
    parent_id: Mapped[str | None] = mapped_column(ForeignKey("courts.id"))
    source_url: Mapped[str | None] = mapped_column(Text)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class OpinionCluster(Base):
    __tablename__ = "opinion_clusters"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)  # CourtListener cluster ID
    docket_id: Mapped[int | None] = mapped_column(ForeignKey("dockets.id"), index=True)
    court_id: Mapped[str | None] = mapped_column(ForeignKey("courts.id"), index=True)
    case_name: Mapped[str | None] = mapped_column(Text)
    date_filed: Mapped[date | None] = mapped_column(Date, index=True)
    precedential_status: Mapped[str | None] = mapped_column(String(64))
    source_url: Mapped[str | None] = mapped_column(Text)
    source_version: Mapped[str | None] = mapped_column(String(128))
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class Docket(Base):
    __tablename__ = "dockets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)  # CourtListener docket ID
    court_id: Mapped[str | None] = mapped_column(ForeignKey("courts.id"), index=True)
    case_name: Mapped[str | None] = mapped_column(Text)
    docket_number: Mapped[str | None] = mapped_column(String(128))
    date_filed: Mapped[date | None] = mapped_column(Date, index=True)
    source_url: Mapped[str | None] = mapped_column(Text)
    source_version: Mapped[str | None] = mapped_column(String(128))
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class Opinion(Base):
    __tablename__ = "opinions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)  # distinct from cluster ID
    cluster_id: Mapped[int] = mapped_column(ForeignKey("opinion_clusters.id"), index=True)
    opinion_type: Mapped[str | None] = mapped_column(String(64))
    author_id: Mapped[int | None] = mapped_column(Integer)
    text: Mapped[str | None] = mapped_column(Text)
    text_hash: Mapped[str | None] = mapped_column(String(64))
    source_url: Mapped[str | None] = mapped_column(Text)
    source_version: Mapped[str | None] = mapped_column(String(128))


class CitationMention(Base):
    __tablename__ = "citation_mentions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    citing_opinion_id: Mapped[int | None] = mapped_column(ForeignKey("opinions.id"), index=True)
    cited_opinion_id: Mapped[int | None] = mapped_column(ForeignKey("opinions.id"), index=True)
    citation_text: Mapped[str] = mapped_column(Text, nullable=False)
    start_offset: Mapped[int | None] = mapped_column(Integer)
    end_offset: Mapped[int | None] = mapped_column(Integer)
    context: Mapped[str | None] = mapped_column(Text)
    resolution_status: Mapped[str] = mapped_column(String(32), default="unresolved", nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text)


class TreatmentEvent(Base):
    __tablename__ = "treatment_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    citing_opinion_id: Mapped[int | None] = mapped_column(ForeignKey("opinions.id"), index=True)
    cited_opinion_id: Mapped[int | None] = mapped_column(ForeignKey("opinions.id"), index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    speaker: Mapped[str | None] = mapped_column(String(32))
    opinion_type: Mapped[str | None] = mapped_column(String(32))
    proposition: Mapped[str | None] = mapped_column(Text)
    scope: Mapped[str | None] = mapped_column(String(64))
    passage: Mapped[str] = mapped_column(Text, nullable=False)
    start_offset: Mapped[int | None] = mapped_column(Integer)
    end_offset: Mapped[int | None] = mapped_column(Integer)
    source_url: Mapped[str | None] = mapped_column(Text)
    decision_date: Mapped[date | None] = mapped_column(Date)
    method: Mapped[str] = mapped_column(String(32), default="rules", nullable=False)
    rule_version: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence: Mapped[str] = mapped_column(String(32), default="review_required", nullable=False)
    reviewed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class ResearchWorkspace(Base):
    __tablename__ = "research_workspaces"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    owner_id: Mapped[str | None] = mapped_column(String(36), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BriefAudit(Base):
    __tablename__ = "brief_audits"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("research_workspaces.id"), index=True)
    title: Mapped[str | None] = mapped_column(String(255))
    jurisdiction: Mapped[str] = mapped_column(String(64), nullable=False)
    as_of_date: Mapped[date] = mapped_column(Date, nullable=False)
    source_text_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="created", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)


class BriefCitation(Base):
    __tablename__ = "brief_citations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    audit_id: Mapped[str] = mapped_column(ForeignKey("brief_audits.id", ondelete="CASCADE"), index=True)
    citation_key: Mapped[str] = mapped_column(String(64), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    start_offset: Mapped[int] = mapped_column(Integer, nullable=False)
    end_offset: Mapped[int] = mapped_column(Integer, nullable=False)
    context: Mapped[str] = mapped_column(Text, nullable=False)
    resolution_status: Mapped[str] = mapped_column(String(32), default="unresolved", nullable=False)
    candidate_data: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    proposition: Mapped[str | None] = mapped_column(Text)
    selected_cluster_id: Mapped[int | None] = mapped_column(Integer)
    __table_args__ = (Index("ix_brief_citations_audit_span", "audit_id", "start_offset", "end_offset", unique=True),)


class ReviewDecision(Base):
    __tablename__ = "review_decisions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    audit_id: Mapped[str] = mapped_column(ForeignKey("brief_audits.id", ondelete="CASCADE"), index=True)
    citation_id: Mapped[str] = mapped_column(ForeignKey("brief_citations.id", ondelete="CASCADE"), index=True)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (UniqueConstraint("citation_id", name="uq_review_decision_citation"),)


class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    kind: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False, index=True)
    progress: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class IngestionCheckpoint(Base):
    __tablename__ = "ingestion_checkpoints"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    job_id: Mapped[str] = mapped_column(ForeignKey("ingestion_jobs.id", ondelete="CASCADE"), index=True)
    stage: Mapped[str] = mapped_column(String(64), nullable=False)
    cursor: Mapped[str | None] = mapped_column(Text)
    records_scanned: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_imported: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_rejected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class DatasetSnapshot(Base):
    __tablename__ = "dataset_snapshots"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sha256: Mapped[str | None] = mapped_column(String(64))
    records_scanned: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_imported: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_rejected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="metadata_verified", nullable=False)
    manifest: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    __table_args__ = (UniqueConstraint("source_url", "snapshot_date", name="uq_dataset_snapshot_source_date"),)


class SourceDocument(Base):
    __tablename__ = "source_documents"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    media_type: Mapped[str | None] = mapped_column(String(128))
    rights_note: Mapped[str | None] = mapped_column(Text)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CourtRelationship(Base):
    __tablename__ = "court_relationships"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    source_court_id: Mapped[str] = mapped_column(ForeignKey("courts.id"), index=True)
    target_court_id: Mapped[str] = mapped_column(ForeignKey("courts.id"), index=True)
    relationship: Mapped[str] = mapped_column(String(32), nullable=False)
    effective_from: Mapped[date | None] = mapped_column(Date)
    effective_to: Mapped[date | None] = mapped_column(Date)
    source_url: Mapped[str | None] = mapped_column(Text)


class Judge(Base):
    __tablename__ = "judges"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)  # CourtListener judge ID
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class OpinionVersion(Base):
    __tablename__ = "opinion_versions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    opinion_id: Mapped[int] = mapped_column(ForeignKey("opinions.id"), index=True)
    source_version: Mapped[str | None] = mapped_column(String(128))
    content_hash: Mapped[str | None] = mapped_column(String(64))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    source_url: Mapped[str | None] = mapped_column(Text)


class OpinionJudicialRole(Base):
    __tablename__ = "opinion_judicial_roles"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    opinion_id: Mapped[int] = mapped_column(ForeignKey("opinions.id"), index=True)
    judge_id: Mapped[int] = mapped_column(ForeignKey("judges.id"), index=True)
    role: Mapped[str] = mapped_column(String(32), nullable=False)  # author, panel, unknown
    source_url: Mapped[str | None] = mapped_column(Text)


class ReporterCitation(Base):
    __tablename__ = "reporter_citations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    cluster_id: Mapped[int] = mapped_column(ForeignKey("opinion_clusters.id"), index=True)
    citation: Mapped[str] = mapped_column(Text, nullable=False)
    volume: Mapped[str | None] = mapped_column(String(16))
    reporter: Mapped[str | None] = mapped_column(String(64))
    page: Mapped[str | None] = mapped_column(String(16))
    source_url: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (UniqueConstraint("cluster_id", "citation", name="uq_reporter_citation_cluster"),)


class CitationResolutionAttempt(Base):
    __tablename__ = "citation_resolution_attempts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    brief_citation_id: Mapped[str] = mapped_column(ForeignKey("brief_citations.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    candidate_data: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    error_code: Mapped[str | None] = mapped_column(String(64))


class PracticeArea(Base):
    __tablename__ = "practice_areas"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    classification_version: Mapped[str] = mapped_column(String(64), nullable=False)
    criteria: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class OpinionPracticeArea(Base):
    __tablename__ = "opinion_practice_areas"
    opinion_id: Mapped[int] = mapped_column(ForeignKey("opinions.id"), primary_key=True)
    practice_area_id: Mapped[str] = mapped_column(ForeignKey("practice_areas.id"), primary_key=True)
    method: Mapped[str] = mapped_column(String(32), nullable=False)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class LegalProposition(Base):
    __tablename__ = "legal_propositions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    audit_id: Mapped[str | None] = mapped_column(ForeignKey("brief_audits.id", ondelete="CASCADE"), index=True)
    citation_id: Mapped[str | None] = mapped_column(ForeignKey("brief_citations.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    legal_issue: Mapped[str | None] = mapped_column(String(255))
    user_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="user", nullable=False)


class OpinionPassage(Base):
    __tablename__ = "opinion_passages"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    opinion_id: Mapped[int] = mapped_column(ForeignKey("opinions.id"), index=True)
    section: Mapped[str | None] = mapped_column(String(255))
    opinion_type: Mapped[str | None] = mapped_column(String(32))
    text: Mapped[str] = mapped_column(Text, nullable=False)
    start_offset: Mapped[int] = mapped_column(Integer, nullable=False)
    end_offset: Mapped[int] = mapped_column(Integer, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text)


class PrecedentRelationship(Base):
    __tablename__ = "precedent_relationships"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    citing_opinion_id: Mapped[int] = mapped_column(ForeignKey("opinions.id"), index=True)
    cited_opinion_id: Mapped[int] = mapped_column(ForeignKey("opinions.id"), index=True)
    relationship: Mapped[str] = mapped_column(String(32), nullable=False)
    direct: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    evidence_event_id: Mapped[str | None] = mapped_column(ForeignKey("treatment_events.id"))


class DirectCaseHistory(Base):
    __tablename__ = "direct_case_history"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    parent_cluster_id: Mapped[int] = mapped_column(ForeignKey("opinion_clusters.id"), index=True)
    related_cluster_id: Mapped[int] = mapped_column(ForeignKey("opinion_clusters.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    decision_date: Mapped[date | None] = mapped_column(Date)
    evidence_url: Mapped[str | None] = mapped_column(Text)
    evidence_text: Mapped[str | None] = mapped_column(Text)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class JurisdictionRule(Base):
    __tablename__ = "jurisdiction_rules"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    forum_court_id: Mapped[str] = mapped_column(ForeignKey("courts.id"), index=True)
    source_court_id: Mapped[str] = mapped_column(ForeignKey("courts.id"), index=True)
    rule_type: Mapped[str] = mapped_column(String(32), nullable=False)
    issue_scope: Mapped[str | None] = mapped_column(String(255))
    effective_from: Mapped[date | None] = mapped_column(Date)
    effective_to: Mapped[date | None] = mapped_column(Date)
    source_url: Mapped[str | None] = mapped_column(Text)
    version: Mapped[str] = mapped_column(String(64), nullable=False)


class ReplacementCandidate(Base):
    __tablename__ = "replacement_candidates"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    citation_id: Mapped[str] = mapped_column(ForeignKey("brief_citations.id", ondelete="CASCADE"), index=True)
    candidate_cluster_id: Mapped[int] = mapped_column(ForeignKey("opinion_clusters.id"), index=True)
    factors: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    evidence_passage_id: Mapped[str | None] = mapped_column(ForeignKey("opinion_passages.id"))


class Watchlist(Base):
    __tablename__ = "watchlists"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("research_workspaces.id"), index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class WatchlistCase(Base):
    __tablename__ = "watchlist_cases"
    watchlist_id: Mapped[str] = mapped_column(ForeignKey("watchlists.id", ondelete="CASCADE"), primary_key=True)
    cluster_id: Mapped[int] = mapped_column(ForeignKey("opinion_clusters.id"), primary_key=True)
    proposition: Mapped[str | None] = mapped_column(Text)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Alert(Base):
    __tablename__ = "alerts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    watchlist_id: Mapped[str] = mapped_column(ForeignKey("watchlists.id", ondelete="CASCADE"), index=True)
    cluster_id: Mapped[int] = mapped_column(ForeignKey("opinion_clusters.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_event_id: Mapped[str | None] = mapped_column(ForeignKey("treatment_events.id"))
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    previous_state: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    current_state: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class EvaluationExample(Base):
    __tablename__ = "evaluation_examples"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    passage: Mapped[str] = mapped_column(Text, nullable=False)
    expected_category: Mapped[str] = mapped_column(String(64), nullable=False)
    expected_offsets: Mapped[dict[str, int] | None] = mapped_column(JSON)
    split: Mapped[str] = mapped_column(String(16), nullable=False)
    annotation_status: Mapped[str] = mapped_column(String(32), default="unreviewed", nullable=False)


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    rule_version: Mapped[str] = mapped_column(String(64), nullable=False)
    dataset_version: Mapped[str] = mapped_column(String(64), nullable=False)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
