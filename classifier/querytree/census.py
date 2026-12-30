"""CENSUS: the exhaustive enumeration, produced by reading.

Every dimension the generator varies and every pattern
decomposition over the store's mined windows, counted by
running the generator itself; the record is regenerable
and byte-identical on a re-run over the same store.
"""
import json
import pathlib

from . import expand as expand_mod
from . import patterns as patterns_mod
from .store import read_chain


def dimension_census(store):
    """The census record over a store, in sorted canonical form."""
    store = pathlib.Path(store)
    nodes = [e["node"] for e in read_chain(store / "nodes.jsonl")]
    bound = [n for n in nodes if n.get("bound")]
    ctx = expand_mod.context(store)
    dimensions, touched = {}, {}
    for node in bound:
        seen = set()
        for prop, _cand in expand_mod.variants(node, ctx):
            dimensions[prop] = dimensions.get(prop, 0) + 1
            seen.add(prop)
        for prop in seen:
            touched[prop] = touched.get(prop, 0) + 1
    forms = patterns_mod.pattern_candidates(store)
    families = {}
    for form in forms:
        fam = families.setdefault(form["parent"], {
            "anchor_class": form.get("class"), "patterns": 0,
            "specimens": 0})
        fam["patterns"] += 1
        fam["specimens"] += form.get("specimens", 0)
    vocab = ctx["vocab"]
    return {
        "kind": "dimension-census",
        "bound_nodes": len(bound),
        "dimensions": {k: {"variants": dimensions[k],
                           "nodes": touched[k]}
                       for k in sorted(dimensions)},
        "dimension_total": sum(dimensions.values()),
        "pattern_families": {k: families[k] for k in sorted(families)},
        "pattern_total": len(forms),
        "closed_states": closed_states(store),
        "vocabularies": {
            "between": sorted(vocab["between"]),
            "near": sorted(vocab["near"]),
            "governing": sorted(vocab["governing"]),
            "scopes_generated": list(expand_mod.SCOPES_GENERATED),
            "thresholds": list(expand_mod.THRESHOLDS),
            "context_sets": {k: len(v) for k, v in
                             sorted(ctx["context_sets"].items())},
        },
    }


def closed_states(store):
    """The closed-state enumeration, reproducible from the
    store alone: the cells chain's AT_CEILING cells and the
    dispatch chain's alpha-pruned candidates. Per candidate
    the latest ceiling-price record governs: a re-entry
    record stands the candidate down from the closed set."""
    from . import cells as cells_mod
    latest = cells_mod.latest_cells(store)
    at_ceiling = sorted(c for c, r in latest.items()
                        if r.get("state") == "AT_CEILING")
    standing = {}
    for r in [e["node"] for e in read_chain(store / "dispatch.jsonl")]:
        if r.get("kind") != "ceiling-price":
            continue
        if r.get("alpha_pruned"):
            standing[r["candidate"]] = True
        elif r.get("reentered"):
            standing.pop(r["candidate"], None)
    return {"at_ceiling": at_ceiling,
            "alpha_pruned": sorted(standing)}


def unserved(store, census):
    """Census entries the store's record has never served.
    Served reads the candidates chain: a dimension by its
    delta, a pattern family by a pattern candidate parented
    to the family's anchor. The closed sets read the
    dispatch chain's second-look servings."""
    deltas, pattern_parents = set(), set()
    for e in read_chain(store / "candidates.jsonl"):
        cand = e["node"]
        if cand.get("delta"):
            deltas.add(cand["delta"])
        if cand.get("delta") == "pattern":
            pattern_parents.add(cand.get("parent"))
    looked_cells, looked_cands = set(), set()
    for r in [e["node"] for e in read_chain(store / "dispatch.jsonl")]:
        if r.get("kind") == "second-look":
            if r.get("cell"):
                looked_cells.add(r["cell"])
            if r.get("candidate"):
                looked_cands.add(r["candidate"])
    closed = census.get("closed_states") or {"at_ceiling": [],
                                             "alpha_pruned": []}
    return {
        "dimensions": sorted(
            d for d in census["dimensions"] if d not in deltas),
        "pattern_families": sorted(
            f for f in census["pattern_families"]
            if f not in pattern_parents),
        "closed": {
            "at_ceiling": [c for c in closed["at_ceiling"]
                           if c not in looked_cells],
            "alpha_pruned": [c for c in closed["alpha_pruned"]
                             if c not in looked_cands]},
    }


def census_json(store):
    """The census as canonical JSON (the byte-identity surface)."""
    return json.dumps(dimension_census(store), indent=1,
                      sort_keys=True) + "\n"
