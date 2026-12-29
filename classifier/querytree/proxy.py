"""The proxy path: DECIDED-BY-PROXY under the strictness ordering.

The ordering is store data (strictness_ordering.json); a zero-hit
node is decided by its nearest priced one-property neighbour at
equal-or-greater strictness, the decision naming all three.
"""
import json
import pathlib

from .expand import variants
from .store import node_hash


def load_ordering(store):
    """The store's strictness ordering, as data."""
    path = pathlib.Path(store) / "strictness_ordering.json"
    return json.loads(path.read_text())


def _strictness(node, ordering):
    ranks = ordering["kinds_ranked_strictest_first"]
    kinds = [leg["kind"] for leg in node.get("legs") or []]
    if not kinds:
        return len(ranks)
    return min(ranks.index(k) if k in ranks else len(ranks) for k in kinds)


def decide_by_proxy(store, node, priced, vocab):
    """Decide a zero-hit node from its nearest priced neighbour.

    priced maps node hashes to faces. Returns the decision record,
    or None when no priced one-property neighbour stands.
    """
    ordering = load_ordering(store)
    own = _strictness(node, ordering)
    best = None
    for prop, cand in variants(node, vocab):
        face = priced.get(node_hash(cand))
        if face is None:
            continue
        if _strictness(cand, ordering) > own:
            continue
        best = {"state": "DECIDED-BY-PROXY", "node": node.get("form_id"),
                "proxy": cand.get("form_id") or node.get("form_id"),
                "property": prop,
                "bound_direction": "at-or-stricter",
                "proxy_face": face}
        break
    return best
