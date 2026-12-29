"""PRICE (held): the interlock reads the hold state at fire time.

Under the delivery hold the stage refuses and the refusal is a round
state; past the hold it prices nodes over a named basis from slices.
"""
import json
import pathlib

from .store import sha


def hold_state(store):
    """The engine's delivery hold state, read at fire time."""
    path = pathlib.Path(store) / "hold.json"
    if not path.exists():
        return {"price_mine_hold": True, "basis": "no hold file: held"}
    return json.loads(path.read_text())


def price(store, hits_path, node_ids):
    """Price nodes over a hits slice, or refuse under the hold."""
    hold = hold_state(store)
    if hold.get("price_mine_hold"):
        return {"state": "refused-held", "basis": hold.get("basis")}
    rows = [json.loads(l) for l in
            pathlib.Path(hits_path).read_text().splitlines() if l.strip()]
    if not node_ids:
        node_ids = sorted({r["form_id"] for r in rows if r.get("form_id")})
    fingerprint = sha(pathlib.Path(hits_path).read_text())
    degenerate = sum(1 for r in rows if not r.get("body"))
    faces = {}
    for nid in node_ids:
        hits = {r["doc"] for r in rows if r.get("form_id") == nid}
        gold = {r["doc"]: r["gold"] for r in rows if r.get("gold")}
        tp = sum(1 for d in hits if gold.get(d) in ("ACTIVE_YE", "EXITED_YE"))
        fp = len(hits) - tp
        fn = sum(1 for d, g in gold.items()
                 if g in ("ACTIVE_YE", "EXITED_YE") and d not in hits)
        faces[nid] = {"tp": tp, "fp": fp, "fn": fn}
    return {"state": "priced", "faces": faces,
            "basis": {"frame_fingerprint": fingerprint,
                      "degenerate_documents": degenerate}}
