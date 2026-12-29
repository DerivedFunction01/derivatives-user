"""Width tuner: per form, sweep the attested widths
({form, width, tp, fp, fn}) and pick the highest-F1 width
clearing the bar, flagged when none clears. JSON artifact."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path


def _face(tp: int, fp: int, fn: int) -> dict:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def tune(rows: list[dict], bar: float = 0.9) -> dict:
    by_form: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_form[str(row["form"])].append(row)
    forms = {}
    for form, form_rows in sorted(by_form.items()):
        sweep = []
        for row in sorted(form_rows, key=lambda r: r["width"]):
            face = _face(int(row["tp"]), int(row["fp"]), int(row["fn"]))
            sweep.append({"width": row["width"], **face})
        clearing = [s for s in sweep if s["precision"] >= bar]
        pool = clearing if clearing else sweep
        pick = max(pool, key=lambda s: (s["f1"], -s["width"]))
        forms[form] = {
            "sweep": sweep,
            "pick": pick["width"],
            "pick_face": {k: pick[k] for k in ("precision", "recall", "f1")},
            "pick_clears_bar": bool(clearing),
        }
    return {"bar": bar, "forms": forms}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--in", dest="source", required=True)
    parser.add_argument("--out", dest="target", required=True)
    parser.add_argument("--bar", type=float, default=0.9)
    args = parser.parse_args()
    rows = [
        json.loads(line)
        for line in Path(args.source).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    artifact = tune(rows, bar=args.bar)
    Path(args.target).write_text(
        json.dumps(artifact, indent=1) + "\n", encoding="utf-8"
    )
    print(f"width_tune: {len(artifact['forms'])} forms -> {args.target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
