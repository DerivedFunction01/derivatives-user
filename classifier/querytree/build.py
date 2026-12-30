"""Era derivation and seed-chain helpers carried on the engine branch.
The seed-derivation remainder (derive_nodes, frontier_size,
derive_context_sets) stayed behind at the transfer; the era
derivation and the helpers below transfer.
Deterministic entire: no timestamps, byte-identical replays.

Normalization lives in normalize.py and canonical form and
hashing in store.py; this module consumes both, defines neither.
"""
import json
import pathlib

from .normalize import ERA_MAP, load_formset, norm_leg, \
    normalize_record
from .store import canon, sha


def load_era_bands():
    """The era bands from their single home, the seed's table."""
    seed = pathlib.Path(__file__).parent / "seed"
    return json.loads((seed / "era_bands.json").read_text())["bands"]


def era_of_year(year, bands=None):
    """The era a filing year stands in, or None outside the bands."""
    for band in (bands or load_era_bands()):
        if band.get("min_year", -10**9) <= year \
                <= band.get("max_year", 10**9):
            return band["era"]
    return None


GEN4 = [b["era"] for b in load_era_bands()]
CLAIMS = ["ACTIVE_YE", "EXITED_YE", "EXPLICIT_NONE", "UNSPLIT_MENTION"]
NEAR_WIDTHS = [6, 8, 10, 15, 20, 35]
BETWEEN_CEILING = 8
BOILERPLATE_CLASSES = 38


def derive_widths(nodes):
    """The attested width vocabularies, from the nodes' legs."""
    between, near = set(), set()
    for n in nodes:
        for leg in n.get("legs") or []:
            if leg["kind"] == "between" and leg.get("between_width"):
                between.add(leg["between_width"])
            if leg["kind"] == "near_chain":
                near.update(leg.get("near_widths") or [])
    governing = sorted(between | near)
    provenance = {}
    for w in governing:
        provenance[str(w)] = ("both" if w in between and w in near
                              else "between" if w in between else "near")
    return {
        "basis": "the seed population's attested widths, read from "
                 "the seed nodes at build",
        "between_widths": sorted(between),
        "near_widths": sorted(near),
        "governing_widths": governing,
        "governing_provenance": provenance,
        "governing_basis": "the union of the attested near and "
                           "between widths, per the generative "
                           "mining plan (N-1)",
    }


def chain_lines(nodes):
    """The hash-chained JSONL lines for a node list, as text."""
    prev, lines = "", []
    for n in nodes:
        h = sha(canon(n))
        lines.append(canon({"hash": h, "prev": prev, "node": n}))
        prev = h
    return "".join(l + "\n" for l in lines)


def constructions_and_frontier(census):
    """The census-derived seed chains, from the census basis.
    Package data: never derived from an operator's forms tree."""
    fams = census["families"]
    realized = [f for f in fams if f["status"].startswith("R")]
    partial = [f for f in fams if f["status"] == "P"]
    in_basis = [f for f in realized if not f["id"].startswith("CTRL")]
    control = [f for f in realized if f["id"].startswith("CTRL")]
    constructions = [{
        "family": f["id"], "name": f["name"], "state": "GENERATED",
        "attested_scope": f["attested_scope"],
        "realized_by": f["realized_by"],
        "control": f["id"].startswith("CTRL"),
    } for f in in_basis + control]
    residue = ["F7", "F11", "F12", "F13", "F14", "F23"]
    frontier = [
        {"frontier": f["id"], "kind": "partial-family",
         "state": "FRONTIER",
         "cells_represented": "inside the pooled 22 (split unpublished)"}
        for f in partial
    ] + [
        {"frontier": fid, "kind": "unrealized-residue",
         "state": "FRONTIER",
         "cells_represented": "inside the 24 re-derivation cells"}
        for fid in residue
    ] + [
        {"frontier": "gen-proximity", "kind": "unattested-construction",
         "state": "FRONTIER", "family": "G1",
         "target": "an attested proximity construction or a priced "
                   "absence"},
    ]
    return constructions, frontier
