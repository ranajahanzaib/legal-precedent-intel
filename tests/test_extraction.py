from precedent.citations.extract import extract_citations


def test_extracts_reporter_citation_and_occurrence_offsets():
    text = "See Ashcroft v. Iqbal, 556 U.S. 662, 678 (2009), for the standard."
    matches = extract_citations(text)
    assert matches
    match = matches[0]
    assert match["volume"] == "556"
    assert match["page"] == "662"
    assert match["start"] == text.index("556")
    assert match["end"] > match["start"]
    assert "Ashcroft v. Iqbal" in match["context"]


def test_repeated_occurrences_are_kept_separately():
    text = "556 U.S. 662. Later, 556 U.S. 662."
    matches = extract_citations(text)
    assert len(matches) == 2
    assert matches[0]["start"] != matches[1]["start"]
