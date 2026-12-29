"""MINE (held): specimen intake under the same fire-time interlock.

Candidates lacking a filing key, a span, or a boundary form are
rejected at intake and the rejection count stands on the round face.
"""
import json
import pathlib

from .price import hold_state

BOUNDARY_FORMS = {"in-sentence", "window", "bleed"}


def mine(store, candidates_path):
    """Validate specimen candidates from a slice, or refuse held."""
    hold = hold_state(store)
    if hold.get("price_mine_hold"):
        return {"state": "refused-held", "basis": hold.get("basis")}
    accepted, rejected = [], 0
    degenerate = 0
    for line in pathlib.Path(candidates_path).read_text().splitlines():
        if not line.strip():
            continue
        cand = json.loads(line)
        if not cand.get("body"):
            degenerate += 1
        if not (cand.get("filing_key") and cand.get("span")
                and cand.get("boundary_form") in BOUNDARY_FORMS):
            rejected += 1
            continue
        accepted.append(cand)
    return {"state": "mined", "accepted": accepted,
            "rejected_at_intake": rejected,
            "degenerate_documents": degenerate,
            "grounding": "only in-sentence specimens ground a construction"}
