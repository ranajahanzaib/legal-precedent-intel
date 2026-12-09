from precedent.treatment.rules import classify_passage


def test_express_overruling_is_flagged_with_evidence():
    result = classify_passage("We overrule Example v. State to the extent described above.")
    assert result["category"] == "expressly_overruled"
    assert "overrule" in result["evidence"]
    assert result["rule_version"]


def test_declining_to_overrule_does_not_flag_overruling():
    result = classify_passage("We decline to overrule Example v. State.")
    assert result["category"] == "unclassified"
    assert result["status"] == "insufficient_evidence"


def test_unclassified_is_not_good_law_conclusion():
    result = classify_passage("The parties rely on Example v. State.")
    assert result["status"] == "insufficient_evidence"
    assert "not a finding of good law" in result["reason"]


def test_distinguishing_requires_review():
    result = classify_passage("We distinguish Example v. State on these facts.")
    assert result["category"] == "distinguished"
    assert result["status"] == "limited_review"


def test_dissenting_overruling_proposal_is_not_majority_treatment():
    result = classify_passage("The dissent would overrule Example v. State.")
    assert result["category"] == "requires_review"
    assert result["status"] == "insufficient_evidence"


def test_reported_overruling_requires_source_corroboration():
    result = classify_passage("Example v. State was overruled by Later v. State.")
    assert result["category"] == "reported_historical_treatment"
    assert result["status"] == "requires_corroboration"
