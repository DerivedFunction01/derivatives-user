"""PRICE: the interlock reads the operator's hold at fire time.

Under an operator-set hold the stage refuses and the refusal is a
round state; past it, it prices per label over a named basis.
"""
import json
import pathlib

from .store import read_chain, sha

LABELS = ("ACTIVE_YE", "EXITED_YE", "EXPLICIT_NONE", "NON_MENTION")


def hold_state(store):
    """The operator's hold state for a store, read at fire time.
    Absent means open; a malformed file is a stated state."""
    path = pathlib.Path(store) / "hold.json"
    if not path.exists():
        return {"price_mine_hold": False, "basis": "no operator hold set"}
    try:
        data = json.loads(path.read_text())
    except Exception:
        data = None
    if not isinstance(data, dict):
        return {"price_mine_hold": True, "state": "unreadable-hold",
                "basis": "operator hold file unreadable"}
    return data


def store_population(store):
    """The store's priced population: its seed nodes' form ids."""
    entries = read_chain(pathlib.Path(store) / "nodes.jsonl")
    return sorted(e["node"]["form_id"] for e in entries)


def price(store, hits_path, node_ids=None):
    """Price nodes over a hits slice, or refuse under the hold.

    Faces are per label: precision is the share of the node's hits
    carrying the label, recall the share of its gold claimed.
    """
    hold = hold_state(store)
    if hold.get("price_mine_hold"):
        return {"state": "refused-held", "basis": hold.get("basis")}
    rows = [json.loads(l) for l in
            pathlib.Path(hits_path).read_text().splitlines() if l.strip()]
    if node_ids:
        population = "option --node-ids"
    else:
        node_ids = store_population(store)
        population = "store nodes.jsonl"
    fingerprint = sha(pathlib.Path(hits_path).read_text())
    degenerate = sum(1 for r in rows if not r.get("body"))
    gold = {}
    for r in rows:
        if r.get("gold"):
            gold[r["doc"]] = r["gold"]
    gold_totals = {label: sum(1 for g in gold.values() if g == label)
                   for label in LABELS}
    faces = {}
    for nid in node_ids:
        hits = {r["doc"] for r in rows if r.get("form_id") == nid}
        face = {}
        for label in LABELS:
            tp = sum(1 for d in hits if gold.get(d) == label)
            face[label] = {
                "tp": tp, "claimed": len(hits),
                "precision": tp / len(hits) if hits else 0.0,
                "recall": tp / gold_totals[label] if gold_totals[label] else 0.0,
            }
        faces[nid] = face
    return {"state": "priced", "faces": faces,
            "node_population": population,
            "basis": {"frame_fingerprint": fingerprint,
                      "degenerate_documents": degenerate}}
