import argparse
import asyncio
import json
from pathlib import Path

from precedent.citations.extract import extract_citations
from precedent.courtlistener.client import CourtListenerError, lookup_citations


def main() -> None:
    parser = argparse.ArgumentParser(prog="precedent")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="Show local configuration status")
    audit = sub.add_parser("audit", help="Extract and resolve citations from a text file")
    audit.add_argument("--file", required=True)
    audit.add_argument("--court", default="ca9")
    args = parser.parse_args()
    if args.command == "doctor":
        from precedent.settings import settings

        print(
            json.dumps(
                {
                    "api": "ready",
                    "provider_token_configured": bool(settings.courtlistener_api_token),
                    "storage": "transient local mode",
                },
                indent=2,
            )
        )
        return
    text = Path(args.file).read_text(encoding="utf-8")
    print(json.dumps({"extracted": extract_citations(text), "court": args.court}, indent=2))
    try:
        print(json.dumps(asyncio.run(lookup_citations(text)), indent=2))
    except CourtListenerError as exc:
        raise SystemExit(str(exc)) from exc
