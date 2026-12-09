import asyncio
import random
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import httpx

from precedent.settings import settings


class CourtListenerError(RuntimeError):
    pass


async def lookup_citations(text: str) -> list[dict]:
    if not settings.enable_external_citation_lookup:
        return []
    headers = {"Accept": "application/json"}
    if settings.provider_token:
        headers["Authorization"] = f"Token {settings.provider_token}"
    async with httpx.AsyncClient(timeout=30) as client:
        response = None
        for attempt in range(3):
            try:
                response = await client.post(
                    f"{settings.courtlistener_base_url.rstrip('/')}/citation-lookup/",
                    data={"text": text},
                    headers=headers,
                )
            except httpx.TimeoutException as exc:
                if attempt == 2:
                    raise CourtListenerError("CourtListener lookup timed out; retry the request later") from exc
                await asyncio.sleep((2**attempt) + random.random())
                continue
            except httpx.RequestError as exc:
                if attempt == 2:
                    raise CourtListenerError("CourtListener could not be reached") from exc
                await asyncio.sleep((2**attempt) + random.random())
                continue
            if response.status_code not in (429, 500, 502, 503, 504) or attempt == 2:
                break
            retry_after = response.headers.get("Retry-After")
            try:
                delay = min(30.0, float(retry_after)) if retry_after else (2**attempt) + random.random()
            except ValueError:
                try:
                    retry_at = parsedate_to_datetime(retry_after or "")
                    delay = min(30.0, max(0.0, (retry_at - datetime.now(UTC)).total_seconds()))
                except (TypeError, ValueError):
                    delay = (2**attempt) + random.random()
            await asyncio.sleep(delay)
    assert response is not None
    if response.status_code in (401, 403):
        raise CourtListenerError("CourtListener requires valid credentials or denied this request")
    if response.status_code == 429:
        raise CourtListenerError("CourtListener rate limit reached; retry after its stated wait period")
    if response.status_code >= 500:
        raise CourtListenerError(f"CourtListener is temporarily unavailable (HTTP {response.status_code})")
    if response.status_code >= 400:
        raise CourtListenerError(f"CourtListener rejected the request (HTTP {response.status_code})")
    try:
        payload = response.json()
    except ValueError as exc:
        raise CourtListenerError("CourtListener returned invalid JSON") from exc
    if not isinstance(payload, list):
        raise CourtListenerError("CourtListener returned an unexpected response")
    return payload


async def list_courts() -> list[dict]:
    """Fetch the official courts directory using bounded REST pagination."""
    headers = {"Accept": "application/json"}
    if settings.provider_token:
        headers["Authorization"] = f"Token {settings.provider_token}"
    url = f"{settings.courtlistener_base_url.rstrip('/')}/courts/"
    params: dict[str, str] | None = {"fields": "id,full_name,jurisdiction,absolute_url"}
    results: list[dict] = []
    page_count = 0
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        while url:
            if page_count >= settings.api_request_budget:
                raise CourtListenerError("Court directory reached the configured API request budget")
            page_count += 1
            try:
                response = await client.get(url, params=params, headers=headers)
            except httpx.RequestError as exc:
                raise CourtListenerError("CourtListener court directory could not be reached") from exc
            params = None
            if response.status_code in (401, 403):
                raise CourtListenerError("CourtListener requires valid credentials for the court directory")
            if response.status_code == 429:
                raise CourtListenerError(f"CourtListener rate limit reached; Retry-After={response.headers.get('Retry-After', 'unknown')}")
            if response.status_code >= 400:
                raise CourtListenerError(f"CourtListener court directory rejected the request (HTTP {response.status_code})")
            try:
                payload = response.json()
            except ValueError as exc:
                raise CourtListenerError("CourtListener returned invalid court directory JSON") from exc
            if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
                raise CourtListenerError("CourtListener returned an unexpected court directory response")
            results.extend(item for item in payload["results"] if isinstance(item, dict))
            url = payload.get("next") or ""
    return results


async def resolve_dockets(docket_ids: list[int], request_limit: int) -> tuple[list[dict], int]:
    """Resolve docket IDs to their official court IDs, bounded by the API budget."""
    headers = {"Accept": "application/json"}
    if settings.provider_token:
        headers["Authorization"] = f"Token {settings.provider_token}"
    root = settings.courtlistener_base_url.rstrip("/")
    results: list[dict] = []
    request_count = 0
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        for docket_id in dict.fromkeys(docket_ids):
            if request_count >= request_limit:
                break
            request_count += 1
            url = f"{root}/dockets/{docket_id}/"
            try:
                response = await client.get(
                    url,
                    params={"fields": "id,court,case_name,docket_number,date_filed,absolute_url"},
                    headers=headers,
                )
            except httpx.RequestError as exc:
                raise CourtListenerError("CourtListener docket lookup could not be reached") from exc
            if response.status_code in (401, 403):
                raise CourtListenerError("CourtListener requires valid credentials for docket metadata")
            if response.status_code == 404:
                continue
            if response.status_code == 429:
                raise CourtListenerError(
                    f"CourtListener docket lookup rate limit reached; Retry-After={response.headers.get('Retry-After', 'unknown')}"
                )
            if response.status_code >= 400:
                raise CourtListenerError(
                    f"CourtListener docket lookup failed (HTTP {response.status_code})"
                )
            try:
                payload = response.json()
            except ValueError as exc:
                raise CourtListenerError("CourtListener returned invalid docket JSON") from exc
            if isinstance(payload, dict) and payload.get("id") == docket_id:
                results.append(payload)
    return results, request_count
