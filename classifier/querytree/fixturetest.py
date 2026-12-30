"""The fixture test: the generative stage's first verification.

Recovery is measured per construction family against the corpus's
planted pairs, with the false-discovery face beside it. The test
validates discovery mechanics; it never prices.
"""
from . import pairs as pairs_mod

POOLING_FLOOR = 10


def run(store, rows, planted, budget=100000):
    """Run extraction over a corpus and score it against its truth."""
    result = pairs_mod.extract(store, rows, budget)
    emitted = {}
    for rec in result["pairs"]:
        for doc in rec["docs"]:
            emitted[(doc, rec["anchor"], rec["form"], rec["width"])] = rec
    fams = {}
    recovered = 0
    for p in planted:
        fam = fams.setdefault(p["family"], {"planted": 0, "recovered": 0})
        fam["planted"] += 1
        if (p["doc"], p["anchor"], p["form"], p["width"]) in emitted:
            fam["recovered"] += 1
            recovered += 1
    planted_keys = {(p["doc"], p["anchor"], p["form"], p["width"])
                    for p in planted}
    false_discovery = sum(1 for k in emitted if k not in planted_keys)
    per_family = []
    pooled = {"planted": 0, "recovered": 0}
    for name in sorted(fams):
        fam = fams[name]
        row = {"family": name, "planted": fam["planted"],
               "recovered": fam["recovered"],
               "recovery": round(fam["recovered"] / fam["planted"], 4)
               if fam["planted"] else None}
        per_family.append(row)
        if fam["planted"] < POOLING_FLOOR:
            pooled["planted"] += fam["planted"]
            pooled["recovered"] += fam["recovered"]
    if pooled["planted"]:
        pooled["recovery"] = round(
            pooled["recovered"] / pooled["planted"], 4)
    return {
        "planted": len(planted), "recovered": recovered,
        "recovery": round(recovered / len(planted), 4) if planted else None,
        "per_family": per_family, "pooled_small_families": pooled,
        "emitted_pairs": result["pairs_emitted"],
        "false_discovery": false_discovery,
        "false_discovery_share": round(
            false_discovery / max(1, len(emitted)), 4),
        "extraction_face": {k: result[k] for k in (
            "anchors_total", "anchors_served", "budget_stopped",
            "statistics_face")},
    }
