"""Unit tests for local span occurrence counting in classifier/quant_cues.py."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from classifier.core import Match
from classifier.formset import LexiconEntry
from classifier.quant_cues import (
    compute_occurrence_counts,
    count_strict_quant_cues,
)


def _make_match(
    form_id: str,
    cls: str,
    claim: str,
    section: str,
    sent_start: int,
    text: str,
    status: str = "loose",
    anchor_count: int = 1,
) -> Match:
    return Match(
        form_id=form_id,
        cls=cls,
        state_claim=claim,
        tags=(("carriage", cls), ("state", claim)),
        document="doc_1",
        section_key=section,
        sentence_start=sent_start,
        sentence_end=sent_start + 10,
        sentence_text=text,
        status=status,
        anchor_count=anchor_count,
    )


def test_count_strict_quant_cues() -> None:
    pos, neg = count_strict_quant_cues(
        "The notional and fair value of our derivative asset exceeded carrying value."
    )
    assert pos == 4, f"expected 4 pos cues, got {pos}"
    assert neg == 0, f"expected 0 neg cues, got {neg}"

    pos2, neg2 = count_strict_quant_cues(
        "We may enter into swaps but do not hold notional contracts."
    )
    assert pos2 == 1, f"expected 1 pos cue, got {pos2}"
    assert neg2 == 2, f"expected 2 neg cues, got {neg2}"


def test_compute_occurrence_counts() -> None:
    matches = [
        _make_match("f1", "eq", "ACTIVE_YE", "item7", 0, "notional fair value", status="adopted", anchor_count=3),
        _make_match("f1", "eq", "ACTIVE_YE", "note5", 50, "derivative liability", status="adopted", anchor_count=2),
        _make_match("f2", "eq", "ACTIVE_YE", "note5", 100, "may enter hedge", status="loose", anchor_count=1),
        _make_match("f3", "eq", "EXITED_YE", "note5", 150, "settled prior year", status="loose", anchor_count=1),
    ]
    hits = [
        (LexiconEntry(tokens=("swap",), sources=("f1",), bare=False), 12),
        (LexiconEntry(tokens=("swap",), sources=("f1",), bare=False), 62),
    ]
    occ = compute_occurrence_counts(matches, hits)
    assert occ["total_spans"] == 4
    assert occ["total_anchors"] == 7
    assert occ["adopted_spans"] == 2
    assert occ["loose_spans"] == 2
    assert occ["active_ye_spans"] == 3
    assert occ["adopted_active_spans"] == 2
    assert occ["loose_active_spans"] == 1
    assert occ["exited_ye_spans"] == 1
    assert occ["explicit_none_spans"] == 0
    assert occ["distinct_forms"] == 3
    assert occ["distinct_sections"] == 2
    assert occ["distinct_active_sections"] == 2
    assert occ["strict_quant_pos_spans"] == 2
    assert occ["strict_quant_pos_count"] == 3
    assert occ["strict_quant_neg_count"] == 1
    assert occ["mention_hits"] == 2
    assert occ["per_form"] == {"f1": 2, "f2": 1, "f3": 1}


def main() -> None:
    test_count_strict_quant_cues()
    test_compute_occurrence_counts()
    print("PASS test_occurrence_counts (2/2)")


if __name__ == "__main__":
    main()
