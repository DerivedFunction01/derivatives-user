"""CELLS: the per-cell face over the refinement grid.
A cell is (risk class, era); era membership is a set on the
node side, a single year-derived era on the document side."""
import json
import pathlib

from . import build as build_mod
from . import price as price_mod
from .store import Writer, read_chain

POSITIVE = ("ACTIVE_YE", "EXITED_YE")
TARGET = 0.90


def year_of_doc(doc):
    """The filing year from the document key, or None."""
    try:
        return int(str(doc).rsplit("_", 1)[1])
    except (IndexError, ValueError):
        return None


def era_of_doc(doc, bands=None):
    year = year_of_doc(doc)
    return build_mod.era_of_year(year, bands) if year else None


def compute_cells(store, hits_path):
    """Per-cell faces from a hits slice, or the hold's refusal.
    Claims dedupe by document within a cell, campaign form."""
    hold = price_mod.hold_state(store)
    if hold.get("price_mine_hold"):
        return {"state": "refused-held", "basis": hold.get("basis")}
    store = pathlib.Path(store)
    bands = json.loads((store / "era_bands.json").read_text())["bands"]
    nodes = {}
    entries = read_chain(store / "nodes.jsonl")
    for e in entries:
        n = e["node"]
        nodes[n["form_id"]] = n
    rows = [json.loads(l) for l in
            pathlib.Path(hits_path).read_text().splitlines() if l.strip()]
    claimed, gold_pos, era_less = {}, {}, 0
    for r in rows:
        node = nodes.get(r.get("form_id"))
        if node is None:
            continue
        era = era_of_doc(r["doc"], bands)
        if era is None:
            era_less += 1
            continue
        if era not in (node.get("era_branches") or []):
            continue
        cell = (node["risk_class"], era)
        claimed.setdefault(cell, set()).add(r["doc"])
        if r.get("gold") in POSITIVE:
            gold_pos.setdefault(cell, set()).add(r["doc"])
    faces = {}
    for cell, docs in claimed.items():
        gold = gold_pos.get(cell, set())
        tp = len(docs & gold)
        faces[f"{cell[0]}|{cell[1]}"] = {
            "claimed": len(docs), "gold_positive": len(gold), "tp": tp,
            "precision": tp / len(docs) if docs else 0.0,
            "recall": tp / len(gold) if gold else 0.0,
        }
    for cell, gold in gold_pos.items():
        faces.setdefault(f"{cell[0]}|{cell[1]}", {
            "claimed": 0, "gold_positive": len(gold), "tp": 0,
            "precision": 0.0, "recall": 0.0})
    return {"state": "priced", "faces": faces,
            "era_less_rows": era_less}


def cell_state(face):
    """A cell's state from its face alone (ceiling stands apart)."""
    if face is None:
        return "UNPRICED"
    if face["precision"] >= TARGET and face["recall"] >= TARGET:
        return "AT_TARGET"
    return "OPEN"


def latest_cells(store):
    """The latest record per cell from cells.jsonl, if it stands."""
    path = pathlib.Path(store) / "cells.jsonl"
    latest = {}
    if path.exists():
        for e in read_chain(path):
            latest[e["node"]["cell"]] = e["node"]
    return latest


def append_cell_records(store, faces, tick, new_deltas):
    """Fold one priced round's cell faces into cells.jsonl.
    A stall serving prices no new delta for its cell; the count
    is computed here from the records, never carried as prose."""
    latest = latest_cells(store)
    written = []
    with Writer(store) as writer:
        for cell, face in sorted(faces.items()):
            prev = latest.get(cell)
            deltas = new_deltas.get(cell, 0)
            record = {
                "cell": cell, "tick": tick, "face": face,
                "state": cell_state(face), "new_deltas": deltas,
                "stall": bool(prev) and deltas == 0,
                "stall_servings": (
                    (prev.get("stall_servings", 0) + 1)
                    if prev and deltas == 0 and prev.get("tick") != tick
                    else 0),
            }
            writer.append("cells.jsonl", record)
            written.append(record)
    return written
