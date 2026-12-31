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
the bucket provider rides the hub API against the working bucket's
catalog/ prefix; the directory provider reads a local snapshots root
(the fixture and staging form). Rows map from the catalog's target
schema fields to the corpus schema's catalog-row fields and validate
through the catalog module, the one validation home: a row whose
only missing field is the primary document is collected into the
intake's skip record (see CatalogIntake.skipped) and the intake
proceeds over the remaining rows; every other validation failure
refuses the intake.
"""

from __future__ import annotations

import pathlib
import shutil

from . import catalog as catalog_mod

CATALOG_PREFIX = "catalog/"
TARGET_RELATION = "filing_targets"
INDEX_KEY = "accession"


class DirectoryProvider:
    """Fetch-by-path over a local snapshots root: the fixture and
    staging provider, with the same contract as the bucket provider."""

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
    """Fetch-by-path over one bucket prefix, through the hub API:
    the catalog root's provider at its bucket home."""

    def __init__(self, bucket, prefix=CATALOG_PREFIX, api=None, token=None):
        self.bucket = bucket
        self.prefix = prefix
        self.api = api
        self.token = token

    @property
    def name(self):
        return "bucket " + self.bucket + " prefix " + self.prefix

    def fetch(self, relative_path, dest):
        from . import publish as publish_mod

        api = self.api or publish_mod._api(self.token)
        dest = pathlib.Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        api.download_bucket_files(
            self.bucket, [(self.prefix + relative_path, str(dest))]
        )
        if not dest.is_file():
            raise FileNotFoundError(
                self.name + ": no object at " + relative_path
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
    (the target's report_date), and the primary document. The target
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
    }


def row_of_target(target):
    """One filing_targets row as a validated corpus catalog row."""
    return catalog_mod.validate_row(map_target(target))


class CatalogIntake:
    """The intake over one catalog snapshots root: a provider and a
    local cache directory, read through the remote root form. Rows
    the intake cannot fetch (an empty primary document, the one
    skippable defect) collect in self.skipped, in read order, each
    entry naming the accession and the missing field; the reads
    return only the buildable rows."""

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
