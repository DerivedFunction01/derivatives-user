"""Thin read-only DuckDB analytical query helper for Fiesta (SCHEMA.md §13).

DuckDB is single-writer and therefore is never used for concurrent transactional
state mutations — SQLite WAL (classifier/state_store.py) remains the primary
transactional store for rounds, jobs, proposals, and slice metrics.

This module exposes read-only analytical helpers over:
- Parquet shards (gold register, EDGAR shards, screening tables)
- Exported JSONL ledger snapshots (classifier/rounds/ledger.jsonl)
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

try:
    import duckdb as _duckdb  # type: ignore[import-not-found]
except Exception:  # pragma: no cover - optional dependency
    _duckdb = None


def is_duckdb_available() -> bool:
    """Return True if the duckdb package is importable in this environment."""
    return _duckdb is not None


def duckdb_version() -> Optional[str]:
    """Return installed DuckDB version string, or None if unavailable."""
    if _duckdb is None:
        return None
    return str(getattr(_duckdb, "__version__", "unknown"))


def _require_duckdb() -> Any:
    if _duckdb is None:
        raise RuntimeError(
            "duckdb is not installed; install duckdb for read-only analytical queries"
        )
    return _duckdb


def _rows_to_dicts(cursor: Any) -> List[Dict[str, Any]]:
    cols = [desc[0] for desc in (cursor.description or ())]
    return [dict(zip(cols, row)) for row in cursor.fetchall()]


def _sql_quote_path(path: Path | str) -> str:
    return "'" + str(path).replace("'", "''") + "'"


def _canonicalize_case_variant_keys(
    obj: Any,
    path: Tuple[str, ...],
    seen_case: Dict[Tuple[str, ...], str],
    collisions: List[str],
) -> Any:
    """Normalize cross-row case-variant JSON object keys without dropping data.

    DuckDB's JSON struct auto-detector treats field names case-insensitively.
    When two JSONL rows emit e.g. ``explicit_none_bound`` and
    ``EXPLICIT_NONE_bound`` at the same nested dict path, ``read_json_auto``
    raises ``NotImplementedException: Duplicate name ...``. This helper maps
    later cross-row variants to the first-seen casing at that path, and
    disambiguates same-object case collisions with a deterministic suffix.
    """
    if isinstance(obj, dict):
        out: Dict[str, Any] = {}
        used_lower: Dict[str, str] = {}
        for raw_key, val in obj.items():
            key_str = str(raw_key)
            key_low = key_str.lower()
            slot = path + (key_low,)
            canon = seen_case.get(slot)
            if canon is None:
                seen_case[slot] = key_str
                target = key_str
            else:
                if canon != key_str:
                    collisions.append(".".join(path + (key_str,)) + "->" + canon)
                target = canon
            if key_low in used_lower:
                idx = 2
                while f"{target}_case{idx}".lower() in used_lower:
                    idx += 1
                target = f"{target}_case{idx}"
                collisions.append(".".join(path + (key_str,)) + "->" + target)
            used_lower[target.lower()] = target
            out[target] = _canonicalize_case_variant_keys(
                val, slot, seen_case, collisions
            )
        return out
    if isinstance(obj, list):
        return [
            _canonicalize_case_variant_keys(item, path + ("[]",), seen_case, collisions)
            for item in obj
        ]
    return obj


def _load_jsonl_relation(conn: Any, jsonl_path: Path | str) -> List[str]:
    """Expose a JSONL file as ``data`` in DuckDB, handling case-variant keys."""
    quoted = _sql_quote_path(jsonl_path)
    try:
        conn.execute(
            f"CREATE VIEW data AS SELECT * FROM read_json_auto({quoted}, format='newline_delimited')"
        )
        return []
    except Exception as exc:
        msg = str(exc)
        if "Duplicate name" not in msg or "struct auto-detected" not in msg:
            raise

    seen_case: Dict[Tuple[str, ...], str] = {}
    collisions: List[str] = []
    src = Path(jsonl_path)
    with tempfile.TemporaryDirectory() as tmpdir:
        norm_path = Path(tmpdir) / "normalized.jsonl"
        with src.open("r", encoding="utf-8") as fin, norm_path.open(
            "w", encoding="utf-8"
        ) as fout:
            for line in fin:
                stripped = line.strip()
                if not stripped:
                    continue
                parsed = json.loads(stripped)
                norm_obj = _canonicalize_case_variant_keys(
                    parsed, (), seen_case, collisions
                )
                fout.write(
                    json.dumps(norm_obj, sort_keys=True, separators=(",", ":")) + "\n"
                )
        conn.execute(
            "CREATE TABLE data AS SELECT * FROM read_json_auto("
            f"{_sql_quote_path(norm_path)}, format='newline_delimited')"
        )
    return sorted(set(collisions))


def query_parquet(
    parquet_path: Path | str,
    sql: str = "SELECT * FROM data",
    limit: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Run a read-only SQL query over a Parquet file or glob aliased as `data`."""
    ddb = _require_duckdb()
    conn = ddb.connect(database=":memory:")
    try:
        conn.execute(
            f"CREATE VIEW data AS SELECT * FROM read_parquet({_sql_quote_path(parquet_path)})"
        )
        stmt = sql.strip().rstrip(";")
        if limit is not None:
            stmt = f"SELECT * FROM ({stmt}) AS _q LIMIT {int(limit)}"
        cur = conn.execute(stmt)
        return _rows_to_dicts(cur)
    finally:
        conn.close()


def query_jsonl(
    jsonl_path: Path | str,
    sql: str = "SELECT * FROM data",
    limit: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Run a read-only SQL query over an exported JSONL snapshot aliased as `data`."""
    ddb = _require_duckdb()
    conn = ddb.connect(database=":memory:")
    try:
        _load_jsonl_relation(conn, jsonl_path)
        stmt = sql.strip().rstrip(";")
        if limit is not None:
            stmt = f"SELECT * FROM ({stmt}) AS _q LIMIT {int(limit)}"
        cur = conn.execute(stmt)
        return _rows_to_dicts(cur)
    finally:
        conn.close()


def summarize_parquet(parquet_path: Path | str) -> Dict[str, Any]:
    """Return row count and column schema for a Parquet file or glob."""
    ddb = _require_duckdb()
    conn = ddb.connect(database=":memory:")
    try:
        quoted = _sql_quote_path(parquet_path)
        conn.execute(f"CREATE VIEW data AS SELECT * FROM read_parquet({quoted})")
        row_count = int(conn.execute("SELECT COUNT(*) FROM data").fetchone()[0])
        schema_rows = conn.execute("DESCRIBE data").fetchall()
        columns = [{"name": str(r[0]), "type": str(r[1])} for r in schema_rows]
        return {
            "path": str(parquet_path),
            "row_count": row_count,
            "columns": columns,
        }
    finally:
        conn.close()


def summarize_ledger_jsonl(
    jsonl_path: Path | str = Path("classifier/rounds/ledger.jsonl"),
) -> Dict[str, Any]:
    """Return fast cross-round summary over an exported JSONL ledger snapshot."""
    ddb = _require_duckdb()
    conn = ddb.connect(database=":memory:")
    try:
        normalized = _load_jsonl_relation(conn, jsonl_path)
        row_count = int(conn.execute("SELECT COUNT(*) FROM data").fetchone()[0])
        round_rows = conn.execute("SELECT round_id FROM data ORDER BY round_id").fetchall()
        round_ids = [str(r[0]) for r in round_rows]
        schema_rows = conn.execute("DESCRIBE data").fetchall()
        summary: Dict[str, Any] = {
            "path": str(jsonl_path),
            "row_count": row_count,
            "round_ids": round_ids,
            "columns": [str(r[0]) for r in schema_rows],
        }
        if normalized:
            summary["case_variant_keys_normalized"] = normalized
        return summary
    finally:
        conn.close()


def _main(argv: Optional[Iterable[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only DuckDB analytical helper for Fiesta Parquet shards and JSONL snapshots"
    )
    parser.add_argument("--status", action="store_true", help="Print DuckDB availability and version")
    parser.add_argument("--parquet", help="Parquet file or glob to inspect/query")
    parser.add_argument("--jsonl", help="Exported JSONL ledger snapshot to inspect/query")
    parser.add_argument("--sql", default="SELECT * FROM data", help="Read-only SQL query over `data` view")
    parser.add_argument("--limit", type=int, help="Optional row limit for --sql")
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.status:
        print(
            json.dumps(
                {
                    "duckdb_available": is_duckdb_available(),
                    "duckdb_version": duckdb_version(),
                }
            )
        )
        return 0
    if args.parquet is not None:
        if args.sql == "SELECT * FROM data" and args.limit is None:
            print(json.dumps(summarize_parquet(args.parquet), indent=2))
        else:
            print(json.dumps(query_parquet(args.parquet, args.sql, args.limit), indent=2, default=str))
        return 0
    if args.jsonl is not None:
        if args.sql == "SELECT * FROM data" and args.limit is None:
            print(json.dumps(summarize_ledger_jsonl(args.jsonl), indent=2))
        else:
            print(json.dumps(query_jsonl(args.jsonl, args.sql, args.limit), indent=2, default=str))
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(_main())
