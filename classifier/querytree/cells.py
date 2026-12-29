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


def seed_file(store, name):
    """A seed file's text: the store's copy, or the bundled seed's.
    An older store reads the package's copy; no launch crashes."""
    path = pathlib.Path(store) / name
    if path.exists():
        return path.read_text()
    bundled = pathlib.Path(__file__).parent / "seed" / name
    return bundled.read_text()


def compute_cells(store, hits_path):
    """Per-cell faces from a hits slice, or the hold's refusal.
    Claims dedupe by document within a cell, campaign form.
    An unknown form's gold row still counts, by attribution."""
    hold = price_mod.hold_state(store)
    if hold.get("price_mine_hold"):
        return {"state": "refused-held", "basis": hold.get("basis")}
    store = pathlib.Path(store)
    bands = json.loads(seed_file(store, "era_bands.json"))["bands"]
    nodes = {}
    entries = read_chain(store / "nodes.jsonl")
    for e in entries:
        n = e["node"]
        nodes[n["form_id"]] = n
    rows = [json.loads(l) for l in
            pathlib.Path(hits_path).read_text().splitlines() if l.strip()]
    doc_classes = {}
    for r in rows:
        node = nodes.get(r.get("form_id"))
        if node is not None:
            doc_classes.setdefault(r["doc"], set()).add(
                node["risk_class"])
    claimed, gold_pos, era_less, unattributed = {}, {}, 0, 0
    for r in rows:
        era = era_of_doc(r["doc"], bands)
        if era is None:
            era_less += 1
            continue
        node = nodes.get(r.get("form_id"))
        if node is None:
            if r.get("gold") in POSITIVE:
                classes = doc_classes.get(r["doc"], set())
                if not classes:
                    unattributed += 1
                for cls in classes:
                    gold_pos.setdefault((cls, era), set()).add(r["doc"])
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
            "era_less_rows": era_less,
            "unattributed_gold": unattributed}


def slice_face_of(store, hits_path, cell):
    """The ceiling's face function over a hits slice, for a cell.
    Seed nodes claim by their rows; candidates by leg firings."""
    from . import screen as screen_mod
    store = pathlib.Path(store)
    bands = json.loads(seed_file(store, "era_bands.json"))["bands"]
    cls, era = cell.split("|")
    nodes = {e["node"]["form_id"]: e["node"]
             for e in read_chain(store / "nodes.jsonl")}
    rows = [json.loads(l) for l in
            pathlib.Path(hits_path).read_text().splitlines() if l.strip()]
    bodies, gold, seed_claims = {}, {}, {}
    for r in rows:
        doc = r["doc"]
        if era_of_doc(doc, bands) != era:
            continue
        bodies.setdefault(doc, r.get("body") or "")
        if r.get("gold"):
            gold[doc] = r["gold"]
        node = nodes.get(r.get("form_id"))
        if node is not None and node["risk_class"] == cls:
            seed_claims.setdefault(node["form_id"], set()).add(doc)
    gold_docs = {d for d, g in gold.items() if g in POSITIVE}

    def claims(node, doc):
        if node.get("form_id") in seed_claims:
            return doc in seed_claims[node["form_id"]]
        body = bodies.get(doc)
        if not body:
            return False
        return any(o["outcome"] == "in-sentence"
                   for o in screen_mod.fire_legs(node, body))

    def face_of(node_set):
        claimed = set()
        for node in node_set:
            for doc in bodies:
                if claims(node, doc):
                    claimed.add(doc)
        tp = len(claimed & gold_docs)
        return {"precision": tp / len(claimed) if claimed else 0.0,
                "recall": tp / len(gold_docs) if gold_docs else 0.0,
                "tp": tp, "claimed": len(claimed),
                "gold_positive": len(gold_docs)}

    return face_of


def append_ceiling_record(store, cell, tick, result):
    """Fold a ceiling computation's outcome into cells.jsonl.
    At-ceiling folds as the cell's state; the other outcomes
    fold as an OPEN record carrying the ceiling's own fields."""
    prev = latest_cells(store).get(cell)
    face = result.get("best_face") or (prev or {}).get("face") or {
        "precision": 0.0, "recall": 0.0, "tp": 0, "claimed": 0,
        "gold_positive": 0}
    record = {
        "cell": cell, "tick": tick, "face": face,
        "state": "AT_CEILING" if result["state"] == "at-ceiling"
                 else "OPEN",
        "new_deltas": 0, "stall": False,
        "stall_servings": (prev or {}).get("stall_servings", 0),
        "ceiling": {k: result[k] for k in
                    ("state", "combinations_tried",
                     "unpriced_remaining", "path") if k in result},
    }
    with Writer(store) as writer:
        writer.append("cells.jsonl", record)
    return record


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
    A stall serving folds no new generated delta for its cell in
    that serving; the count is computed here from the records.
    A cell standing AT_CEILING keeps that state across folds
    until a fold's face reaches target: the ceiling verdict is
    terminal, and a fold below target never re-opens it."""
    latest = latest_cells(store)
    written = []
    with Writer(store) as writer:
        for cell, face in sorted(faces.items()):
            prev = latest.get(cell)
            deltas = new_deltas.get(cell, 0)
            state = cell_state(face)
            stall = bool(prev) and deltas == 0
            servings = (
                (prev.get("stall_servings", 0) + 1)
                if prev and deltas == 0 and prev.get("tick") != tick
                else 0)
            record = {
                "cell": cell, "tick": tick, "face": face,
                "state": state, "new_deltas": deltas,
                "stall": stall, "stall_servings": servings,
            }
            if prev and prev.get("state") == "AT_CEILING" \
                    and state != "AT_TARGET":
                record["state"] = "AT_CEILING"
                record["stall"] = False
                record["stall_servings"] = prev.get(
                    "stall_servings", 0)
                if prev.get("ceiling"):
                    record["ceiling"] = prev["ceiling"]
            writer.append("cells.jsonl", record)
            written.append(record)
    return written
