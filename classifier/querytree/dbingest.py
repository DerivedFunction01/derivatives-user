"""Sources of record load into the fresh database.

Jsonl is read here, once, at build or intake, and nowhere else
in the package's engine paths: seed chains and seed tables,
a supplied hits source, and staged hit-cache candidates all
land through this module. The engine's legs read the loaded
tables, never the source files."""


import json
import pathlib

from .db import _append_rows, _q, _read_conn, _write_conn, stands
from .dbstate import (load_era_bands, load_width_vocabularies,
                      set_document)
from .store import sha


def read_jsonl_rows(path):
    """Parse a jsonl source file into row dicts. This is the
    ingest reader: build-time and intake loads only."""
    return [json.loads(line) for line in
            pathlib.Path(path).read_text().splitlines()
            if line.strip()]


def read_seed_chain(path):
    """A bundled seed chain's record payloads, in file order.
    Build-time only: the working store never reads its seed."""
    return [entry["node"] for entry in read_jsonl_rows(path)]


def load_seed_tables(store, seed_dir):
    """Load the seed's A-13 tables and documents at build time:
    era bands, width vocabularies, context sets, the strictness
    ordering, and the open slots."""
    seed_dir = pathlib.Path(seed_dir)
    bands = json.loads((seed_dir / "era_bands.json").read_text())
    load_era_bands(store, bands["bands"])
    vocab = json.loads(
        (seed_dir / "width_vocabularies.json").read_text())
    load_width_vocabularies(store, vocab)
    for doc_name, file_name in (
            ("context_sets", "context_sets.json"),
            ("strictness_ordering", "strictness_ordering.json"),
            ("open_slots", "open_slots.json")):
        set_document(store, doc_name, json.loads(
            (seed_dir / file_name).read_text()))


def ingest_hits(store, hits_path):
    """Load a supplied hits source into the hits table, once per
    distinct source content. Returns the source fingerprint.
    The engine's legs then read the table, never the file."""
    text = pathlib.Path(hits_path).read_text()
    fingerprint = sha(text)
    if stands(store):
        conn, owned = _read_conn(store)
        try:
            row = conn.execute(
                "SELECT fingerprint FROM hits_meta").fetchone()
            if row and row[0] == fingerprint:
                return fingerprint
        finally:
            if owned:
                conn.close()
    rows = [json.loads(line) for line in text.splitlines()
            if line.strip()]
    conn, owned = _write_conn(store)
    try:
        conn.execute("BEGIN TRANSACTION")
        try:
            conn.execute("DELETE FROM hits")
            conn.execute("DELETE FROM hits_meta")
            _append_rows(conn, "hits",
                         [(i, _text(r.get("doc")),
                           _text(r.get("form_id")),
                           _text(r.get("gold")), _text(r.get("body")))
                          for i, r in enumerate(rows)])
            conn.execute("INSERT INTO hits_meta VALUES (?,?)",
                         (fingerprint, len(rows)))
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    finally:
        if owned:
            conn.close()
    return fingerprint


def _text(value):
    return None if value is None else str(value)


def hits_fingerprint(store):
    if not stands(store):
        return None
    conn, owned = _read_conn(store)
    try:
        row = conn.execute(
            "SELECT fingerprint FROM hits_meta").fetchone()
        return row[0] if row else None
    finally:
        if owned:
            conn.close()


def stream_hits(store):
    """Stream the loaded hits rows, in source order."""
    if not stands(store):
        return
    conn, owned = _read_conn(store)
    try:
        cursor = conn.execute(
            _q(['SELECT', 'doc,', 'form_id,', 'gold,', 'body', 'FROM', 'hits', 'ORDER', 'BY', 'pos']))
        while True:
            rows = cursor.fetchmany(256)
            if not rows:
                break
            for doc, form_id, gold, body in rows:
                yield {"doc": doc, "form_id": form_id,
                       "gold": gold, "body": body}
    finally:
        if owned:
            conn.close()


def stage_hit_cache(store, candidates):
    """Stage one batch of hit-cache candidates into the
    hit_cache table, in one transaction. Returns the batch id.
    This replaces the hit-cache candidates file entire: the
    batch is a build-time or intake load, never a file."""
    conn, owned = _write_conn(store)
    try:
        conn.execute("BEGIN TRANSACTION")
        try:
            row = conn.execute(
                "SELECT value FROM counters WHERE name='hit_cache'"
            ).fetchone()
            batch = (row[0] if row else 0) + 1
            conn.execute(
                _q(['INSERT', 'INTO', 'counters', 'VALUES', "('hit_cache',?)", 'ON', 'CONFLICT(name)', 'DO', 'UPDATE', 'SET', 'value=excluded.value']), (batch,))
            _append_rows(conn, "hit_cache",
                         [(batch, i, c.get("body"),
                           c.get("source_risk_class"),
                           *_span(c.get("span")),
                           c.get("boundary_form"),
                           c.get("filing_key"),
                           c.get("source_family"),
                           c.get("source_stem"))
                          for i, c in enumerate(candidates)])
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
    finally:
        if owned:
            conn.close()
    return batch


def _span(span):
    if isinstance(span, (list, tuple)) and len(span) >= 2:
        return int(span[0]), int(span[1])
    return None, None


def hit_cache_candidates(store, batch=None):
    """Staged hit-cache candidates as dicts, in staged order.
    With no batch named, every staged batch serves, in order."""
    if not stands(store):
        return []
    conn, owned = _read_conn(store)
    try:
        sql = (_q(['SELECT', 'body,', 'source_risk_class,', 'span_start,', 'span_end,', 'boundary_form,', 'filing_key,', 'source_family,', 'source_stem', 'FROM', 'hit_cache']))
        params = []
        if batch is not None:
            sql += " WHERE batch=?"
            params.append(batch)
        rows = conn.execute(sql + " ORDER BY batch, pos",
                            params).fetchall()
        out = []
        for body, cls, span_start, span_end, boundary, key, \
                family, stem in rows:
            cand = {}
            if body is not None:
                cand["body"] = body
            if cls is not None:
                cand["source_risk_class"] = cls
            if span_start is not None:
                cand["span"] = [span_start, span_end]
            if boundary is not None:
                cand["boundary_form"] = boundary
            if key is not None:
                cand["filing_key"] = key
            if family is not None:
                cand["source_family"] = family
            if stem is not None:
                cand["source_stem"] = stem
            out.append(cand)
        return out
    finally:
        if owned:
            conn.close()
