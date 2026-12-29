"""EXPAND: one-property candidate generation over the seed nodes.

Each candidate differs from its named parent in exactly one property;
width variants draw from the store's attested vocabularies (seed
data), and duplicates die at insert by canonical hash, counted.
"""
from .store import node_hash

CLAIMS = ["ACTIVE_YE", "EXITED_YE", "EXPLICIT_NONE", "UNSPLIT_MENTION"]
GEN4 = ["pre2001", "fas133", "fas161", "offsetting_asu"]


def variants(node, vocab):
    """Yield (property, candidate) pairs, one property changed each."""
    base = {k: v for k, v in node.items() if k != "form_id"}
    for claim in CLAIMS:
        if claim != node.get("state_claim"):
            cand = dict(base, state_claim=claim)
            yield "state_claim", cand
    eras = set(node.get("era_branches") or [])
    for era in GEN4:
        cand = dict(base, era_branches=sorted(eras ^ {era}))
        yield "era_branches", cand
    for i, leg in enumerate(node.get("legs") or []):
        if leg["kind"] == "between":
            for w in sorted(vocab["between"]):
                if w != leg.get("between_width"):
                    legs = list(node["legs"])
                    legs[i] = dict(leg, between_width=w)
                    yield "between_width", dict(base, legs=legs)
        if leg["kind"] == "near_chain":
            for w in sorted(vocab["near"]):
                if [w] != leg.get("near_widths"):
                    legs = list(node["legs"])
                    legs[i] = dict(leg, near_widths=[w])
                    yield "near_width", dict(base, legs=legs)
    fy = node.get("fy_window", {}).get("value")
    for v in (2, 3):
        if v != fy:
            cand = dict(base, fy_window={"value": v, "provenance": "formset"})
            yield "fy_window", cand


def expand(writer, nodes, budget, seen, vocab):
    """Fold up to budget new candidates; returns the round's counts."""
    counts = {"expanded": 0, "duplicates": 0, "considered": 0}
    for node in nodes:
        for prop, cand in variants(node, vocab):
            if counts["expanded"] >= budget:
                return counts
            counts["considered"] += 1
            cand = dict(cand, parent=node["form_id"], delta=prop,
                        state="GENERATED")
            h = node_hash(cand)
            if h in seen:
                counts["duplicates"] += 1
                continue
            seen.add(h)
            writer.append("candidates.jsonl", cand)
            counts["expanded"] += 1
    return counts
