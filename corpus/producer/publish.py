"""Corpus publication: the built parts and manifest to the bucket.

Creates the corpus bucket where it does not stand, then uploads the
manifest and every part the manifest names, under the paths the
schema declares. Publication is a venue act in production; this
module is its code, exercised here only against fixture directories
and a stand-in hub client.
"""

from __future__ import annotations

import json
import os
import pathlib


def _api(token=None):
    from huggingface_hub import HfApi

    return HfApi(token=token or os.environ.get("HF_TOKEN"))


def publish_dir(local_dir, bucket=None, token=None, api=None):
    """Publish a built corpus directory to its bucket.

    Returns the manifest as published. The bucket is the schema's
    unless one is named; the hub client is injectable for fixture
    runs.
    """
    local_dir = pathlib.Path(local_dir)
    manifest = json.loads((local_dir / "catalog.json").read_text())
    bucket = bucket or manifest["bucket"]
    api = api or _api(token)
    api.create_bucket(bucket, exist_ok=True)
    add = [(str(local_dir / "catalog.json"), "catalog.json")]
    for part in manifest["parts"]:
        add.append((str(local_dir / part["path"]), part["path"]))
    api.batch_bucket_files(bucket, add=add)
    return manifest
