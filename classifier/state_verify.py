"""Schema DDL and JSONL ledger export verification helpers for Fiesta state store."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_DB_PATH = Path("var/state/state.db")
DEFAULT_LEDGER_PATH = Path("classifier/rounds/ledger.jsonl")
DEFAULT_ROTATE_MAX_ROWS = 200

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    state TEXT NOT NULL,
    frame_hash TEXT,
    snapshot_json TEXT,
    submitted_at TEXT,
    completed_at TEXT,
    updated_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS heartbeats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id TEXT NOT NULL,
    beat_at TEXT NOT NULL,
    progress_json TEXT,
    FOREIGN KEY (job_id) REFERENCES jobs(job_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS explore_findings (
    finding_id TEXT PRIMARY KEY,
    job_id TEXT,
    form_id TEXT,
    class_id TEXT,
    note TEXT,
    payload_json TEXT,
    created_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    FOREIGN KEY (job_id) REFERENCES jobs(job_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS proposals (
    proposal_id TEXT PRIMARY KEY,
    round_id TEXT,
    form_id TEXT,
    class_id TEXT,
    status TEXT NOT NULL,
    payload_json TEXT,
    updated_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS trie_batch_leaves (
    batch_id TEXT NOT NULL,
    leaf_id TEXT NOT NULL,
    form_id TEXT,
    class_id TEXT,
    marginal_tp INTEGER DEFAULT 0,
    marginal_fp INTEGER DEFAULT 0,
    marginal_fn INTEGER DEFAULT 0,
    payload_json TEXT,
    PRIMARY KEY (batch_id, leaf_id)
);

CREATE TABLE IF NOT EXISTS slice_metrics (
    round_id TEXT NOT NULL,
    slice_tag TEXT NOT NULL,
    class_id TEXT NOT NULL,
    era_branch TEXT NOT NULL,
    n_filings INTEGER NOT NULL DEFAULT 0,
    tp INTEGER NOT NULL DEFAULT 0,
    fp INTEGER NOT NULL DEFAULT 0,
    fn INTEGER NOT NULL DEFAULT 0,
    control_denom INTEGER,
    cert_disagree INTEGER,
    PRIMARY KEY (round_id, slice_tag, class_id, era_branch)
);

CREATE TABLE IF NOT EXISTS rounds_index (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    round_id TEXT NOT NULL UNIQUE,
    run_id TEXT UNIQUE,
    sort_order INTEGER NOT NULL DEFAULT 0,
    entry_json TEXT NOT NULL,
    updated_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS round_dispositions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    round_pk INTEGER NOT NULL,
    round_id TEXT NOT NULL,
    disp_index INTEGER NOT NULL,
    payload_sha256 TEXT UNIQUE,
    disposition_json TEXT NOT NULL,
    UNIQUE(round_pk, disp_index),
    FOREIGN KEY (round_pk) REFERENCES rounds_index(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_heartbeats_job_id ON heartbeats(job_id);
CREATE INDEX IF NOT EXISTS idx_findings_job_id ON explore_findings(job_id);
CREATE INDEX IF NOT EXISTS idx_proposals_status ON proposals(proposal_id, status);
CREATE INDEX IF NOT EXISTS idx_slice_metrics_round ON slice_metrics(round_id);
CREATE INDEX IF NOT EXISTS idx_slice_metrics_slice ON slice_metrics(slice_tag, class_id, era_branch);
CREATE INDEX IF NOT EXISTS idx_rounds_index_round_id ON rounds_index(round_id);
CREATE INDEX IF NOT EXISTS idx_rounds_index_run_id ON rounds_index(run_id);
CREATE INDEX IF NOT EXISTS idx_round_dispositions_round_pk ON round_dispositions(round_pk);
CREATE INDEX IF NOT EXISTS idx_round_dispositions_payload_sha ON round_dispositions(payload_sha256);
"""

_KNOWN_TABLES = (
    "jobs",
    "heartbeats",
    "explore_findings",
    "proposals",
    "trie_batch_leaves",
    "slice_metrics",
    "rounds_index",
    "round_dispositions",
)


def _extract_run_id(entry: Dict[str, Any]) -> Optional[str]:
    frame = entry.get("frame")
    if isinstance(frame, dict):
        val = frame.get("run_id")
        if val is not None and str(val).strip() != "":
            return str(val)
    return None


def _extract_dispositions(entry: Dict[str, Any]) -> List[Tuple[int, Optional[str], str]]:
    disps = entry.get("dispositions") or []
    out: List[Tuple[int, Optional[str], str]] = []
    for idx, disp in enumerate(disps):
        sha: Optional[str] = None
        if isinstance(disp, dict):
            raw_sha = disp.get("payload_sha256")
            if raw_sha is not None and str(raw_sha).strip() != "":
                sha = str(raw_sha)
        disp_json = json.dumps(disp, sort_keys=True, separators=(",", ":"))
        out.append((idx, sha, disp_json))
    return out


def canonical_disposition_sha256(disp: Dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 over a disposition dict excluding hash fields."""
    filtered = {
        k: v
        for k, v in disp.items()
        if k not in ("payload_sha256", "source_payload_sha256")
    }
    raw = json.dumps(filtered, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def verify_ledger_export(
    ledger_path: Path | str = DEFAULT_LEDGER_PATH,
    db_path: Optional[Path | str] = None,
) -> List[str]:
    """Validate that a JSONL ledger export has unique IDs/hashes and canonical format.

    When ``db_path`` points to an existing SQLite store with rows in ``rounds_index``,
    also verifies exact deterministic export parity against the database.
    """
    problems: List[str] = []
    path = Path(ledger_path)
    if not path.is_file():
        return [f"missing ledger export: {path}"]

    raw_bytes = path.read_bytes()
    raw_lines = raw_bytes.decode("utf-8").splitlines()
    seen_round_ids: Dict[str, int] = {}
    seen_run_ids: Dict[str, int] = {}
    seen_payload_shas: Dict[str, Tuple[int, str]] = {}

    row_num = 0
    for line in raw_lines:
        stripped = line.strip()
        if not stripped:
            continue
        row_num += 1
        try:
            entry = json.loads(stripped)
        except json.JSONDecodeError as exc:
            problems.append(f"row {row_num}: invalid JSON ({exc})")
            continue

        canonical = json.dumps(entry, sort_keys=True, separators=(",", ":"))
        if stripped != canonical:
            problems.append(
                f"row {row_num} ({entry.get('round_id')}): non-canonical JSONL line; "
                "re-export via state_store.py --export-jsonl"
            )

        round_id = entry.get("round_id")
        if round_id is None or str(round_id).strip() == "":
            problems.append(f"row {row_num}: missing round_id")
        else:
            rid = str(round_id)
            if rid in seen_round_ids:
                problems.append(
                    f"duplicate round_id {rid!r} at rows {seen_round_ids[rid]} and {row_num}"
                )
            else:
                seen_round_ids[rid] = row_num

        run_id = _extract_run_id(entry)
        if run_id is not None:
            if run_id in seen_run_ids:
                problems.append(
                    f"duplicate frame.run_id {run_id!r} at rows "
                    f"{seen_run_ids[run_id]} and {row_num}"
                )
            else:
                seen_run_ids[run_id] = row_num

        for disp_idx, sha, _ in _extract_dispositions(entry):
            if sha is not None:
                if sha in seen_payload_shas:
                    prev_row, prev_rid = seen_payload_shas[sha]
                    problems.append(
                        f"duplicate disposition payload_sha256 {sha!r} at "
                        f"row {prev_row} ({prev_rid}) and row {row_num} "
                        f"({round_id}, disp {disp_idx})"
                    )
                else:
                    seen_payload_shas[sha] = (row_num, str(round_id))

    if db_path is not None:
        dbp = Path(db_path)
        if dbp.is_file():
            from classifier.state_store import connect_readonly

            ro_conn = connect_readonly(dbp)
            try:
                tables = {
                    str(r[0])
                    for r in ro_conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                if "rounds_index" in tables:
                    cols = {
                        str(r[1])
                        for r in ro_conn.execute(
                            "PRAGMA table_info(rounds_index)"
                        ).fetchall()
                    }
                    order_col = "id" if "id" in cols else "sort_order"
                    db_rows = ro_conn.execute(
                        f"SELECT entry_json FROM rounds_index ORDER BY {order_col} ASC, round_id ASC"
                    ).fetchall()
                    if db_rows:
                        expected_lines = [
                            json.dumps(
                                json.loads(r[0]), sort_keys=True, separators=(",", ":")
                            )
                            for r in db_rows
                        ]
                        expected_bytes = ("\n".join(expected_lines) + "\n").encode(
                            "utf-8"
                        )
                        if raw_bytes != expected_bytes:
                            got_sha = hashlib.sha256(raw_bytes).hexdigest()[:12]
                            exp_sha = hashlib.sha256(expected_bytes).hexdigest()[:12]
                            problems.append(
                                f"ledger export drift from {dbp}: "
                                f"file_sha={got_sha} != db_export_sha={exp_sha}"
                            )
            finally:
                ro_conn.close()

    return problems
