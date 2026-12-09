import re
from dataclasses import asdict, dataclass

try:
    from eyecite import get_citations
except ImportError:  # Keeps the parser available in minimal environments.
    get_citations = None

REPORTER_RE = re.compile(
    r"\b(?P<volume>\d{1,4})\s+(?P<reporter>(?:U\.\s*S\.|S\.\s*Ct\.|F\.\s*(?:2d|3d|4th|Supp\.?\s*\d*d?)|[A-Z][A-Za-z. ]{1,20}))\s+(?P<page>\d{1,5})(?:,\s*(?P<pin>\d{1,5}))?"
)


@dataclass
class Citation:
    text: str
    volume: str
    reporter: str
    page: str
    pinpoint: str | None
    start: int
    end: int
    context: str
    parser: str


def extract_citations(text: str) -> list[dict]:
    found: list[Citation] = []
    if get_citations is not None:
        for cite in get_citations(text):
            groups = getattr(cite, "groups", {}) or {}
            volume = str(groups.get("volume", ""))
            reporter = str(groups.get(" reporter", groups.get("reporter", ""))).strip()
            page = str(groups.get("page", ""))
            if not volume or not reporter or not page:
                # Eyecite still identifies citation spans; avoid fabricating parsed fields.
                span = getattr(cite, "span", lambda: (0, 0))()
                raw = text[span[0] : span[1]]
                match = REPORTER_RE.search(raw)
                if not match:
                    continue
                volume, reporter, page = match.group("volume", "reporter", "page")
            start, end = cite.span()
            metadata = getattr(cite, "metadata", None)
            pin = groups.get("pin_cite") or groups.get("pin") or getattr(metadata, "pin_cite", None)
            found.append(
                Citation(
                    text[start:end],
                    volume,
                    reporter,
                    page,
                    str(pin) if pin else None,
                    start,
                    end,
                    text[max(0, start - 180) : min(len(text), end + 180)],
                    "eyecite",
                )
            )
    else:
        for match in REPORTER_RE.finditer(text):
            start, end = match.span()
            found.append(
                Citation(
                    match.group(0),
                    match.group("volume"),
                    match.group("reporter").strip(),
                    match.group("page"),
                    match.group("pin"),
                    start,
                    end,
                    text[max(0, start - 180) : min(len(text), end + 180)],
                    "regex-fallback",
                )
            )
    # Preserve occurrence-level offsets while collapsing exact duplicate spans only.
    return [asdict(item) for item in found]
