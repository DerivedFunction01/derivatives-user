"""The corpus build: catalog rows to corpus parts and a manifest.

For each catalog row, in catalog order: fetch the row's documents,
clean and tokenize each, and emit one document record (the schema's
fields) whose sentences run in document order, primary first and
Exhibit 13 second. Records write to JSON-lines parts under the output
directory; the manifest (the schema's catalog form) names every part
with its rows, bytes, and sha256. The build is deterministic over its
inputs: the same rows and documents produce the same parts and the
same manifest, hashes apart from nothing.

The build resumes from a standing manifest in its output directory:
the manifest is the corpus identity, and a row whose accession a
standing part already covers is not fetched, not rebuilt, and not
re-emitted. Only the uncovered rows produce new parts, appended after
the standing parts in the manifest. The bucket-cached form and the
local form share this build entire; they differ only in where the
standing manifest and parts come from (corpus/producer/cache.py).
"""

from __future__ import annotations

import hashlib
import json
import pathlib

from . import catalog as catalog_mod
from . import clean as clean_mod
from . import tokenize as tokenize_mod

from ..paths import SCHEMA_PATH
PART_ROWS = 500


def schema():
    return json.loads(SCHEMA_PATH.read_text())


def bucket_parts(field=None):
    """Split a schema bucket field into (bucket id, prefix).

    The field names the corpus placement as bucket plus prefix
    (org, bucket, then the prefix segments); a field with no
    prefix segment names a bare bucket. Every hub call in this
    package resolves the field through here, so the bucket id a
    hub client receives never carries the prefix.
    """
    field = field if field is not None else schema()["bucket"]
    segments = field.split("/")
    if len(segments) >= 3:
        return "/".join(segments[:2]), "/".join(segments[2:])
    return field, ""


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def corpus_identity(manifest):
    """The corpus identity of a manifest: a hash over the schema name
    and version and every part's path, rows, and sha256, in manifest
    order. Two manifests with the same identity name the same corpus;
    any part change mints a new identity."""
    payload = {
        "schema": manifest["schema"],
        "version": manifest["version"],
        "parts": [
            {"path": part["path"], "rows": part["rows"],
             "sha256": part["sha256"]}
            for part in manifest["parts"]
        ],
        "total_rows": manifest["total_rows"],
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return _sha256(canonical.encode())


def record_for(row, fetcher, cleaner=clean_mod.clean_to_text, raw_sink=None):
    """One catalog row's document record, per the schema's fields.

    Where a raw sink stands, each fetched document lands in it (the
    raw/ population path) before it is cleaned.
    """
    documents = []
    sentences = []
    for role, name, raw in fetcher.fetch(row):
        if raw_sink is not None:
            raw_sink.put(row, role, name, raw)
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


def _standing(out_dir, spec):
    """The standing manifest's parts, covered accessions, row count,
    and skipped accessions, or an empty standing where no manifest
    stands. A standing part whose bytes do not verify against the
    manifest is refused by name: a resumed build never builds over
    a corrupt cache."""
    manifest_path = out_dir / spec["manifest_path"]
    if not manifest_path.is_file():
        return [], set(), 0, []
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("schema") != spec["schema"] or (
        manifest.get("version") != spec["version"]
    ):
        raise ValueError(
            "standing corpus manifest schema mismatch: "
            + str(manifest.get("schema")) + " " + str(manifest.get("version"))
        )
    covered = set()
    for part in manifest["parts"]:
        data = (out_dir / part["path"]).read_bytes()
        if _sha256(data) != part["sha256"]:
            raise ValueError(
                "standing corpus part sha256 mismatch: " + part["path"]
            )
        for line in data.decode().splitlines():
            if line.strip():
                covered.add(json.loads(line)["accession"])
    skipped = list(
        manifest.get("skipped_rows", {}).get("accessions", [])
    )
    return list(manifest["parts"]), covered, int(manifest["total_rows"]), skipped


def build_corpus(rows, fetcher, out_dir, part_rows=PART_ROWS,
                 cleaner=clean_mod.clean_to_text, raw_sink=None,
                 skipped=()):
    """Build the corpus under out_dir and return its manifest.

    Resumes from the standing manifest in out_dir where one stands:
    rows it already covers are skipped entire, and the returned
    manifest names the standing parts first, unchanged, then the new
    parts this build produced.

    The manifest carries the build's skip record under
    "skipped_rows": the count and the accessions of the catalog rows
    the intake collected as unfetchable (an empty primary document),
    merged over the standing manifest's record and this build's
    skipped accessions, each accession once, in first-seen order.
    The record is the build's completeness face: built rows and
    skipped rows together account for the intake's rows. It is not
    part of the corpus identity, which names the built content.
    """
    out_dir = pathlib.Path(out_dir)
    (out_dir / "parts").mkdir(parents=True, exist_ok=True)
    spec = schema()
    parts, covered, total, skip_accessions = _standing(out_dir, spec)
    seen_skips = set(skip_accessions)
    for accession in skipped:
        if accession not in seen_skips:
            seen_skips.add(accession)
            skip_accessions.append(accession)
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

    for row in rows:
        if row["accession"] in covered:
            continue
        buffer.append(record_for(row, fetcher, cleaner, raw_sink))
        covered.add(row["accession"])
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
        "skipped_rows": {
            "count": len(skip_accessions),
            "accessions": skip_accessions,
        },
    }
    (out_dir / spec["manifest_path"]).write_text(
        json.dumps(manifest, indent=1, sort_keys=True) + "\n"
    )
    return manifest
