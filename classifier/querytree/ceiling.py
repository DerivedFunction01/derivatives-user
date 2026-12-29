"""CEILING: a cell's upper bound, priced over that cell.
The greedy path prices single additions in improving order;
every step is named on the record, so the path is evidence."""
from . import expand as expand_mod
from . import screen as screen_mod
from .store import node_hash, read_chain
import pathlib


def serving_nodes(store, cell):
    """Bound seed nodes serving a cell (class, era) pair."""
    cls, era = cell.split("|")
    out = []
    path = pathlib.Path(store) / "nodes.jsonl"
    for e in read_chain(path):
        n = e["node"]
        if n.get("risk_class") == cls and n.get("bound") \
                and era in (n.get("era_branches") or []):
            out.append(n)
    return out


def neighbours(store, cell):
    """The cell's one-step neighbour candidates, hash-distinct."""
    vocab = screen_mod.load_vocabularies(store)
    seen, out = set(), []
    for node in serving_nodes(store, cell):
        for prop, cand in expand_mod.variants(node, vocab):
            cand = dict(cand, parent=node["form_id"], delta=prop)
            h = node_hash(cand)
            if h not in seen:
                seen.add(h)
                out.append(cand)
    return out


def greedy_ceiling(store, cell, face_of, budget):
    """Price a cell's combinations greedily to its ceiling.
    face_of prices a candidate set; budget bounds the count of
    priced combinations, past which the cell defers on record."""
    cands = neighbours(store, cell)
    if len(cands) > budget:
        return {"cell": cell, "state": "deferred",
                "enumerated": len(cands), "budget": budget,
                "combinations_tried": 0,
                "unpriced_remaining": len(cands), "path": []}
    base = serving_nodes(store, cell)
    tried = 0

    def score(face):
        return (min(face["precision"], face["recall"]),
                face["precision"] + face["recall"])

    best = face_of(list(base))
    tried += 1
    chosen, remaining, path = [], list(cands), []
    while remaining:
        winner, winner_face = None, None
        for cand in remaining:
            face = face_of(list(base) + chosen + [cand])
            tried += 1
            if winner is None or score(face) > score(winner_face):
                winner, winner_face = cand, face
        if winner is None or score(winner_face) <= score(best):
            break
        chosen.append(winner)
        remaining.remove(winner)
        path.append(winner.get("parent") + ":" + winner.get("delta", ""))
        best = winner_face
    reached = best["precision"] >= 0.90 and best["recall"] >= 0.90
    return {"cell": cell,
            "state": "unadopted" if reached else "at-ceiling",
            "enumerated": len(cands), "budget": budget,
            "combinations_tried": tried,
            "unpriced_remaining": 0 if not reached else len(remaining),
            "best_face": best, "path": path}
