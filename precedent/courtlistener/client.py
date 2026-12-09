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
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                f"{settings.courtlistener_base_url.rstrip('/')}/citation-lookup/",
                data={"text": text},
                headers=headers,
            )
    except httpx.TimeoutException as exc:
        raise CourtListenerError("CourtListener lookup timed out; retry the request later") from exc
    except httpx.RequestError as exc:
        raise CourtListenerError("CourtListener could not be reached") from exc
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
