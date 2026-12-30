"""Reading the published corpus: manifest first, parts verified.

A corpus directory (a local mirror of the bucket) carries the
manifest the schema names. Each part's sha256 is verified against
the manifest before the part is read; a mismatch is refused by name.
Records are validated against the schema's declared fields as they
stream.
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib

SCHEMA_PATH = pathlib.Path(__file__).resolve().parent.parent / "schema.json"


def schema():
    return json.loads(SCHEMA_PATH.read_text())


def bucket_parts(field=None):
    """Split the schema bucket field into (bucket id, prefix): the
    field names the corpus placement as org, bucket, then the
    prefix segments; a field with no prefix segment names a bare
    bucket. The consumer's parse of the shared contract, matching
    the producer's."""
    field = field if field is not None else schema()["bucket"]
    segments = field.split("/")
    if len(segments) >= 3:
        return "/".join(segments[:2]), "/".join(segments[2:])
    return field, ""


class Corpus:
    """A verified, streaming read over one published corpus."""

    def __init__(self, source_dir):
        self.dir = pathlib.Path(source_dir)
        spec = schema()
        manifest_path = self.dir / spec["manifest_path"]
        self.manifest = json.loads(manifest_path.read_text())
        if self.manifest.get("schema") != spec["schema"]:
            raise ValueError(
                "corpus manifest schema mismatch: "
                + str(self.manifest.get("schema"))
            )
        self._fields = spec["document_record_fields"]

    def identity(self):
        """The corpus identity of this corpus's manifest: a hash
        over the schema name and version and every part's path,
        rows, and sha256, in manifest order, with the total row
        count. The form is spec section 4.3's: a corpus is its
        manifest, and any part change mints a new identity. This
        is the consumer's read of the identity over the shared
        manifest contract; it imports nothing from the producer."""
        payload = {
            "schema": self.manifest["schema"],
            "version": self.manifest["version"],
            "parts": [
                {"path": part["path"], "rows": part["rows"],
                 "sha256": part["sha256"]}
                for part in self.manifest["parts"]
            ],
            "total_rows": self.manifest["total_rows"],
        }
        canonical = json.dumps(
            payload, sort_keys=True, separators=(",", ":")
        )
        return hashlib.sha256(canonical.encode()).hexdigest()

    def records(self):
        """Yield the corpus's document records, in manifest order."""
        for part in self.manifest["parts"]:
            data = (self.dir / part["path"]).read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            if digest != part["sha256"]:
                raise ValueError("corpus part sha256 mismatch: " + part["path"])
            for line in data.decode().splitlines():
                if not line.strip():
                    continue
                record = json.loads(line)
                missing = [name for name in self._fields if name not in record]
                if missing:
                    raise ValueError(
                        "corpus record missing fields: " + ", ".join(missing)
                    )
                yield record


def open_bucket(bucket=None, local_dir=None, token=None):
    """Download the corpus bucket into a local directory and open it.

    Downloads the manifest and the parts it names, then reads through
    the same verified path as a local mirror.
    """
    from huggingface_hub import HfApi

    spec = schema()
    bucket, prefix = bucket_parts(bucket)
    local_dir = pathlib.Path(local_dir)
    local_dir.mkdir(parents=True, exist_ok=True)
    api = HfApi(token=token or os.environ.get("HF_TOKEN"))
    manifest_src = (
        prefix + "/" + spec["manifest_path"] if prefix
        else spec["manifest_path"]
    )
    api.download_bucket_files(
        bucket, [(manifest_src, str(local_dir / spec["manifest_path"]))]
    )
    manifest = json.loads((local_dir / spec["manifest_path"]).read_text())
    files = []
    for part in manifest["parts"]:
        dest = local_dir / part["path"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        src = prefix + "/" + part["path"] if prefix else part["path"]
        files.append((src, str(dest)))
    api.download_bucket_files(bucket, files)
    return Corpus(local_dir)
