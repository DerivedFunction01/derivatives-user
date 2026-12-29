"""MINE: specimen intake under the same fire-time interlock.

Candidates lacking a filing key, a span, or a boundary form are
rejected at intake and the rejection count stands on the round face.
"""
import json
import pathlib

from .price import hold_state

BOUNDARY_FORMS = {"in-sentence", "window", "bleed"}


def intake_fillers(store, slice_path):
    """Intake slot fillers from a cache slice, in the N-5 form.
    Fillers enter the store's open_slots copy marked UNTESTED,
    deduplicated, bounded by the declared budget, counted here."""
    hold = hold_state(store)
    if hold.get("price_mine_hold"):
        return {"state": "refused-held", "basis": hold.get("basis")}
    store = pathlib.Path(store)
    config = json.loads((store / "config.json").read_text())
    budget = config["declared_bounds"]["filler_budget"]
    slots = json.loads((store / "open_slots.json").read_text())
    rows = [json.loads(l) for l in
            pathlib.Path(slice_path).read_text().splitlines() if l.strip()]
    accepted, rejected, stopped = 0, 0, False
    total = sum(len(s.get("fillers", [])) for s in slots.values())
    for row in rows:
        slot, value = row.get("slot"), row.get("value")
        if slot not in slots or not isinstance(value, str) or not value:
            rejected += 1
            continue
        have = {f["value"] for f in slots[slot].get("fillers", [])}
        if value in have or total >= budget:
            stopped = stopped or total >= budget
            rejected += 1
            continue
        slots[slot].setdefault("fillers", []).append(
            {"value": value, "standing": "UNTESTED"})
        total += 1
        accepted += 1
    (store / "open_slots.json").write_text(
        json.dumps(slots, indent=1, sort_keys=True) + "\n")
    return {"fillers_accepted": accepted, "fillers_rejected": rejected,
            "filler_budget": budget, "budget_stopped": stopped,
            "fillers_total": total}


def extracts_to_candidates(records):
    """Convert hit-cache store records to mine candidates.
    A record that cannot form a filing key is rejected, counted."""
    out, rejected = [], 0
    for rec in records:
        period = rec.get("cover_period") or rec.get("file_date") or ""
        try:
            key = f"{int(rec['cik'])}_{period[:4]}"
            if len(period) < 4:
                raise ValueError("period")
        except (KeyError, TypeError, ValueError):
            rejected += 1
            continue
        for stem, windows in (rec.get("extracts") or {}).items():
            for window in windows:
                out.append({
                    "body": window,
                    "filing_key": key,
                    "span": [0, len(window)],
                    "boundary_form": "window",
                    "source_family": rec.get("family"),
                    "source_stem": stem,
                })
    return out, rejected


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
