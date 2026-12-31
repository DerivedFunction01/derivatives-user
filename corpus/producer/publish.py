"""Corpus publication: the built parts and manifest to the bucket.

Creates the corpus bucket where it does not stand, then uploads the
corpus through the hub API in the ordered form every publication in
this package follows: parts first (and the raw documents the build
holds, where a local directory carries them), the manifest last, in
its own final batch. The manifest is the corpus identity, so a torn
upload leaves the previous manifest standing as the identity and
readers on the previous corpus; no reader can see a manifest naming
parts that have not landed. Where a previous manifest is named, only
the parts it does not already cover upload.

The same ordered form uploads a DAG snapshots root (upload_dag_root):
every part and node file first, the catalog file last, so a torn
upload leaves readers on the previous tip. Publication is a venue act in
production; this module is its code, exercised here only against
fixture directories and a stand-in hub client.
"""

from __future__ import annotations

import json
import os
import pathlib

def _catalog_names():
    """The catalog file name and its sidecar names, from the
    published package's DAG paths module, the name's owning home:
    this module restates neither."""
    from edgar_sec.infra.storage.dag.paths import CATALOG_DB_NAME

    return CATALOG_DB_NAME, (
        CATALOG_DB_NAME + "-wal",
        CATALOG_DB_NAME + "-shm",
    )


def _api(token):
    from huggingface_hub import HfApi

    return HfApi(token=token or os.environ.get("HF_TOKEN"))


def ordered_adds(local_dir, manifest, previous_manifest=None):
    """The upload list for a corpus directory, in publish order:
    raw documents and new corpus parts first, in path order. The
    manifest is never in this list; it uploads last, alone."""
    local_dir = pathlib.Path(local_dir)
    covered = set()
    if previous_manifest is not None:
        covered = {part["path"] for part in previous_manifest["parts"]}
    adds = []
    raw_dir = local_dir / "raw"
    if raw_dir.is_dir():
        for path in sorted(raw_dir.rglob("*")):
            if path.is_file():
                adds.append(
                    (str(path), "raw/" + path.relative_to(raw_dir).as_posix())
                )
    for part in manifest["parts"]:
        if part["path"] not in covered:
            adds.append((str(local_dir / part["path"]), part["path"]))
    return adds


def publish_dir(local_dir, bucket=None, token=None, api=None,
                previous_manifest=None):
    """Publish a built corpus directory to its bucket.

    Returns the manifest as published. The bucket is the schema's
    unless one is named; the hub client is injectable for fixture
    runs. Uploads order parts first and the manifest last.
    """
    local_dir = pathlib.Path(local_dir)
    manifest = json.loads((local_dir / "catalog.json").read_text())
    from . import build as build_mod

    bucket, prefix = build_mod.bucket_parts(bucket or manifest["bucket"])
    api = api or _api(token)
    api.create_bucket(bucket, exist_ok=True)
    adds = []
    for local, dest in ordered_adds(local_dir, manifest, previous_manifest):
        if dest.startswith("raw/"):
            adds.append((local, dest))
        elif prefix:
            adds.append((local, prefix + "/" + dest))
        else:
            adds.append((local, dest))
    if adds:
        api.batch_bucket_files(bucket, add=adds)
    manifest_dest = prefix + "/catalog.json" if prefix else "catalog.json"
    api.batch_bucket_files(
        bucket, add=[(str(local_dir / "catalog.json"), manifest_dest)]
    )
    return manifest


def _checkpoint_catalog(catalog_path):
    """Fold the catalog's WAL sidecar into the catalog file itself:
    the committed catalog file is the index every reader fetches,
    so it must carry the whole committed state before it uploads."""
    import sqlite3

    with sqlite3.connect(str(catalog_path)) as con:
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")


def upload_dag_root(local_root, bucket, token=None, api=None, prefix=""):
    """Upload one DAG snapshots root to a bucket, ordered: every
    part and node file first, in path order, then the catalog
    file last in its own batch. Returns the destination paths in
    upload order. A failure before the catalog batch leaves the
    bucket's catalog at the previous tip; the parts that did land
    are unreferenced until a catalog names them."""
    local_root = pathlib.Path(local_root)
    db_name, sidecars = _catalog_names()
    catalog_path = local_root / db_name
    if not catalog_path.is_file():
        raise FileNotFoundError(
            "DAG snapshots root carries no catalog: " + str(local_root)
        )
    _checkpoint_catalog(catalog_path)
    api = api or _api(token)
    adds = []
    for path in sorted(local_root.rglob("*")):
        if not path.is_file() or path.name in sidecars:
            continue
        if path.name.endswith(".lock"):
            continue
        if path == catalog_path:
            continue
        dest = prefix + path.relative_to(local_root).as_posix()
        adds.append((str(path), dest))
    if adds:
        api.batch_bucket_files(bucket, add=adds)
    api.batch_bucket_files(
        bucket, add=[(str(catalog_path), prefix + db_name)]
    )
    return [dest for _, dest in adds] + [prefix + db_name]
