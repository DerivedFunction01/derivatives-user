"""Pareto sweep: split candidate faces ({id, tp, fp, fn})
into the (precision, recall) frontier and the dominated
rest, each naming its dominator. Emits a JSON artifact."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def _point(row: dict) -> tuple[float, float]:
    tp, fp, fn = int(row["tp"]), int(row["fp"]), int(row["fn"])
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return precision, recall


def sweep(rows: list[dict]) -> dict:
    points = {str(row["id"]): _point(row) for row in rows}
    frontier = []
    dominated = []
    for candidate, (p, r) in sorted(points.items()):
        dominator = None
        for other, (op, orr) in sorted(points.items()):
            if other == candidate:
                continue
            if op >= p and orr >= r and (op > p or orr > r):
                dominator = other
                break
        entry = {
            "id": candidate,
            "precision": round(p, 4),
            "recall": round(r, 4),
        }
        if dominator is None:
            frontier.append(entry)
        else:
            dominated.append({**entry, "dominated_by": dominator})
    frontier.sort(key=lambda e: (-e["precision"], -e["recall"]))
    return {"frontier": frontier, "dominated": dominated}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--in", dest="source", required=True)
    parser.add_argument("--out", dest="target", required=True)
    args = parser.parse_args()
    rows = [
        json.loads(line)
        for line in Path(args.source).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    artifact = sweep(rows)
    Path(args.target).write_text(
        json.dumps(artifact, indent=1) + "\n", encoding="utf-8"
    )
    print(
        f"pareto_sweep: {len(artifact['frontier'])} frontier, "
        f"{len(artifact['dominated'])} dominated -> {args.target}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
