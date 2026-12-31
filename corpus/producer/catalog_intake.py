"""Catalog-row intake: the producer's in-repo producer of catalog
rows, from the filing catalog's DAG snapshot.

Rows arrive from the filing catalog's DAG snapshots root at its
bucket home under the working bucket's catalog/ prefix, read through
the published package's RemoteCatalogRoot form, never from an
untracked scratch script. The read sequence is the remote root's
own: the root fetches the catalog file into its local cache when
the cache lacks it (the freshness act), point reads prune parts by the
declared accession index key and materialize only the located parts,
digest-verified, and resolution runs unchanged on the cache.

The producer does not republish the catalog: later snapshots arrive
by the catalog pipeline's own publication to the bucket, and this
intake only reads. Providers are the package's fetch-by-path form:
the bucket provider is the published package's bucket provider,
built through its factory and composed with the working bucket's
catalog/ prefix; the directory provider is the published package's
LocalDirectoryProvider over a local snapshots root (the fixture and
staging form). Rows map from the catalog's target schema fields to
the corpus schema's catalog-row fields, carrying the catalog's
materialized resolution columns (document_path,
document_path_source, archive_url, primary_exhibit_like) beside the
standing fields, and validate through the catalog module, the one
validation home: a row with no derivable locator at all is
collected into the intake's skip record (see CatalogIntake.skipped)
and the intake proceeds over the remaining rows; every other
validation failure refuses the intake.
"""

from __future__ import annotations

import pathlib

from . import catalog as catalog_mod

CATALOG_PREFIX = "catalog/"
TARGET_RELATION = "filing_targets"
INDEX_KEY = "accession"


class PrefixedProvider:
    """One provider composed with a bucket prefix: the wrapped
    provider addresses a bucket-rooted store, and this root lives
    under a prefix of a shared bucket, so fetches join the prefix
    before delegating. Carries no hub logic of its own: the
    download, the token, and the failure form are the wrapped
    provider's."""

    def __init__(self, provider, prefix=CATALOG_PREFIX):
        self.provider = provider
        self.prefix = prefix

    @property
    def name(self):
        return self.provider.name + " prefix " + self.prefix

    def fetch(self, relative_path, dest):
        return self.provider.fetch(self.prefix + relative_path, dest)


def bucket_provider(bucket, token=None, prefix=CATALOG_PREFIX):
    """The catalog root's bucket provider: the published package's
    bucket provider, built through its factory and composed with
    the catalog/ prefix the snapshots root lives under in the
    working bucket."""
    from edgar_sec.infra.storage.remote.factory import build_provider

    return PrefixedProvider(
        build_provider("huggingface-bucket", bucket, token=token),
        prefix=prefix,
    )


def _remote_root_class():
    try:
        from edgar_sec.infra.storage.remote.root import RemoteCatalogRoot
    except ImportError as exc:
        raise RuntimeError(
            "catalog intake requires the published dependency "
            "(the pin stands in pyproject.toml)"
        ) from exc
    return RemoteCatalogRoot


def map_target(target):
    """One filing_targets row mapped to the corpus catalog-row
    fields, unvalidated: accession, CIK (the target's source_cik),
    form, file date (the target's filing_date), period of report
    (the target's report_date), the primary document, and the
    catalog's materialized resolution columns (document_path,
    document_path_source, archive_url, primary_exhibit_like),
    carried beside the standing fields, never discarded. The target
    schema carries no Exhibit 13 document name, so the row names
    none."""
    return {
        "accession": target["accession"],
        "cik": target["source_cik"],
        "form": target["form"],
        "file_date": target["filing_date"],
        "period_of_report": target.get("report_date") or None,
        "primary_document": target["primary_document"],
        "exhibit13_document": None,
        "document_path": target.get("document_path"),
        "document_path_source": target.get("document_path_source"),
        "archive_url": target.get("archive_url"),
        "primary_exhibit_like": target.get("primary_exhibit_like"),
    }


def row_of_target(target):
    """One filing_targets row as a validated corpus catalog row."""
    return catalog_mod.validate_row(map_target(target))


class CatalogIntake:
    """The intake over one catalog snapshots root: a provider and a
    local cache directory, read through the remote root form. Rows
    with no derivable locator at all (the one skippable defect)
    collect in self.skipped, in read order, each entry naming the
    accession and the missing field; the reads return only the
    buildable rows."""

    def __init__(self, provider, cache_root, branch=None):
        self.provider = provider
        self.cache_root = pathlib.Path(cache_root)
        self.branch = branch
        self._root = None
        self.skipped = []

    def root(self):
        if self._root is None:
            RemoteCatalogRoot = _remote_root_class()
            self._root = RemoteCatalogRoot(
                self.provider, self.cache_root, branch=self.branch
            )
        return self._root

    def refresh(self):
        """The freshness act, forced: drop the cached catalog file
        so the next read fetches the bucket's current catalog. Parts
        already materialized stay; their digests re-verify on use.
        The catalog file name is the published package's, from its
        DAG paths module."""
        from edgar_sec.infra.storage.dag.paths import CATALOG_DB_NAME

        for name in (CATALOG_DB_NAME, CATALOG_DB_NAME + "-wal",
                     CATALOG_DB_NAME + "-shm"):
            (self.cache_root / name).unlink(missing_ok=True)
        self._root = None

    def tip_snapshot_id(self):
        """The snapshot id the branch pointer names in the fetched
        catalog."""
        return self.root().tip_snapshot_id()

    def _collect_skip(self, skip):
        if all(entry["accession"] != skip["accession"]
               for entry in self.skipped):
            self.skipped.append(skip)

    def _read_rows(self, paths, accessions=None):
        import pyarrow.parquet as pq

        rows = []
        for path in paths:
            table = pq.read_table(path)
            for target in table.to_pylist():
                if accessions is not None and (
                    target["accession"] not in accessions
                ):
                    continue
                row, skip = catalog_mod.partition_row(
                    map_target(target)
                )
                if skip is not None:
                    self._collect_skip(skip)
                    continue
                rows.append(row)
        return rows

    def rows_for_accessions(self, accessions):
        """The catalog rows for the named accessions: the declared
        accession key index locates the source rows, only the
        located parts materialize, digest-verified, and the rows
        read from them in accession order."""
        wanted = list(dict.fromkeys(accessions))
        if not wanted:
            return []
        located = self.root().resolve_key(
            TARGET_RELATION, INDEX_KEY, wanted
        )
        part_paths = sorted(
            {loc[0] for locs in located.values() for loc in locs}
        )
        paths = [self.cache_root / part_path for part_path in part_paths]
        rows = self._read_rows(paths, set(wanted))
        order = {accession: i for i, accession in enumerate(wanted)}
        rows.sort(key=lambda row: order[row["accession"]])
        return rows

    def all_rows(self):
        """Every catalog row at the pinned tip, in part order."""
        paths = self.root().resolve_relation(TARGET_RELATION)
        return self._read_rows(list(paths))
