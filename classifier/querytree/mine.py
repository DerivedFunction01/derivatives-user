"""MINE: specimen intake under the same fire-time interlock.

Candidates lacking a filing key, a span, or a boundary form are
rejected at intake and the rejection count stands on the round face.
"""
import pathlib

from . import dbingest
from . import dbstate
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
    config = dbstate.get_config(store)
    budget = config["declared_bounds"]["filler_budget"]
    slots = dbstate.get_document(store, "open_slots") or {}
    rows = dbingest.read_jsonl_rows(slice_path)
    accepted, rejected, stopped = 0, 0, False
    total = sum(len(s.get("fillers", [])) for s in slots.values())
    have_by_slot = {name: {f["value"] for f in s.get("fillers", [])}
                    for name, s in slots.items()}
    for row in rows:
        slot, value = row.get("slot"), row.get("value")
        if slot not in slots or not isinstance(value, str) or not value:
            rejected += 1
            continue
        if value in have_by_slot[slot] or total >= budget:
            stopped = stopped or total >= budget
            rejected += 1
            continue
        slots[slot].setdefault("fillers", []).append(
            {"value": value, "standing": "UNTESTED"})
        have_by_slot[slot].add(value)
        total += 1
        accepted += 1
    dbstate.set_document(store, "open_slots", slots)
    return {"fillers_accepted": accepted, "fillers_rejected": rejected,
            "filler_budget": budget, "budget_stopped": stopped,
            "fillers_total": total}


def iter_extract_candidates(records, rejected):
    """Yield mine candidates from hit-cache store records, one
    at a time, as the records are read. A record that cannot
    form a filing key is rejected; the count lands in the
    one-element list `rejected` as the stream is consumed."""
    for rec in records:
        period = rec.get("cover_period") or rec.get("file_date") or ""
        try:
            key = f"{int(rec['cik'])}_{period[:4]}"
            if len(period) < 4:
                raise ValueError("period")
        except (KeyError, TypeError, ValueError):
            rejected[0] += 1
            continue
        for stem, windows in (rec.get("extracts") or {}).items():
            for window in windows:
                yield {
                    "body": window,
                    "filing_key": key,
                    "span": [0, len(window)],
                    "boundary_form": "window",
                    "source_family": rec.get("family"),
                    "source_stem": stem,
                }


def stage_extracts(store, records):
    """Stage hit-cache store records into the database as one
    candidate batch, streaming the conversion: no candidate
    list and no joined candidate string is materialized.
    Returns (batch, records_rejected, candidates_staged)."""
    rejected, staged = [0], [0]

    def counted():
        for cand in iter_extract_candidates(records, rejected):
            staged[0] += 1
            yield cand

    batch = dbingest.stage_hit_cache(store, counted())
    return batch, rejected[0], staged[0]


def mine(store, candidates_path):
    """Validate specimen candidates from a slice, or refuse
    held. The slice is staged into the database at intake; the
    validation reads the staged batch, never the file."""
    hold = hold_state(store)
    if hold.get("price_mine_hold"):
        return {"state": "refused-held", "basis": hold.get("basis")}
    batch = dbingest.stage_hit_cache(store, dbingest.read_jsonl_rows(candidates_path))
    return mine_staged(store, batch)


def mine_staged(store, batch):
    """Validate one staged candidate batch from the database."""
    accepted, rejected = [], 0
    degenerate = 0
    for cand in dbingest.hit_cache_candidates(store, batch=batch):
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
