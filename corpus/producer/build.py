"""The corpus build: catalog rows to corpus parts and a manifest.

For each catalog row, in catalog order: fetch the row's documents,
clean and tokenize each, and emit one document record (the schema's
fields) whose sentences run in document order, primary first and
Exhibit 13 second. Records write to JSON-lines parts under the output
directory; the manifest (the schema's catalog form) names every part
with its rows, bytes, and sha256. The build is deterministic over its
inputs: the same rows and documents produce the same parts and the
same manifest, hashes apart from nothing.
"""

from __future__ import annotations

import hashlib
import json
import pathlib

from . import catalog as catalog_mod
from . import clean as clean_mod
from . import tokenize as tokenize_mod

SCHEMA_PATH = pathlib.Path(__file__).resolve().parent.parent / "schema.json"
PART_ROWS = 500


def schema():
    return json.loads(SCHEMA_PATH.read_text())


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def record_for(row, fetcher, cleaner=clean_mod.clean_to_text):
    """One catalog row's document record, per the schema's fields."""
    documents = []
    sentences = []
    for role, name, raw in fetcher.fetch(row):
        documents.append({"role": role, "name": name, "sha256": _sha256(raw)})
        sentences.extend(tokenize_mod.tokenize_text(cleaner(raw)))
    return {
        "filing_key": catalog_mod.filing_key_of(row),
        "cik": row["cik"],
        "accession": row["accession"],
        "form": row["form"],
        "file_date": row["file_date"],
        "period_of_report": row.get("period_of_report"),
        "fiscal_year": catalog_mod.fiscal_year_of(row),
        "documents": documents,
        "sentences": sentences,
        "token_count": sum(len(sentence) for sentence in sentences),
    }


def build_corpus(rows, fetcher, out_dir, part_rows=PART_ROWS,
                 cleaner=clean_mod.clean_to_text):
    """Build the corpus under out_dir and return its manifest."""
    out_dir = pathlib.Path(out_dir)
    parts_dir = out_dir / "parts"
    parts_dir.mkdir(parents=True, exist_ok=True)
    spec = schema()
    parts = []
    buffer = []

    def flush():
        if not buffer:
            return
        name = spec["part_path_form"].format(index=len(parts))
        data = "".join(
            json.dumps(record, sort_keys=True) + "\n" for record in buffer
        ).encode()
        (out_dir / name).write_bytes(data)
        parts.append(
            {"path": name, "rows": len(buffer), "bytes": len(data),
             "sha256": _sha256(data)}
        )
        buffer.clear()

    total = 0
    for row in rows:
        buffer.append(record_for(row, fetcher, cleaner))
        total += 1
        if len(buffer) >= part_rows:
            flush()
    flush()
    manifest = {
        "schema": spec["schema"],
        "version": spec["version"],
        "bucket": spec["bucket"],
        "parts": parts,
        "total_rows": total,
    }
    (out_dir / spec["manifest_path"]).write_text(
        json.dumps(manifest, indent=1, sort_keys=True) + "\n"
    )
    return manifest
