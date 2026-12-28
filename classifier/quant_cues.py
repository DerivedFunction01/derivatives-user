"""The strict-quant cue tables and the occurrence-count
aggregate: local span multiplicity as a first-class axis,
counted inside one sentence span and summarized per cell
as additive decision metadata.
"""

from __future__ import annotations

from typing import Any

from classifier.formset import LexiconEntry


_STRICT_QUANT_CUES = (
    "notional",
    "fair value",
    "carrying value",
    "carrying amount",
    "derivative asset",
    "derivative liability",
    "derivative liabilities",
    "unrealized gain",
    "unrealized loss",
    "mark to market",
    "net liability",
    "net asset",
)
_QUANT_NEG_CUES = (
    "may enter",
    "might enter",
    "could enter",
    "hypothetical",
    "sensitivity",
    "basis point",
    "if we ",
    "would not have",
    "do not use",
    "did not use",
    "does not use",
    "do not hold",
    "did not hold",
    "does not hold",
    "do not enter",
    "did not enter",
    "does not enter",
    "not a party",
    "no outstanding",
    "never entered",
)


def count_strict_quant_cues(text: str) -> tuple[int, int]:
    """Return (pos_count, neg_count) occurrences of generalizable
    _STRICT_QUANT_CUES and _QUANT_NEG_CUES inside one sentence span."""
    tl = (text or "").lower()
    pos_count = sum(tl.count(pc) for pc in _STRICT_QUANT_CUES)
    neg_count = sum(tl.count(nc) for nc in _QUANT_NEG_CUES)
    return pos_count, neg_count


def compute_occurrence_counts(
    matches: list[Any],
    hits: list[tuple[LexiconEntry, int]],
) -> dict:
    """Summarize span/anchor/cue occurrence counts per (filing, class) cell.

    Additive metadata so voting and pricing can treat local span multiplicity
    as a first-class axis rather than collapsing firings to single-shot booleans.
    """
    per_form: dict[str, int] = {}
    active_spans = 0
    adopted_active_spans = 0
    loose_active_spans = 0
    exited_spans = 0
    explicit_none_spans = 0
    adopted_spans = 0
    loose_spans = 0
    total_anchors = 0
    sq_pos_spans = 0
    sq_pos_count = 0
    sq_neg_count = 0
    sections: set[str] = set()
    active_sections: set[str] = set()

    for m in matches:
        per_form[m.form_id] = per_form.get(m.form_id, 0) + 1
        total_anchors += int(getattr(m, "anchor_count", 1))
        sections.add(m.section_key)
        is_adopted = m.status == "adopted"
        if is_adopted:
            adopted_spans += 1
        else:
            loose_spans += 1
        if m.state_claim == "ACTIVE_YE":
            active_spans += 1
            active_sections.add(m.section_key)
            if is_adopted:
                adopted_active_spans += 1
            else:
                loose_active_spans += 1
            pos_c, neg_c = count_strict_quant_cues(m.sentence_text)
            sq_pos_count += pos_c
            sq_neg_count += neg_c
            if pos_c > 0 and neg_c == 0:
                sq_pos_spans += 1
        elif m.state_claim == "EXITED_YE":
            exited_spans += 1
        elif m.state_claim == "EXPLICIT_NONE":
            explicit_none_spans += 1

    return {
        "total_spans": len(matches),
        "total_anchors": total_anchors,
        "adopted_spans": adopted_spans,
        "loose_spans": loose_spans,
        "active_ye_spans": active_spans,
        "adopted_active_spans": adopted_active_spans,
        "loose_active_spans": loose_active_spans,
        "exited_ye_spans": exited_spans,
        "explicit_none_spans": explicit_none_spans,
        "distinct_forms": len(per_form),
        "distinct_sections": len(sections),
        "distinct_active_sections": len(active_sections),
        "strict_quant_pos_spans": sq_pos_spans,
        "strict_quant_pos_count": sq_pos_count,
        "strict_quant_neg_count": sq_neg_count,
        "mention_hits": len(hits),
        "per_form": {k: per_form[k] for k in sorted(per_form)},
    }
