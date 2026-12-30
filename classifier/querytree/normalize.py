"""The normalizer: form records and census constructions to nodes.

Era branches normalize from the five-branch list to the four-era
register taxonomy; widths stay two properties, typed separately.
"""
import json
import pathlib

ERA_MAP = {
    "pre133": "pre2001", "fas133": "fas133", "fas161": "fas161",
    "offsetting": "offsetting_asu", "asu2017": "offsetting_asu",
}


def norm_leg(leg):
    if "phrase" in leg:
        return {"kind": "phrase", "phrase": leg["phrase"]}
    if "token" in leg:
        return {"kind": "token", "token": leg["token"]}
    if "between" in leg:
        return {"kind": "between", "between": leg["between"],
                "between_width": leg.get("max_width")}
    if "near_phrase" in leg:
        return {"kind": "near_phrase", "near_phrase": leg["near_phrase"]}
    if "near_chain" in leg:
        return {"kind": "near_chain", "near_chain": leg["near_chain"],
                "near_widths": leg.get("widths")}
    return {"kind": "other", "raw_keys": sorted(leg.keys())}


def normalize_record(rec):
    """One form record to its canonical node bundle."""
    leaf = (rec.get("pattern") or {}).get("leaf")
    branches = rec.get("era_branches") or []
    node = {
        "form_id": rec["id"],
        "risk_class": rec.get("class"),
        "state_claim": rec.get("state_claim"),
        "era_branches": sorted({ERA_MAP[e] for e in branches}),
        "era_lossy": len({"offsetting", "asu2017"} & set(branches)) == 1,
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
            {"legs": [norm_leg(l) for l in n.get("legs") or []],
             "or_series": n.get("or_series") or [],
             "scope": n.get("scope"), "scope_provenance": "formset"}
            for n in leaf.get("negations") or []
        ]
        if leaf.get("exclude_boilerplate"):
            node["exclude_boilerplate"] = sorted(leaf["exclude_boilerplate"])
        if leaf.get("sections"):
            node["sections"] = leaf["sections"]
    return node


def load_formset(forms_dir):
    """Every form record under a forms directory, as raw dicts."""
    recs = []
    for f in sorted(pathlib.Path(forms_dir).glob("*.json")):
        d = json.loads(f.read_text())
        if isinstance(d, dict) and "id" in d:
            recs.append(d)
    return recs
