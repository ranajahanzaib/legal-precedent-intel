import json
import sys

from precedent import cli


def test_cli_doctor(capsys, monkeypatch) -> None:
    monkeypatch.setattr(sys, "argv", ["precedent", "doctor"])
    cli.main()
    payload = json.loads(capsys.readouterr().out)
    assert payload["api"] == "ready"
    assert "provider_token_configured" in payload
    assert "storage" in payload


def test_cli_audit_sends_only_citation_strings(tmp_path, capsys, monkeypatch) -> None:
    brief = tmp_path / "brief.txt"
    brief.write_text(
        "Confidential client strategy: see Ashcroft v. Iqbal, 556 U.S. 662 (2009), "
        "and Bell Atlantic Corp. v. Twombly, 550 U.S. 544 (2007).",
        encoding="utf-8",
    )
    sent: list[str] = []

    async def fake_lookup(query: str) -> list[dict]:
        sent.append(query)
        return [{"citation": "556 U.S. 662", "status": 200, "clusters": []}]

    monkeypatch.setattr(cli, "lookup_citations", fake_lookup)
    monkeypatch.setattr(sys, "argv", ["precedent", "audit", "--file", str(brief), "--court", "ca9"])
    cli.main()

    assert len(sent) == 1
    assert "Confidential client strategy" not in sent[0]
    assert "556 U.S. 662" in sent[0]
    assert "550 U.S. 544" in sent[0]
    out = capsys.readouterr().out
    assert "556 U.S. 662" in out
