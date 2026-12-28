"""CLI entrypoint for the Fiesta SQLite WAL primary state store.

Extracted from classifier/state_store.py to keep core store logic below the
700-line module creep band while preserving re-export compatibility.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

from classifier.state_verify import (
    DEFAULT_DB_PATH,
    DEFAULT_LEDGER_PATH,
    DEFAULT_ROTATE_MAX_ROWS,
    verify_ledger_export,
)


def _main(argv: Optional[Iterable[str]] = None) -> int:
    from classifier.state_store import StateStore

    parser = argparse.ArgumentParser(description="Fiesta SQLite WAL primary state store CLI")
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH), help="Path to SQLite state.db")
    parser.add_argument("--status", action="store_true", help="Print live store status and pragma diagnostics")
    parser.add_argument(
        "--rebuild-index",
        nargs="?",
        const=str(DEFAULT_LEDGER_PATH),
        help="Replace rounds_index from a JSONL ledger snapshot",
    )
    parser.add_argument(
        "--import-jsonl",
        nargs="?",
        const=str(DEFAULT_LEDGER_PATH),
        help="Idempotently import/merge rounds from a JSONL ledger snapshot",
    )
    parser.add_argument(
        "--export-ledger",
        nargs="?",
        const=str(DEFAULT_LEDGER_PATH),
        help="Export rounds_index to deterministic sorted JSONL",
    )
    parser.add_argument(
        "--export-jsonl",
        nargs="?",
        const=str(DEFAULT_LEDGER_PATH),
        help="Export rounds_index to deterministic sorted JSONL with SHA-256 summary",
    )
    parser.add_argument(
        "--verify-export",
        nargs="?",
        const=str(DEFAULT_LEDGER_PATH),
        help="Verify uniqueness, canonical format, and optional DB parity of a JSONL export",
    )
    parser.add_argument(
        "--rotate-max-rows",
        type=int,
        default=DEFAULT_ROTATE_MAX_ROWS,
        help="Row threshold above which rotation_recommended is true",
    )
    parser.add_argument(
        "--view",
        choices=["rounds", "slices", "jobs", "proposals"],
        help="View stored rows as JSON",
    )
    parser.add_argument("--round-id", help="Filter rounds or slice_metrics by round_id")
    parser.add_argument("--slice-tag", help="Filter slice_metrics by slice_tag")
    parser.add_argument("--limit", type=int, help="Limit returned round rows")
    parser.add_argument("--query", help="Run a read-only SQL query against state.db")
    parser.add_argument(
        "--insert-round-json",
        help="Path to a JSON file containing one ledger round entry",
    )
    parser.add_argument(
        "--also-export",
        nargs="?",
        const=str(DEFAULT_LEDGER_PATH),
        help="Optional deterministic JSONL export path after --insert-round-json",
    )
    parser.add_argument(
        "--insert-slice-json",
        help="Path to a JSON file containing a list of slice_metrics rows",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.verify_export is not None:
        problems = verify_ledger_export(args.verify_export, db_path=args.db)
        print(json.dumps({"ok": not problems, "problems": problems}, indent=2))
        return 1 if problems else 0

    with StateStore(args.db) as store:
        if args.status:
            print(json.dumps(store.status(rotate_max_rows=args.rotate_max_rows), indent=2))
            return 0
        if args.rebuild_index is not None:
            n = store.rebuild_index(args.rebuild_index)
            print(json.dumps({"rebuilt_rounds": n, "db": str(args.db)}))
            return 0
        if args.import_jsonl is not None:
            res = store.import_jsonl(args.import_jsonl, replace=False)
            res["db"] = str(args.db)
            print(json.dumps(res))
            return 0
        if args.insert_round_json is not None:
            import sqlite3
            entry = json.loads(Path(args.insert_round_json).read_text(encoding="utf-8"))
            frame = entry.get("frame")
            run_id = frame.get("run_id") if isinstance(frame, dict) else None
            if run_id is None or str(run_id).strip() == "":
                print(json.dumps({"ok": False, "error": "missing or empty frame.run_id"}))
                return 1
            try:
                round_pk = store.insert_round(entry)
            except sqlite3.IntegrityError as exc:
                print(json.dumps({"ok": False, "error": f"integrity error: {exc}"}))
                return 1
            out: Dict[str, Any] = {"inserted_id": round_pk, "round_id": str(entry["round_id"])}
            if args.also_export is not None:
                out["export"] = store.export_snapshot(
                    args.also_export, rotate_max_rows=args.rotate_max_rows
                )
            print(json.dumps(out))
            return 0
        if args.insert_slice_json is not None:
            rows = json.loads(Path(args.insert_slice_json).read_text(encoding="utf-8"))
            for row in rows:
                store.upsert_slice_metric(**row)
            print(json.dumps({"upserted_slices": len(rows)}))
            return 0
        if args.export_jsonl is not None:
            res = store.export_snapshot(
                args.export_jsonl, rotate_max_rows=args.rotate_max_rows
            )
            print(json.dumps(res))
            return 0
        if args.export_ledger is not None:
            n = store.export_ledger(args.export_ledger)
            print(json.dumps({"exported_rounds": n, "out": str(args.export_ledger)}))
            return 0
        if args.query is not None:
            print(json.dumps(store.execute_readonly(args.query), indent=2))
            return 0
        if args.view == "rounds":
            print(json.dumps(store.query_rounds(args.round_id, args.limit), indent=2))
            return 0
        if args.view == "slices":
            print(json.dumps(store.get_slice_metrics(args.round_id, args.slice_tag), indent=2))
            return 0
        if args.view == "jobs":
            print(json.dumps(store.get_jobs(), indent=2))
            return 0
        if args.view == "proposals":
            print(json.dumps(store.get_proposals(), indent=2))
            return 0
        parser.print_help()
        return 0
