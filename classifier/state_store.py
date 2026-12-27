"""Primary transactional state store (SQLite WAL mode) for Fiesta (SCHEMA.md §13).

Uses SQLite in WAL mode (var/state/state.db) as the primary transactional store
with DB-controlled monotonic integer IDs and UNIQUE constraints on round_id,
frame.run_id, and disposition payload_sha256. The git-tracked JSONL ledger
(classifier/rounds/ledger.jsonl) is strictly a deterministic export artifact
generated from SQLite via ``--export-jsonl`` / ``export_snapshot()``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from classifier.state_verify import (
    DEFAULT_DB_PATH,
    DEFAULT_LEDGER_PATH,
    DEFAULT_ROTATE_MAX_ROWS,
    SCHEMA_SQL,
    _KNOWN_TABLES,
    _extract_dispositions,
    _extract_run_id,
    verify_ledger_export,
)


def connect(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def connect_readonly(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    path = Path(db_path).resolve()
    uri = f"file:{path}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA query_only=ON")
    return conn


class StateStore:
    """Thread/process-safe SQLite WAL primary state store wrapper."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.conn = connect(self.db_path)
        self.init_schema()

    def _migrate_legacy_rounds_index(self) -> None:
        tables = {
            str(r[0])
            for r in self.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        if "rounds_index" not in tables:
            return
        cols = {
            str(r[1])
            for r in self.conn.execute("PRAGMA table_info(rounds_index)").fetchall()
        }
        if "id" in cols and "run_id" in cols:
            return
        rows = self.conn.execute(
            "SELECT round_id, sort_order, entry_json, updated_at "
            "FROM rounds_index ORDER BY sort_order ASC, round_id ASC"
        ).fetchall()
        self.conn.execute("DROP TABLE IF EXISTS round_dispositions")
        self.conn.execute("ALTER TABLE rounds_index RENAME TO rounds_index_legacy")
        self.conn.execute(
            """
            CREATE TABLE rounds_index (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                round_id TEXT NOT NULL UNIQUE,
                run_id TEXT UNIQUE,
                sort_order INTEGER NOT NULL DEFAULT 0,
                entry_json TEXT NOT NULL,
                updated_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
            )
            """
        )
        self.conn.execute(
            """
            CREATE TABLE round_dispositions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                round_pk INTEGER NOT NULL,
                round_id TEXT NOT NULL,
                disp_index INTEGER NOT NULL,
                payload_sha256 TEXT UNIQUE,
                disposition_json TEXT NOT NULL,
                UNIQUE(round_pk, disp_index),
                FOREIGN KEY (round_pk) REFERENCES rounds_index(id) ON DELETE CASCADE
            )
            """
        )
        for r in rows:
            entry = json.loads(r["entry_json"])
            run_id = _extract_run_id(entry)
            canonical = json.dumps(entry, sort_keys=True, separators=(",", ":"))
            cur = self.conn.execute(
                """
                INSERT INTO rounds_index (round_id, run_id, sort_order, entry_json, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (str(r["round_id"]), run_id, int(r["sort_order"]), canonical, r["updated_at"]),
            )
            round_pk = int(cur.lastrowid)
            for disp_idx, sha, disp_json in _extract_dispositions(entry):
                self.conn.execute(
                    """
                    INSERT INTO round_dispositions
                        (round_pk, round_id, disp_index, payload_sha256, disposition_json)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (round_pk, str(r["round_id"]), disp_idx, sha, disp_json),
                )
        self.conn.execute("DROP TABLE rounds_index_legacy")

    def init_schema(self) -> None:
        with self.conn:
            self._migrate_legacy_rounds_index()
            self.conn.executescript(SCHEMA_SQL)

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "StateStore":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    # -- Writes --

    def _replace_dispositions(
        self, round_pk: int, round_id: str, entry: Dict[str, Any]
    ) -> None:
        self.conn.execute(
            "DELETE FROM round_dispositions WHERE round_pk = ?",
            (round_pk,),
        )
        for disp_idx, sha, disp_json in _extract_dispositions(entry):
            self.conn.execute(
                """
                INSERT INTO round_dispositions
                    (round_pk, round_id, disp_index, payload_sha256, disposition_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (round_pk, round_id, disp_idx, sha, disp_json),
            )

    def insert_round(self, entry: Dict[str, Any], sort_order: Optional[int] = None) -> int:
        """Strictly insert a new round row, letting SQLite assign its monotonic id.

        Raises sqlite3.IntegrityError on duplicate round_id, duplicate frame.run_id,
        or duplicate disposition payload_sha256.
        """
        round_id = str(entry["round_id"])
        run_id = _extract_run_id(entry)
        canonical = json.dumps(entry, sort_keys=True, separators=(",", ":"))
        with self.conn:
            ord_val = int(sort_order) if sort_order is not None else 0
            cur = self.conn.execute(
                """
                INSERT INTO rounds_index (round_id, run_id, sort_order, entry_json, updated_at)
                VALUES (?, ?, ?, ?, strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
                """,
                (round_id, run_id, ord_val, canonical),
            )
            round_pk = int(cur.lastrowid)
            if sort_order is None:
                self.conn.execute(
                    "UPDATE rounds_index SET sort_order = ? WHERE id = ?",
                    (round_pk, round_pk),
                )
            for disp_idx, sha, disp_json in _extract_dispositions(entry):
                self.conn.execute(
                    """
                    INSERT INTO round_dispositions
                        (round_pk, round_id, disp_index, payload_sha256, disposition_json)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (round_pk, round_id, disp_idx, sha, disp_json),
                )
            return round_pk

    def upsert_round(self, entry: Dict[str, Any], sort_order: Optional[int] = None) -> str:
        """Insert a new round or update an existing round_id while enforcing UNIQUE constraints."""
        round_id = str(entry["round_id"])
        run_id = _extract_run_id(entry)
        canonical = json.dumps(entry, sort_keys=True, separators=(",", ":"))
        with self.conn:
            row = self.conn.execute(
                "SELECT id, sort_order FROM rounds_index WHERE round_id = ?",
                (round_id,),
            ).fetchone()
            if row is None:
                ord_val = int(sort_order) if sort_order is not None else 0
                cur = self.conn.execute(
                    """
                    INSERT INTO rounds_index (round_id, run_id, sort_order, entry_json, updated_at)
                    VALUES (?, ?, ?, ?, strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
                    """,
                    (round_id, run_id, ord_val, canonical),
                )
                round_pk = int(cur.lastrowid)
                if sort_order is None:
                    self.conn.execute(
                        "UPDATE rounds_index SET sort_order = ? WHERE id = ?",
                        (round_pk, round_pk),
                    )
            else:
                round_pk = int(row["id"])
                ord_val = int(sort_order) if sort_order is not None else int(row["sort_order"])
                self.conn.execute(
                    """
                    UPDATE rounds_index
                    SET run_id = ?, sort_order = ?, entry_json = ?,
                        updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                    WHERE id = ?
                    """,
                    (run_id, ord_val, canonical, round_pk),
                )
            self._replace_dispositions(round_pk, round_id, entry)
        return round_id

    def upsert_job(
        self,
        job_id: str,
        kind: str,
        state: str,
        frame_hash: Optional[str] = None,
        snapshot: Optional[Dict[str, Any]] = None,
        submitted_at: Optional[str] = None,
        completed_at: Optional[str] = None,
    ) -> None:
        snap_json = json.dumps(snapshot, sort_keys=True) if snapshot is not None else None
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO jobs (job_id, kind, state, frame_hash, snapshot_json, submitted_at, completed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(job_id) DO UPDATE SET
                    kind = excluded.kind,
                    state = excluded.state,
                    frame_hash = COALESCE(excluded.frame_hash, jobs.frame_hash),
                    snapshot_json = COALESCE(excluded.snapshot_json, jobs.snapshot_json),
                    submitted_at = COALESCE(excluded.submitted_at, jobs.submitted_at),
                    completed_at = COALESCE(excluded.completed_at, jobs.completed_at),
                    updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                """,
                (job_id, kind, state, frame_hash, snap_json, submitted_at, completed_at),
            )

    def add_heartbeat(
        self, job_id: str, beat_at: str, progress: Optional[Dict[str, Any]] = None
    ) -> int:
        prog_json = json.dumps(progress, sort_keys=True) if progress is not None else None
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO heartbeats (job_id, beat_at, progress_json) VALUES (?, ?, ?)",
                (job_id, beat_at, prog_json),
            )
            return int(cur.lastrowid)

    def upsert_proposal(
        self,
        proposal_id: str,
        status: str,
        round_id: Optional[str] = None,
        form_id: Optional[str] = None,
        class_id: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> None:
        pay_json = json.dumps(payload, sort_keys=True) if payload is not None else None
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO proposals (proposal_id, round_id, form_id, class_id, status, payload_json)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(proposal_id) DO UPDATE SET
                    round_id = COALESCE(excluded.round_id, proposals.round_id),
                    form_id = COALESCE(excluded.form_id, proposals.form_id),
                    class_id = COALESCE(excluded.class_id, proposals.class_id),
                    status = excluded.status,
                    payload_json = COALESCE(excluded.payload_json, proposals.payload_json),
                    updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                """,
                (proposal_id, round_id, form_id, class_id, status, pay_json),
            )

    def upsert_slice_metric(
        self,
        round_id: str,
        slice_tag: str,
        class_id: str,
        era_branch: str,
        n_filings: int,
        tp: int,
        fp: int,
        fn: int,
        control_denom: Optional[int] = None,
        cert_disagree: Optional[int] = None,
    ) -> None:
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO slice_metrics
                    (round_id, slice_tag, class_id, era_branch, n_filings, tp, fp, fn, control_denom, cert_disagree)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(round_id, slice_tag, class_id, era_branch) DO UPDATE SET
                    n_filings = excluded.n_filings,
                    tp = excluded.tp,
                    fp = excluded.fp,
                    fn = excluded.fn,
                    control_denom = excluded.control_denom,
                    cert_disagree = excluded.cert_disagree
                """,
                (
                    round_id,
                    slice_tag,
                    class_id,
                    era_branch,
                    int(n_filings),
                    int(tp),
                    int(fp),
                    int(fn),
                    control_denom,
                    cert_disagree,
                ),
            )

    def upsert_trie_leaf(
        self,
        batch_id: str,
        leaf_id: str,
        form_id: Optional[str] = None,
        class_id: Optional[str] = None,
        marginal_tp: int = 0,
        marginal_fp: int = 0,
        marginal_fn: int = 0,
        payload: Optional[Dict[str, Any]] = None,
    ) -> None:
        pay_json = json.dumps(payload, sort_keys=True) if payload is not None else None
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO trie_batch_leaves
                    (batch_id, leaf_id, form_id, class_id, marginal_tp, marginal_fp, marginal_fn, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(batch_id, leaf_id) DO UPDATE SET
                    form_id = excluded.form_id,
                    class_id = excluded.class_id,
                    marginal_tp = excluded.marginal_tp,
                    marginal_fp = excluded.marginal_fp,
                    marginal_fn = excluded.marginal_fn,
                    payload_json = excluded.payload_json
                """,
                (batch_id, leaf_id, form_id, class_id, marginal_tp, marginal_fp, marginal_fn, pay_json),
            )

    # -- Reads --

    def get_rounds(self) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT entry_json FROM rounds_index ORDER BY id ASC"
        ).fetchall()
        return [json.loads(r["entry_json"]) for r in rows]

    def get_round_rows(self) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT id, round_id, run_id, sort_order, entry_json, updated_at "
            "FROM rounds_index ORDER BY id ASC"
        ).fetchall()
        return [dict(r) for r in rows]

    def get_dispositions(self, round_id: Optional[str] = None) -> List[Dict[str, Any]]:
        if round_id is not None:
            rows = self.conn.execute(
                "SELECT * FROM round_dispositions WHERE round_id = ? ORDER BY id ASC",
                (round_id,),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM round_dispositions ORDER BY id ASC"
            ).fetchall()
        return [dict(r) for r in rows]

    def query_rounds(
        self,
        round_id: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        clauses: List[str] = []
        params: List[Any] = []
        if round_id is not None:
            clauses.append("round_id = ?")
            params.append(round_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        lim = ""
        if limit is not None:
            lim = " LIMIT ?"
            params.append(int(limit))
        rows = self.conn.execute(
            f"SELECT entry_json FROM rounds_index {where} ORDER BY id ASC{lim}",
            params,
        ).fetchall()
        return [json.loads(r["entry_json"]) for r in rows]

    def execute_readonly(self, sql: str, params: Tuple[Any, ...] = ()) -> List[Dict[str, Any]]:
        ro_conn = connect_readonly(self.db_path)
        try:
            rows = ro_conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]
        finally:
            ro_conn.close()

    def status(self, rotate_max_rows: int = DEFAULT_ROTATE_MAX_ROWS) -> Dict[str, Any]:
        journal_mode = str(self.conn.execute("PRAGMA journal_mode").fetchone()[0])
        busy_timeout = int(self.conn.execute("PRAGMA busy_timeout").fetchone()[0])
        foreign_keys = int(self.conn.execute("PRAGMA foreign_keys").fetchone()[0])
        table_counts = {
            tbl: int(self.conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
            for tbl in _KNOWN_TABLES
        }
        wal_path = Path(f"{self.db_path}-wal")
        wal_bytes = wal_path.stat().st_size if wal_path.is_file() else 0
        db_bytes = self.db_path.stat().st_size if self.db_path.is_file() else 0
        rounds_count = table_counts["rounds_index"]
        return {
            "db_path": str(self.db_path),
            "journal_mode": journal_mode,
            "busy_timeout": busy_timeout,
            "foreign_keys": foreign_keys,
            "db_bytes": db_bytes,
            "wal_bytes": wal_bytes,
            "table_counts": table_counts,
            "rotate_max_rows": int(rotate_max_rows),
            "rotation_recommended": rounds_count >= int(rotate_max_rows),
        }

    def get_slice_metrics(
        self,
        round_id: Optional[str] = None,
        slice_tag: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        clauses: List[str] = []
        params: List[Any] = []
        if round_id is not None:
            clauses.append("round_id = ?")
            params.append(round_id)
        if slice_tag is not None:
            clauses.append("slice_tag = ?")
            params.append(slice_tag)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self.conn.execute(
            f"SELECT * FROM slice_metrics {where} ORDER BY round_id, slice_tag, class_id, era_branch",
            params,
        ).fetchall()
        return [dict(r) for r in rows]

    def get_jobs(self) -> List[Dict[str, Any]]:
        rows = self.conn.execute("SELECT * FROM jobs ORDER BY updated_at DESC, job_id ASC").fetchall()
        return [dict(r) for r in rows]

    def get_proposals(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        if status is not None:
            rows = self.conn.execute(
                "SELECT * FROM proposals WHERE status = ? ORDER BY proposal_id ASC",
                (status,),
            ).fetchall()
        else:
            rows = self.conn.execute("SELECT * FROM proposals ORDER BY proposal_id ASC").fetchall()
        return [dict(r) for r in rows]

    # -- Import / deterministic export (ledger.jsonl is export-only) --

    def import_jsonl(
        self,
        ledger_path: Path | str = DEFAULT_LEDGER_PATH,
        replace: bool = False,
    ) -> Dict[str, Any]:
        path = Path(ledger_path)
        imported = 0
        with self.conn:
            if replace:
                self.conn.execute("DELETE FROM round_dispositions")
                self.conn.execute("DELETE FROM rounds_index")
                self.conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('rounds_index', 'round_dispositions')")
            for raw in path.read_text(encoding="utf-8").splitlines():
                line = raw.strip()
                if not line:
                    continue
                entry = json.loads(line)
                round_id = str(entry["round_id"])
                run_id = _extract_run_id(entry)
                canonical = json.dumps(entry, sort_keys=True, separators=(",", ":"))
                if replace:
                    cur = self.conn.execute(
                        """
                        INSERT INTO rounds_index (round_id, run_id, sort_order, entry_json)
                        VALUES (?, ?, 0, ?)
                        """,
                        (round_id, run_id, canonical),
                    )
                    round_pk = int(cur.lastrowid)
                    self.conn.execute(
                        "UPDATE rounds_index SET sort_order = ? WHERE id = ?",
                        (round_pk, round_pk),
                    )
                else:
                    row = self.conn.execute(
                        "SELECT id FROM rounds_index WHERE round_id = ?",
                        (round_id,),
                    ).fetchone()
                    if row is None:
                        cur = self.conn.execute(
                            """
                            INSERT INTO rounds_index (round_id, run_id, sort_order, entry_json, updated_at)
                            VALUES (?, ?, 0, ?, strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
                            """,
                            (round_id, run_id, canonical),
                        )
                        round_pk = int(cur.lastrowid)
                        self.conn.execute(
                            "UPDATE rounds_index SET sort_order = ? WHERE id = ?",
                            (round_pk, round_pk),
                        )
                    else:
                        round_pk = int(row["id"])
                        self.conn.execute(
                            """
                            UPDATE rounds_index
                            SET run_id = ?, entry_json = ?,
                                updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                            WHERE id = ?
                            """,
                            (run_id, canonical, round_pk),
                        )
                self._replace_dispositions(round_pk, round_id, entry)
                imported += 1
        total = int(self.conn.execute("SELECT COUNT(*) FROM rounds_index").fetchone()[0])
        return {"imported_rounds": imported, "total_rounds": total, "replaced": bool(replace)}

    def rebuild_index(self, ledger_path: Path | str = DEFAULT_LEDGER_PATH) -> int:
        res = self.import_jsonl(ledger_path, replace=True)
        return int(res["imported_rounds"])

    def export_snapshot(
        self,
        out_path: Path | str = DEFAULT_LEDGER_PATH,
        rotate_max_rows: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Deterministically export rounds ordered by DB-assigned monotonic id."""
        entries = self.get_rounds()
        path = Path(out_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = [json.dumps(e, sort_keys=True, separators=(",", ":")) for e in entries]
        payload = ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")
        path.write_bytes(payload)
        digest = hashlib.sha256(payload).hexdigest()
        rotation_recommended = (
            rotate_max_rows is not None and len(lines) >= int(rotate_max_rows)
        )
        return {
            "exported_rounds": len(lines),
            "out": str(path),
            "sha256": digest,
            "bytes": len(payload),
            "rotation_recommended": rotation_recommended,
        }

    def export_ledger(self, out_path: Path | str = DEFAULT_LEDGER_PATH) -> int:
        res = self.export_snapshot(out_path)
        return int(res["exported_rounds"])


def _main(argv: Optional[Iterable[str]] = None) -> int:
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
            entry = json.loads(Path(args.insert_round_json).read_text(encoding="utf-8"))
            round_pk = store.insert_round(entry)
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


if __name__ == "__main__":
    sys.exit(_main())
