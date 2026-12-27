"""Regression tests for case-variant JSON struct keys in analytics_duckdb."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from classifier.analytics_duckdb import query_jsonl, summarize_ledger_jsonl


def test_cross_row_case_variant_keys_preserved() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        jsonl = Path(tmp) / "case_cross.jsonl"
        rows = [
            {"round_id": "r1", "frame": {"counts": {"explicit_none_bound": 3}}},
            {"round_id": "r2", "frame": {"counts": {"EXPLICIT_NONE_bound": 7}}},
            {"round_id": "r3", "frame": {"counts": {"other": 1}}},
        ]
        jsonl.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

        summary = summarize_ledger_jsonl(jsonl)
        assert summary["row_count"] == 3
        assert summary["round_ids"] == ["r1", "r2", "r3"]
        assert "case_variant_keys_normalized" in summary
        assert any("EXPLICIT_NONE_bound->explicit_none_bound" in x for x in summary["case_variant_keys_normalized"])

        got = query_jsonl(
            jsonl,
            sql="SELECT round_id, frame.counts.explicit_none_bound AS c FROM data ORDER BY round_id",
        )
        assert got == [
            {"round_id": "r1", "c": 3},
            {"round_id": "r2", "c": 7},
            {"round_id": "r3", "c": None},
        ]


def test_same_object_case_collision_disambiguated() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        jsonl = Path(tmp) / "case_same.jsonl"
        rows = [
            {"round_id": "r1", "metrics": {"Total": 10, "total": 20}},
        ]
        jsonl.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

        summary = summarize_ledger_jsonl(jsonl)
        assert summary["row_count"] == 1
        assert "case_variant_keys_normalized" in summary
        got = query_jsonl(jsonl, sql="SELECT metrics.Total AS a, metrics.Total_case2 AS b FROM data")
        assert got == [{"a": 10, "b": 20}]


if __name__ == "__main__":
    test_cross_row_case_variant_keys_preserved()
    test_same_object_case_collision_disambiguated()
    print("test_duckdb_case_keys: all passed")
