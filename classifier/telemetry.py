"""Read-only computed telemetry from the rounds ledger and form set.

Provides deterministic, non-narrated counts required by RULE[16](b):
ledger row counts, carry lineage, forced-gate counts, duplicate frame.run_id
findings (via state_verify.verify_ledger_export), and per-class form-binding
ratios across classifier/forms/.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from classifier import formset
from classifier.state_verify import verify_ledger_export


def compute_ledger_telemetry(ledger_path: Path) -> dict[str, Any]:
    """Return computed summary counts from classifier/rounds/ledger.jsonl."""
    rows = [
        json.loads(line)
        for line in ledger_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    run_ids = [
        str(r.get("frame", {}).get("run_id") or r.get("run_id") or "")
        for r in rows
    ]
    dup_findings = verify_ledger_export(ledger_path)
    forced_gate_rows = sum(
        1
        for r in rows
        if r.get("frame", {}).get("forced_gate") is True
        or "forced-gate" in str(r.get("round_id", "")).lower()
    )
    carried_by_source = Counter(
        str(r["carried_from"]) for r in rows if r.get("carried_from")
    )
    return {
        "rows": len(rows),
        "unique_run_ids": len({rid for rid in run_ids if rid}),
        "forced_gate_rows": forced_gate_rows,
        "carried_r85": carried_by_source.get("r85", 0),
        "carried_by_source": dict(sorted(carried_by_source.items())),
        "duplicate_run_id_findings": len(dup_findings),
        "latest_round_id": rows[-1].get("round_id") if rows else None,
    }


def compute_form_binding_telemetry(forms_dir: Path) -> dict[str, Any]:
    """Return per-class bound/inert/ratio counts from classifier/forms/."""
    fs = formset.load_form_set(forms_dir)
    all_forms = list(fs.forms)
    by_class: dict[str, dict[str, Any]] = {}
    bound_total = 0
    inert_total = 0
    unsplit_inert = 0

    classes = sorted({f.cls for f in all_forms})
    for cls in classes:
        cls_forms = [f for f in all_forms if f.cls == cls]
        bound = sum(1 for f in cls_forms if f.binding is not None)
        inert = len(cls_forms) - bound
        bound_total += bound
        inert_total += inert
        unsplit_inert += sum(
            1
            for f in cls_forms
            if f.binding is None and f.state_claim == "UNSPLIT_MENTION"
        )
        by_class[cls] = {
            "bound": bound,
            "inert": inert,
            "total": len(cls_forms),
            "ratio": round(bound / len(cls_forms), 4) if cls_forms else 0.0,
        }

    total = bound_total + inert_total
    return {
        "total": total,
        "bound": bound_total,
        "inert": inert_total,
        "ratio": round(bound_total / total, 4) if total else 0.0,
        "unsplit_inert": unsplit_inert,
        "by_class": by_class,
    }


def compute_repo_telemetry(repo_root: Path | None = None) -> dict[str, Any]:
    """Compute combined ledger and form-binding telemetry for repo_root."""
    root = repo_root or Path(__file__).resolve().parents[1]
    return {
        "ledger": compute_ledger_telemetry(root / "classifier" / "rounds" / "ledger.jsonl"),
        "forms": compute_form_binding_telemetry(root / "classifier" / "forms"),
    }


if __name__ == "__main__":
    print(json.dumps(compute_repo_telemetry(), indent=2, sort_keys=True))
