"""CEILING: a cell's upper bound, priced over that cell.
The greedy path prices single additions in improving order,
with a bounded pair probe at a stall; the budget binds inside."""
from . import expand as expand_mod
from . import screen as screen_mod
from .store import node_hash, read_chain
import pathlib

PROBE_SINGLES = 8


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


class _Deferred(Exception):
    """The priced-combination budget is spent; defer on record."""


def greedy_ceiling(store, cell, face_of, budget):
    """Price a cell's combinations greedily to its ceiling.
    The budget binds inside the loop; a stall runs one pair probe."""
    cands = neighbours(store, cell)
    base = serving_nodes(store, cell)
    tried = 0

    def price(nodes):
        nonlocal tried
        if tried >= budget:
            raise _Deferred
        tried += 1
        return face_of(nodes)

    def score(face):
        return (min(face["precision"], face["recall"]),
                face["precision"] + face["recall"])

    chosen, path, probed = [], [], False
    remaining = list(cands)
    try:
        best = price(list(base))
        while remaining:
            winner, winner_face, solos = None, None, []
            for cand in remaining:
                face = price(list(base) + chosen + [cand])
                solos.append((score(face), cand))
                if winner is None or score(face) > score(winner_face):
                    winner, winner_face = cand, face
            if winner is not None and score(winner_face) > score(best):
                chosen.append(winner)
                remaining.remove(winner)
                path.append(winner.get("parent") + ":"
                            + winner.get("delta", ""))
                best = winner_face
                continue
            if probed:
                break
            probed = True
            top = [c for _, c in sorted(
                solos, key=lambda s: s[0], reverse=True)[:PROBE_SINGLES]]
            pair, pair_face = None, None
            for i in range(len(top)):
                for j in range(i + 1, len(top)):
                    face = price(list(base) + chosen + [top[i], top[j]])
                    if pair is None or score(face) > score(pair_face):
                        pair, pair_face = (top[i], top[j]), face
            if pair is not None and score(pair_face) > score(best):
                chosen.extend(pair)
                for cand in pair:
                    remaining.remove(cand)
                    path.append("pair:" + cand.get("parent") + ":"
                                + cand.get("delta", ""))
                best = pair_face
                continue
            break
    except _Deferred:
        return {"cell": cell, "state": "deferred",
                "enumerated": len(cands), "budget": budget,
                "combinations_tried": tried,
                "unpriced_remaining": len(cands) - len(chosen),
                "path": path}
    reached = best["precision"] >= 0.90 and best["recall"] >= 0.90
    return {"cell": cell,
            "state": "unadopted" if reached else "at-ceiling",
            "basis": "greedy path with bounded pair probe",
            "enumerated": len(cands), "budget": budget,
            "combinations_tried": tried,
            "unpriced_remaining": len(remaining) if reached else 0,
            "best_face": best, "path": path}
