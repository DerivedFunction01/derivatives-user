"""Population paths, stated in code, for every bucket and prefix
the design names.

Each entry names the bucket, the prefix, the act that adds to it,
and the module that carries the act. A bucket or prefix whose
population path is not stated here is not a designed bucket. The
producer writes the working bucket's raw/ and corpus/ prefixes; the
catalog/ prefix it only reads (its population is the catalog
pipeline's own publication, stated here so the enumeration is
complete); hitcache/ is the consumer's publish act; and the register
bucket's two snapshots roots are populated by the one-time register
migration executing dag_specs' declarations.
"""

from __future__ import annotations

WORKING_BUCKET = "derivatives-user/derivatives"
REGISTER_BUCKET = "derivatives-user/derivative-gold-register"

POPULATION_PATHS = (
    {
        "bucket": WORKING_BUCKET,
        "prefix": "catalog/",
        "population": "the one-time transfer of the standing filing "
                      "catalog snapshots root, then the catalog "
                      "pipeline's own publication to the bucket "
                      "through the hub API",
        "module": "corpus.producer.bucket_migration",
        "producer_writes": False,
        "note": "the transfer act stands in bucket_migration; the "
                "producer reads this root through the remote root "
                "form (corpus.producer.catalog_intake) and never "
                "republishes the catalog",
    },
    {
        "bucket": WORKING_BUCKET,
        "prefix": "raw/",
        "population": "the producer's fetch act: each fetched filing "
                      "document lands under its accession before any "
                      "cleaning, by the bucket form's bucket raw sink "
                      "or the local form's directory raw sink",
        "module": "corpus.producer.fetch",
        "producer_writes": True,
    },
    {
        "bucket": WORKING_BUCKET,
        "prefix": "corpus/",
        "population": "the producer's build and publish acts: the "
                      "bucket-cached form resumes from the standing "
                      "manifest and publishes new parts first and "
                      "the manifest last; a local build publishes "
                      "unchanged through the same publish act",
        "module": "corpus.producer.cache",
        "producer_writes": True,
    },
    {
        "bucket": WORKING_BUCKET,
        "prefix": "hitcache/",
        "population": "the consumer's publish act: hit nodes under "
                      "the pair identity, parts first and catalog "
                      "last, under the publication discipline",
        "module": "corpus.producer.publication",
        "producer_writes": False,
        "note": "the declarations and the publication discipline "
                "stand in this package; the consumer's publish act "
                "itself is its own step's code",
    },
    {
        "bucket": REGISTER_BUCKET,
        "prefix": "",
        "root": "seen tranche snapshots root",
        "population": "the one-time register migration: one DAG "
                      "snapshots root carrying all six register "
                      "relations restricted to the seen tranche's "
                      "filings, under the register declarations",
        "module": "corpus.producer.bucket_migration",
        "producer_writes": False,
        "note": "the migration act stands in bucket_migration, "
                "executing the declarations in "
                "corpus.producer.dag_specs; snapshot ids name the "
                "tranche and the source manifest "
                "(corpus.producer.publication)",
    },
    {
        "bucket": REGISTER_BUCKET,
        "prefix": "",
        "root": "unseen tranche snapshots root",
        "population": "the one-time register migration: one DAG "
                      "snapshots root carrying all six register "
                      "relations restricted to the unseen tranche's "
                      "filings, under the register declarations",
        "module": "corpus.producer.bucket_migration",
        "producer_writes": False,
        "note": "the migration act stands in bucket_migration, "
                "executing the declarations in "
                "corpus.producer.dag_specs; snapshot ids name the "
                "tranche and the source manifest "
                "(corpus.producer.publication)",
    },
)


def paths_for(bucket):
    """The population paths stated for one bucket, in order."""
    return tuple(p for p in POPULATION_PATHS if p["bucket"] == bucket)


def producer_writes():
    """The prefixes the producer itself writes, in order."""
    return tuple(p for p in POPULATION_PATHS if p["producer_writes"])
