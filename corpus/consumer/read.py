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
    bucket = bucket or spec["bucket"]
    local_dir = pathlib.Path(local_dir)
    local_dir.mkdir(parents=True, exist_ok=True)
    api = HfApi(token=token or os.environ.get("HF_TOKEN"))
    api.download_bucket_files(
        bucket, [(spec["manifest_path"], str(local_dir / spec["manifest_path"]))]
    )
    manifest = json.loads((local_dir / spec["manifest_path"]).read_text())
    files = []
    for part in manifest["parts"]:
        dest = local_dir / part["path"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        files.append((part["path"], str(dest)))
    api.download_bucket_files(bucket, files)
    return Corpus(local_dir)
