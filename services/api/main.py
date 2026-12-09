from datetime import date

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from precedent.citations.extract import extract_citations, get_citations
from precedent.courtlistener.client import CourtListenerError, lookup_citations
from precedent.settings import settings
from precedent.treatment.rules import classify_passage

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


class TextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=settings.max_input_characters)
    jurisdiction: str = "ca9"
    as_of_date: date = Field(default_factory=date.today)


@app.get("/api/v1/health")
def health():
    return {
        "status": "ok",
        "citation_parser": "eyecite" if get_citations else "regex-fallback",
        "provider_configured": bool(settings.provider_token),
    }


@app.get("/api/v1/coverage")
def coverage():
    return {
        "provider": "CourtListener",
        "provider_configured": bool(settings.provider_token),
        "external_lookup_enabled": settings.enable_external_citation_lookup,
        "primary_corpus": {
            "court": settings.default_court,
            "start_date": str(settings.default_start_date),
            "end_date": str(settings.default_end_date),
            "target_opinions": settings.max_primary_opinions,
            "indexed_opinions": None,
            "status": "not_ingested",
        },
        "snapshot": str(settings.dataset_snapshot_date),
        "coverage_note": "No CourtListener corpus is bundled or implied. Configure a provider token for on-demand citation lookup; corpus ingestion is not active.",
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
        remote = await lookup_citations(request.text)
    except CourtListenerError as exc:
        return {
            "citations": citations,
            "resolution": "unavailable",
            "detail": str(exc),
            "provider": "CourtListener",
        }
    by_span = {(x.get("start_index"), x.get("end_index")): x for x in remote}
    results = []
    for citation in citations:
        source = by_span.get((citation["start"], citation["end"]))
        if source is None:
            # Keep unmatched parser/API occurrences unresolved; never fuzzy-assign a case.
            results.append({**citation, "resolution_status": "unresolved", "candidates": []})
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


@app.post("/api/v1/treatments/classify")
def classify(request: TextRequest):
    return classify_passage(request.text)
