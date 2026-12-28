"""Regression tests for state_store -> state_cli re-export and frame.run_id guards."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from classifier import state_cli, state_store
from classifier.check_ledger_forms import check_rounds_ledger_schema


def test_main_reexport_identity() -> None:
    assert state_store._main is state_cli._main


def test_insert_round_json_rejects_missing_and_duplicate_run_id() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "guards.db"

        p_missing = Path(tmp) / "missing.json"
        p_missing.write_text(json.dumps({"round_id": "g1", "frame": {}}), encoding="utf-8")
        assert state_store._main(["--db", str(db), "--insert-round-json", str(p_missing)]) == 1

        p_blank = Path(tmp) / "blank.json"
        p_blank.write_text(json.dumps({"round_id": "g2", "frame": {"run_id": "   "}}), encoding="utf-8")
        assert state_store._main(["--db", str(db), "--insert-round-json", str(p_blank)]) == 1

        p_ok = Path(tmp) / "ok.json"
        p_ok.write_text(
            json.dumps({"round_id": "g3", "frame": {"run_id": "g3-unique-run"}}),
            encoding="utf-8",
        )
        assert state_store._main(["--db", str(db), "--insert-round-json", str(p_ok)]) == 0

        p_dup = Path(tmp) / "dup.json"
        p_dup.write_text(
            json.dumps({"round_id": "g4", "frame": {"run_id": "g3-unique-run"}}),
            encoding="utf-8",
        )
        assert state_store._main(["--db", str(db), "--insert-round-json", str(p_dup)]) == 1


def test_rounds_ledger_schema_gate_clean() -> None:
    assert check_rounds_ledger_schema() == []


if __name__ == "__main__":
    test_main_reexport_identity()
    test_insert_round_json_rejects_missing_and_duplicate_run_id()
    test_rounds_ledger_schema_gate_clean()
    print("test_state_cli_guards: all passed")
