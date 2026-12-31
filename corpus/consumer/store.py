"""The hit store: the consumer's named, schema-carrying output,
in the DAG snapshots-root form under the pair identity.

The store's schema record is the hit relation's declaration
(Step 4, corpus/producer/dag_specs.py, stated there as the
declaration the consumer publishes under): one relation, hits,
per document and per sentence, the list entries that hit, their
token positions, and their slot assignments, with the filing key
as a declared index key. The declaration is carried here in plain
data, as the consumer's own schema record, because the consumer
imports nothing from the producer (the corpus schema is the one
shared contract); the RelationSpec object is built from it
through the published package.

Publication follows Step 4's discipline, in the consumer's own
act: parts stage under the snapshot id, the node manifest records
the pair identity (corpus identity, list-set identity) in its
metadata, and publication is compare-and-swap of the branch tip
under the one exclusive publication lock with the expected-parent
guard. A full rebuild under a minted pair publishes as a
checkpoint node anchoring that pair's lineage; a corpus extension
under an unchanged pair publishes as a delta on it. Snapshot ids
name their pair: a checkpoint id is the pair's digest, a delta id
names the pair and its parent. Uploads of a published root to the
bucket home order parts first and catalog last (upload_hit_root),
so a torn upload leaves readers on the previous tip.

Read-back pins the snapshot_id whose manifest records the pair
and resolves through the remote root form: the catalog fetch is
the freshness act, parts materialize digest-verified, and
resolution compiles the DAG's DuckDB views over the pinned
lineage. A store under a mismatched pair is unresolvable by
construction: no node's manifest records the pair, so the pin
lookup finds nothing and the read refuses by name.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import shutil

HIT_SCHEMA_VERSION = "1.0.0"
HITCACHE_PREFIX = "hitcache/"

HIT_RELATION = {
    "name": "hits",
    "fields": (
        ("filing_key", "string"), ("accession", "string"),
        ("cik", "string"), ("fiscal_year", "int64"),
        ("sentence_index", "int64"), ("entry_id", "string"),
        ("token_positions", "list<int64>"),
        ("slot_assignments", "list<string>"),
    ),
    "primary_key": ("filing_key", "sentence_index", "entry_id"),
    "merge_strategy": "upsert",
    "sort_order": ("filing_key", "sentence_index", "entry_id"),
    "index_keys": ("filing_key",),
}
"""The hit relation's declaration, carried as the consumer's
schema record: the same name, fields, primary key, merge
strategy, sort order, and index keys as Step 4's declaration."""


def _arrow_type(name):
    import pyarrow as pa

    simple = {"string": pa.string(), "int64": pa.int64()}
    if name in simple:
        return simple[name]
    if name.startswith("list<") and name.endswith(">"):
        return pa.list_(_arrow_type(name[5:-1]))
    raise ValueError("undeclared arrow type in the hit declaration: "
                     + name)


def hit_relation_spec():
    """The hit relation's RelationSpec object, from the published
    package, built over this module's schema record."""
    import pyarrow as pa

    try:
        from edgar_sec.infra.storage.dag.spec import RelationSpec
    except ImportError as exc:
        raise RuntimeError(
            "hit relation specs require the published dependency "
            "(the pin stands in pyproject.toml)"
        ) from exc
    schema = pa.schema(
        [(name, _arrow_type(kind)) for name, kind in HIT_RELATION["fields"]]
    )
    return RelationSpec(
        name=HIT_RELATION["name"],
        schema=schema,
        primary_key=tuple(HIT_RELATION["primary_key"]),
        merge_strategy=HIT_RELATION["merge_strategy"],
        sort_order=tuple(HIT_RELATION["sort_order"]),
        index_keys=tuple(HIT_RELATION["index_keys"]),
    )


def pair_digest(corpus_identity, list_set_identity):
    """A short content name for one pair identity."""
    return hashlib.sha256(
        (corpus_identity + ":" + list_set_identity).encode()
    ).hexdigest()[:20]


def hit_snapshot_id(corpus_identity, list_set_identity, kind="checkpoint",
                    parent_snapshot_id=None):
    """The publishing code's snapshot id for a hit node: a
    checkpoint id names its pair; a delta id names its pair and
    its parent. The naming form is Step 4's discipline."""
    digest = pair_digest(corpus_identity, list_set_identity)
    if kind == "checkpoint":
        return "hits-" + digest
    if parent_snapshot_id is None:
        raise ValueError("a hit delta id names its parent snapshot")
    return "hits-" + digest + "-delta-" + parent_snapshot_id[-12:]


def _dag_modules():
    try:
        from edgar_sec.infra.storage.dag import catalog as catalog_mod
        from edgar_sec.infra.storage.dag import manifest as manifest_mod
        from edgar_sec.infra.storage.dag.working import (
            publication as publication_mod,
        )
    except ImportError as exc:
        raise RuntimeError(
            "hit store publication requires the published dependency "
            "(the pin stands in pyproject.toml)"
        ) from exc
    return catalog_mod, manifest_mod, publication_mod


def _catalog_names():
    """The catalog file name and its sidecar names, from the
    published package's DAG paths module, the name's owning home:
    this module restates neither."""
    from edgar_sec.infra.storage.dag.paths import CATALOG_DB_NAME

    return CATALOG_DB_NAME, (
        CATALOG_DB_NAME + "-wal",
        CATALOG_DB_NAME + "-shm",
    )


def _stage_part(root, snapshot_id, rows):
    """Write the hit rows as one parquet part under the snapshot
    id and return its descriptor, with the filing-key range the
    query layer prunes on."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    spec = hit_relation_spec()
    columns = {name: [] for name, _ in HIT_RELATION["fields"]}
    for row in rows:
        for name, _kind in HIT_RELATION["fields"]:
            columns[name].append(row[name])
    table = pa.table(columns, schema=spec.schema)
    path = (
        pathlib.Path(root) / snapshot_id / HIT_RELATION["name"]
        / "part-00000.parquet"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, path)
    data = path.read_bytes()
    keys = [row["filing_key"] for row in rows]
    return {
        "path": f"{snapshot_id}/{HIT_RELATION['name']}/part-00000.parquet",
        "sha256": hashlib.sha256(data).hexdigest(),
        "row_count": table.num_rows,
        "byte_size": len(data),
        "key_min": min(keys) if keys else None,
        "key_max": max(keys) if keys else None,
    }


def _build_manifest(snapshot_id, kind, relations, metadata, parent=None,
                    created_at=""):
    _, manifest_mod, _ = _dag_modules()
    parents = ()
    checkpoint_anchor_id = snapshot_id
    lineage_depth = 0
    if parent is not None:
        parents = (
            manifest_mod.ParentRef(
                snapshot_id=parent["snapshot_id"],
                manifest_sha256=parent["manifest_sha256"],
            ),
        )
        checkpoint_anchor_id = parent["checkpoint_anchor_id"]
        lineage_depth = int(parent["lineage_depth"]) + 1
    rels = {}
    part_hashes = []
    for name in sorted(relations):
        descriptors = []
        for part in relations[name]:
            if isinstance(part, manifest_mod.PartDescriptor):
                descriptors.append(part)
                part_hashes.append(part.sha256)
                continue
            descriptors.append(
                manifest_mod.PartDescriptor(
                    path=part["path"],
                    sha256=part["sha256"],
                    row_count=int(part["row_count"]),
                    byte_size=int(part["byte_size"]),
                    key_min=part.get("key_min"),
                    key_max=part.get("key_max"),
                )
            )
            part_hashes.append(part["sha256"])
        rels[name] = tuple(descriptors)
    return manifest_mod.DAGNodeManifest(
        snapshot_id=snapshot_id,
        kind=kind,
        parents=parents,
        checkpoint_anchor_id=checkpoint_anchor_id,
        lineage_depth=lineage_depth,
        created_at=created_at,
        relations=rels,
        logical_fingerprint=manifest_mod.ordered_parts_fingerprint(
            part_hashes
        ),
        schema_versions={"hits": HIT_SCHEMA_VERSION},
        metadata=dict(metadata),
    )


def publish_hit_store(root, rows, corpus_identity, list_set_identity,
                      expected_parent_id, parent=None, branch="main",
                      created_at=""):
    """Publish one hit node under its pair identity and return the
    run record for the act: the snapshot id, its manifest_sha256 as
    recorded in the catalog, its kind, and the pair it records.
    With a parent, the node is a delta carrying the extension's
    rows under an unchanged pair; without one, a checkpoint from a
    full rebuild. A stale expected parent raises the package's
    StaleParentError and leaves the tip unchanged."""
    from edgar_sec.infra.storage.dag.working.key_index import (
        build_index_parts,
    )

    root = pathlib.Path(root)
    kind = "delta" if parent is not None else "checkpoint"
    snapshot_id = hit_snapshot_id(
        corpus_identity, list_set_identity, kind,
        parent["snapshot_id"] if parent else None,
    )
    part = _stage_part(root, snapshot_id, rows)
    spec = hit_relation_spec()
    index_relations = build_index_parts(
        [(root / part["path"], part["path"])], spec,
        root / snapshot_id, path_prefix=f"{snapshot_id}/",
    )
    relations = {HIT_RELATION["name"]: [part], **index_relations}
    manifest = _build_manifest(
        snapshot_id, kind, relations,
        metadata={
            "corpus_identity": corpus_identity,
            "list_set_identity": list_set_identity,
        },
        parent=parent, created_at=created_at,
    )
    _, _, publication_mod = _dag_modules()
    publication_mod.publish_node(
        root, manifest, None,
        expected_parent_id=expected_parent_id, branch_name=branch,
    )
    _checkpoint_catalog(root / _catalog_names()[0])
    catalog_mod, _, _ = _dag_modules()
    catalog = catalog_mod.DAGCatalog(root, read_only=True)
    return {
        "snapshot_id": snapshot_id,
        "manifest_sha256": catalog.get_manifest_sha256(snapshot_id),
        "kind": kind,
        "branch": branch,
        "corpus_identity": corpus_identity,
        "list_set_identity": list_set_identity,
        "row_count": len(rows),
    }


def _checkpoint_catalog(catalog_path):
    """Fold the catalog's WAL sidecar into the catalog file itself:
    the committed catalog file is the index every reader fetches,
    so it must carry the whole committed state before any reader
    copies it or any upload ships it."""
    import sqlite3

    with sqlite3.connect(str(catalog_path)) as con:
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")


def find_hit_snapshot(root, corpus_identity, list_set_identity):
    """The snapshot id whose manifest records the pair, or None:
    the pin lookup. A store under a mismatched pair is a miss by
    construction, because no node's manifest records it."""
    catalog_mod, _, _ = _dag_modules()
    candidates = catalog_mod.DAGCatalog.find_snapshot_ids_by_metadata(
        root, "corpus_identity", corpus_identity
    )
    catalog = catalog_mod.DAGCatalog(root, read_only=True)
    for snapshot_id in candidates:
        manifest = catalog.get_manifest(snapshot_id)
        if manifest is None:
            continue
        if dict(manifest.metadata).get(
            "list_set_identity"
        ) == list_set_identity:
            return snapshot_id
    return None


def manifest_record(root, snapshot_id):
    """One node's manifest as a plain record, for a publisher
    building a delta on it."""
    catalog_mod, _, _ = _dag_modules()
    catalog = catalog_mod.DAGCatalog(root, read_only=True)
    manifest = catalog.get_manifest(snapshot_id)
    if manifest is None:
        raise ValueError("no snapshot in the catalog: " + snapshot_id)
    return {
        "snapshot_id": manifest.snapshot_id,
        "manifest_sha256": catalog.get_manifest_sha256(snapshot_id),
        "checkpoint_anchor_id": manifest.checkpoint_anchor_id,
        "lineage_depth": manifest.lineage_depth,
        "metadata": dict(manifest.metadata),
    }


class DirectoryProvider:
    """Fetch-by-path over a local snapshots root: the fixture and
    staging provider, with the same contract as the bucket
    provider."""

    def __init__(self, root, prefix=""):
        self.root = pathlib.Path(root)
        self.prefix = prefix

    @property
    def name(self):
        return "directory " + str(self.root)

    def fetch(self, relative_path, dest):
        source = self.root / self.prefix / relative_path
        if not source.is_file():
            raise FileNotFoundError(
                self.name + ": no object at " + relative_path
            )
        dest = pathlib.Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)


class BucketPrefixProvider:
    """Fetch-by-path over the working bucket's hitcache/ prefix,
    through the hub API: the hit store's bucket provider."""

    def __init__(self, bucket, prefix=HITCACHE_PREFIX, api=None,
                 token=None):
        self.bucket = bucket
        self.prefix = prefix
        self.api = api
        self.token = token

    @property
    def name(self):
        return "bucket " + self.bucket + " prefix " + self.prefix

    def fetch(self, relative_path, dest):
        if self.api is None:
            import os

            from huggingface_hub import HfApi

            self.api = HfApi(token=self.token or os.environ.get("HF_TOKEN"))
        dest = pathlib.Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        self.api.download_bucket_files(
            self.bucket, [(self.prefix + relative_path, str(dest))]
        )
        if not dest.is_file():
            raise FileNotFoundError(
                self.name + ": no object at " + relative_path
            )


class HitStoreReader:
    """A pinned read over one hit snapshots root, through the
    remote root form: a provider, a local cache, the catalog fetch
    as the freshness act, digest-verified part materialization,
    and DuckDB resolution over the pinned lineage."""

    def __init__(self, provider, cache_root):
        self.provider = provider
        self.cache_root = pathlib.Path(cache_root)

    def refresh(self):
        """The freshness act, forced: drop the cached catalog so
        the next read fetches the root's current catalog. Parts
        already materialized stay; their digests re-verify on
        use."""
        db_name, sidecars = _catalog_names()
        for name in (db_name,) + sidecars:
            (self.cache_root / name).unlink(missing_ok=True)

    def _catalog(self):
        db_name = _catalog_names()[0]
        catalog_path = self.cache_root / db_name
        if not catalog_path.is_file():
            self.cache_root.mkdir(parents=True, exist_ok=True)
            self.provider.fetch(db_name, catalog_path)
        catalog_mod, _, _ = _dag_modules()
        return catalog_mod.DAGCatalog(self.cache_root, read_only=True)

    def snapshot_for_pair(self, corpus_identity, list_set_identity):
        """The pinned snapshot id for one pair, or None where no
        node's manifest records the pair."""
        catalog = self._catalog()
        catalog_mod, _, _ = _dag_modules()
        candidates = catalog_mod.DAGCatalog.find_snapshot_ids_by_metadata(
            self.cache_root, "corpus_identity", corpus_identity
        )
        for snapshot_id in candidates:
            manifest = catalog.get_manifest(snapshot_id)
            if manifest is None:
                continue
            if dict(manifest.metadata).get(
                "list_set_identity"
            ) == list_set_identity:
                return snapshot_id
        return None

    def _materialize_lineage(self, snapshot_id):
        from edgar_sec.infra.storage.dag.working.traversal import (
            resolve_lineage,
        )

        lineage = resolve_lineage(self.cache_root, snapshot_id)
        for node in lineage.nodes:
            for parts in node.relations.values():
                for part in parts:
                    dest = self.cache_root / part.path
                    if dest.is_file() and hashlib.sha256(
                        dest.read_bytes()
                    ).hexdigest() == part.sha256:
                        continue
                    self.provider.fetch(part.path, dest)
                    digest = hashlib.sha256(dest.read_bytes()).hexdigest()
                    if digest != part.sha256:
                        raise ValueError(
                            "hit part sha256 mismatch: " + part.path
                        )
        return lineage

    def rows_for_pair(self, corpus_identity, list_set_identity):
        """Every hit row under the pair, read through the DAG's
        compiled DuckDB views over the pinned lineage, in the hit
        relation's sort order. A pair no node records is refused
        by name: a miss by construction, never a stale read."""
        snapshot_id = self.snapshot_for_pair(
            corpus_identity, list_set_identity
        )
        if snapshot_id is None:
            raise LookupError(
                "no hit store resolvable for pair: corpus "
                + corpus_identity + ", lists " + list_set_identity
            )
        lineage = self._materialize_lineage(snapshot_id)
        from edgar_sec.infra.storage.dag.working.resolution import (
            compile_virtual_views,
        )
        from edgar_sec.infra.storage import duckdb as duckdb_storage

        spec = hit_relation_spec()
        con = duckdb_storage.connect(database=":memory:")
        try:
            views = compile_virtual_views(
                con, [spec], lineage, self.cache_root
            )
            fetched = con.execute(
                "SELECT filing_key, accession, cik, fiscal_year, "
                "sentence_index, entry_id, token_positions, "
                "slot_assignments FROM " + views[spec.name]
                + " ORDER BY filing_key, sentence_index, entry_id"
            ).fetchall()
        finally:
            con.close()
        names = [name for name, _ in HIT_RELATION["fields"]]
        rows = []
        for values in fetched:
            row = dict(zip(names, values))
            row["token_positions"] = list(row["token_positions"] or [])
            row["slot_assignments"] = list(row["slot_assignments"] or [])
            rows.append(row)
        return rows


def read_local(root, corpus_identity, list_set_identity, cache_root):
    """The pinned read over a local snapshots root, through the
    reader form above with a directory provider."""
    reader = HitStoreReader(DirectoryProvider(root), cache_root)
    return reader.rows_for_pair(corpus_identity, list_set_identity)


def canonical_pair(corpus_identity, list_set_identity):
    """The pair as one canonical string, for run records."""
    return json.dumps(
        {"corpus_identity": corpus_identity,
         "list_set_identity": list_set_identity},
        sort_keys=True, separators=(",", ":"),
    )


def upload_hit_root(local_root, bucket, token=None, api=None,
                    prefix=HITCACHE_PREFIX):
    """Upload one published hit snapshots root to the working
    bucket's hitcache/ prefix, ordered: every part and node file
    first, in path order, then the catalog file last in its own
    batch, so a torn upload leaves readers on the previous tip.
    Returns the destination paths in upload order."""
    import os

    local_root = pathlib.Path(local_root)
    db_name, sidecars = _catalog_names()
    catalog_path = local_root / db_name
    if not catalog_path.is_file():
        raise FileNotFoundError(
            "hit snapshots root carries no catalog: " + str(local_root)
        )
    _checkpoint_catalog(catalog_path)
    if api is None:
        from huggingface_hub import HfApi

        api = HfApi(token=token or os.environ.get("HF_TOKEN"))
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
