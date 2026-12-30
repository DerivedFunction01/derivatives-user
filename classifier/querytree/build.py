"""Seed authoring: the derivation the fixed seed was made by.
Its outputs ship as the seed; it is not an operator start path.
Deterministic entire: no timestamps, byte-identical replays."""
import hashlib
import json
import pathlib

ERA_MAP = {
    "pre133": "pre2001", "fas133": "fas133", "fas161": "fas161",
    "offsetting": "offsetting_asu", "asu2017": "offsetting_asu",
}


def derive_context_sets(nodes):
    """The derived context-word sets, one per risk class.
    Words attested around the class's bound legs (in leg surface
    forms and or_series items, the anchor tokens excluded) in at
    least three distinct bound forms; every set stands UNTESTED."""
    from . import anchors as anchors_mod
    per_class = {}
    for node in nodes:
        if not node.get("bound"):
            continue
        cls = node.get("risk_class")
        anchors_here = set()
        words = set()
        for leg in node.get("legs") or []:
            for text in anchors_mod._leg_texts({"legs": [leg]}):
                toks = anchors_mod.tokens(text)
                if toks:
                    anchors_here.add(toks[0])
                    words.update(toks)
        for item in node.get("or_series") or []:
            if isinstance(item, str):
                words.update(anchors_mod.tokens(item))
        entry = per_class.setdefault(cls, {"anchors": set(),
                                           "forms": {}})
        entry["anchors"] |= anchors_here
        for word in words - anchors_here:
            entry["forms"].setdefault(word, set()).add(node["form_id"])
    sets = {}
    for cls, entry in sorted(per_class.items()):
        words = sorted(w for w, forms in entry["forms"].items()
                       if len(forms) >= 3)
        if words:
            sets[f"{cls}-context"] = {
                "risk_class": cls, "words": words,
                "state": "UNTESTED",
                "basis": "seed-authoring derivation, floor 3"}
    return sets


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


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def norm_leg(leg):
    if "phrase" in leg:
        return {"kind": "phrase", "phrase": leg["phrase"]}
    if "token" in leg:
        return {"kind": "token", "token": leg["token"]}
    if "between" in leg:
        return {
            "kind": "between", "between": leg["between"],
            "between_width": leg.get("max_width"),
        }
    if "near_phrase" in leg:
        return {"kind": "near_phrase", "near_phrase": leg["near_phrase"]}
    if "near_chain" in leg:
        return {
            "kind": "near_chain", "near_chain": leg["near_chain"],
            "near_widths": leg.get("widths"),
        }
    return {"kind": "other", "raw_keys": sorted(leg.keys())}


def normalize(rec):
    leaf = (rec.get("pattern") or {}).get("leaf")
    node = {
        "form_id": rec["id"],
        "risk_class": rec.get("class"),
        "state_claim": rec.get("state_claim"),
        "era_branches": sorted({ERA_MAP[e] for e in
                                rec.get("era_branches") or []}),
        "era_lossy": len({"offsetting", "asu2017"}
                         & set(rec.get("era_branches") or [])) == 1,
        "bound": isinstance(leaf, dict),
        "source": rec.get("source"),
    }
    if isinstance(leaf, dict):
        node["legs"] = [norm_leg(l) for l in leaf.get("legs") or []]
        node["or_series"] = leaf.get("or_series") or []
        sent = leaf.get("sentence") or {}
        if "fy_window" in sent:
            node["fy_window"] = {"value": sent["fy_window"],
                                 "provenance": "formset"}
        node["negations"] = [
            {
                "legs": [norm_leg(l) for l in n.get("legs") or []],
                "or_series": n.get("or_series") or [],
                "scope": n.get("scope"),
                "scope_provenance": "formset",
            }
            for n in leaf.get("negations") or []
        ]
        if leaf.get("exclude_boilerplate"):
            node["exclude_boilerplate"] = sorted(
                leaf["exclude_boilerplate"])
        if leaf.get("sections"):
            node["sections"] = leaf["sections"]
    return node


def frontier_size(nodes):
    """One-property neighbours per seed node (upper bound)."""
    total = 0
    for n in nodes:
        c = 0
        c += len(CLAIMS) - 1
        c += len(GEN4)
        for leg in n.get("legs") or []:
            if leg["kind"] == "between":
                c += BETWEEN_CEILING - 1
            if leg["kind"] == "near_chain":
                c += len(NEAR_WIDTHS) - 1
        c += 1
        c += len(n.get("negations") or [])
        c += BOILERPLATE_CLASSES
        total += c
    return total


def derive_nodes(forms_dir):
    """Normalize a tree's form records into the seed node list."""
    recs = []
    for f in sorted(pathlib.Path(forms_dir).glob("*.json")):
        d = json.loads(f.read_text())
        if isinstance(d, dict) and "id" in d:
            recs.append(d)
    nodes, quarantined = [], []
    for r in recs:
        try:
            nodes.append(normalize(r))
        except Exception as exc:
            quarantined.append({"form_id": r.get("id"),
                                "reason": str(exc)})
    nodes.sort(key=lambda n: sha(canon(n)))
    return nodes, quarantined, len(recs)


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
