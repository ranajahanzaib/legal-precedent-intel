"""Conservative, evidence-span treatment rules; ambiguous language abstains."""

import json
import re
from pathlib import Path

from precedent.settings import settings

RULES_FILE = (
    Path(settings.treatment_rules_path)
    if settings.treatment_rules_path
    else Path(__file__).with_name("default_rules.json")
)
_configured = json.loads(RULES_FILE.read_text(encoding="utf-8"))
RULE_VERSION = str(_configured["version"])
RULES = [
    (str(item["label"]), re.compile(str(item["pattern"]), re.IGNORECASE), str(item["status"]))
    for item in _configured["rules"]
]
NEGATION = re.compile(
    r"\b(?:decline|declined|refuse|refused|not|never|would not)\b.{0,50}\boverrule\b",
    re.IGNORECASE,
)


def classify_passage(text: str) -> dict:
    for label, pattern, status in RULES:
        match = pattern.search(text)
        if not match:
            continue
        if label == "expressly_overruled" and NEGATION.search(text):
            continue
        if label == "expressly_overruled" and re.search(
            r"\b(dissent|dissenting|appellant|party)\b.{0,100}\boverrule",
            text,
            re.IGNORECASE,
        ):
            return {
                "category": "requires_review",
                "status": "insufficient_evidence",
                "method": "rule",
                "rule_version": RULE_VERSION,
                "evidence": text,
                "reason": "Overruling language may be attributed to a party or dissent.",
            }
        return {
            "category": label,
            "status": status,
            "method": "rule",
            "rule_version": RULE_VERSION,
            "evidence": text[max(0, match.start() - 120) : min(len(text), match.end() + 120)],
            "reason": "A configured lexical signal was found; case target and proposition scope require human verification.",
        }
    return {
        "category": "unclassified",
        "status": "insufficient_evidence",
        "method": "rule",
        "rule_version": RULE_VERSION,
        "evidence": None,
        "reason": "No configured treatment signal was identified; this is not a finding of good law.",
    }
