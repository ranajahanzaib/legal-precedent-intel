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
    r"\b(?:decline|declined|refuse|refused|not|never|would not)\b.{0,80}\boverrul(?:e|ed|ing)\b",
    re.IGNORECASE,
)
REPORTED_OVERRULING = re.compile(
    r"\b(?:was|were|has been|had been|is)\s+overruled\s+by\b", re.IGNORECASE
)
ATTRIBUTED_OVERRULING = re.compile(
    r"\b(?:dissent|dissenting|appellant|appellee|petitioner|respondent|party)\b"
    r".{0,120}\boverrul(?:e|ed|ing)\b", re.IGNORECASE
)


def classify_passage(text: str) -> dict:
    # A report of another court's action is not independent proof of direct case history.
    reported = REPORTED_OVERRULING.search(text)
    if reported:
        return {
            "category": "reported_historical_treatment",
            "status": "requires_corroboration",
            "method": "rule",
            "rule_version": RULE_VERSION,
            "evidence": text[max(0, reported.start() - 120) : min(len(text), reported.end() + 120)],
            "reason": "The passage reports an overruling event; retrieve and verify the cited decision before treating it as direct history.",
        }
    for label, pattern, status in RULES:
        match = pattern.search(text)
        if not match:
            continue
        if label == "expressly_overruled" and NEGATION.search(text):
            continue
        if label == "expressly_overruled" and ATTRIBUTED_OVERRULING.search(text):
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
