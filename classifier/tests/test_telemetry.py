"""Tests for classifier.telemetry computed read-only metrics."""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from classifier import telemetry
from classifier.state_verify import verify_ledger_export


def test_ledger_telemetry_matches_verifier() -> None:
    ledger = REPO_ROOT / "classifier" / "rounds" / "ledger.jsonl"
    data = telemetry.compute_ledger_telemetry(ledger)
    assert data["rows"] >= 138
    assert data["unique_run_ids"] <= data["rows"]
    assert data["duplicate_run_id_findings"] == len(
        verify_ledger_export(ledger)
    )
    assert data["carried_r85"] == data["carried_by_source"].get("r85", 0)
    assert isinstance(data["latest_round_id"], str) and data["latest_round_id"]


def test_form_binding_telemetry_invariants() -> None:
    forms_dir = REPO_ROOT / "classifier" / "forms"
    data = telemetry.compute_form_binding_telemetry(forms_dir)
    assert data["total"] == data["bound"] + data["inert"]
    assert data["total"] > 0
    assert data["by_class"]
    assert sum(v["bound"] for v in data["by_class"].values()) == data["bound"]
    assert sum(v["inert"] for v in data["by_class"].values()) == data["inert"]
    assert 0.0 <= data["ratio"] <= 1.0


def test_repo_telemetry_cwd_independent() -> None:
    data = telemetry.compute_repo_telemetry(REPO_ROOT)
    assert "ledger" in data and "forms" in data
    assert data["ledger"]["rows"] >= 138
    assert data["forms"]["total"] >= 380


if __name__ == "__main__":
    test_ledger_telemetry_matches_verifier()
    test_form_binding_telemetry_invariants()
    test_repo_telemetry_cwd_independent()
    print("test_telemetry: all passed")
