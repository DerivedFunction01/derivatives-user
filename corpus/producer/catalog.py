"""Filing catalog rows: the producer's metadata intake.

A catalog row names one filing occurrence: its accession, CIK, form,
file date, period of report, and the documents to fetch (the primary
document, and Exhibit 13 where the row names one). Rows arrive as a
JSON-lines export of the filing catalog or through the catalog DAG
intake; the fields read here are the ones corpus/schema.json
declares.

Every row carries the primary document's resolution in the filing
catalog pipeline's solved form: document_path (the locator the
build fetches), document_path_source (the pipeline class that
produced the locator: primary_document, or submission_bundle where
the primary document is missing and the locator is the
complete-submission bundle), archive_url, and primary_exhibit_like.
Rows the catalog materialized carry the four fields already; rows
arriving without them (the JSON-lines export form) derive them
here, at validation, so both forms emit one shape.
"""

from __future__ import annotations

import json
import pathlib

REQUIRED = ("accession", "cik", "form", "file_date", "document_path")

SKIPPABLE_MISSING = ("document_path",)

PATH_SOURCE_PRIMARY = "primary_document"
PATH_SOURCE_BUNDLE = "submission_bundle"


def _resolution_functions():
    """The published package's resolution surface, imported at
    call time as clean.py imports the cleaner: the archive URL
    builder (which qualifies the placeholder stub names), the
    hyphenated accession form (the bundle name's shape), and the
    exhibit-like filename classification."""
    try:
        from edgar_sec.domain.filing_catalog.document_names import (
            is_primary_exhibit_filename,
        )
        from edgar_sec.engine.submissions.helpers import (
            accession_hyphenated,
            build_archive_url,
        )
    except ImportError as exc:
        raise RuntimeError(
            "catalog resolution requires the published dependency "
            "(the pin stands in pyproject.toml)"
        ) from exc
    return build_archive_url, accession_hyphenated, (
        is_primary_exhibit_filename
    )


def resolve_row(row):
    """One catalog row with its resolution fields carried.

    A row that already carries document_path is the catalog's
    materialized form and returns unchanged. A row without it
    derives the same fields: the stub and URL half goes through
    the package's build_archive_url; the bundle half (a missing
    primary document resolves to the hyphenated accession plus
    .txt, source submission_bundle) is a local mirror of the
    catalog materialization's rule, declared in the plan a
    sanctioned divergence with this module as its one home,
    pinned by a specimen test against the materialized outputs.
    A row whose accession cannot ground a derivation keeps no
    document_path, so validation names the lack instead of this
    function raising over it.
    """
    if row.get("document_path"):
        return dict(row)
    build_archive_url, accession_hyphenated, (
        is_primary_exhibit_filename
    ) = _resolution_functions()
    resolved = dict(row)
    primary = str(row.get("primary_document") or "").strip() or None
    accession = row.get("accession")
    cik = row.get("cik")
    bundle_name = None
    if not primary and accession:
        try:
            bundle_name = accession_hyphenated(accession) + ".txt"
        except (TypeError, ValueError):
            bundle_name = None
    if primary:
        resolved["document_path"] = primary
        resolved["document_path_source"] = PATH_SOURCE_PRIMARY
        url, reason = build_archive_url(cik, accession, primary)
        resolved["archive_url"] = url
        if reason and reason.startswith("primary_document_stub:"):
            # A derived stub locator is locator construction, not
            # evidence authorizing retrieval: the marker carries
            # that fact to the fetch leg, which lands such rows
            # under the placeholder-unresolved class instead of
            # fetching on the strength of the construction. A
            # catalog-materialized stub row carries no marker: its
            # qualified locator is the catalog's own.
            resolved["archive_url_constructed"] = True
    elif bundle_name:
        resolved["document_path"] = bundle_name
        resolved["document_path_source"] = PATH_SOURCE_BUNDLE
        url, _reason = build_archive_url(cik, accession, bundle_name)
        resolved["archive_url"] = url
    resolved["primary_exhibit_like"] = bool(
        primary and is_primary_exhibit_filename(primary)
    )
    return resolved


def missing_fields(row):
    """The required fields a catalog row lacks, in declaration
    order."""
    return [name for name in REQUIRED if not row.get(name)]


def validate_row(row):
    """Return one catalog row in its resolved shape, or refuse it
    by name.

    A row missing a required field is refused: the accession it
    cannot name is a row the build cannot fetch. Every intake form
    (a JSON-lines export, the catalog DAG intake in catalog_intake)
    validates through this one home, and resolution runs here so
    both forms emit one shape.
    """
    resolved = resolve_row(row)
    missing = missing_fields(resolved)
    if missing:
        raise ValueError(
            "catalog row missing required fields: " + ", ".join(missing)
        )
    return resolved


def partition_row(row):
    """One catalog row's intake disposition, as a (row, skip) pair.

    A row that validates returns (row, None). A row with no
    derivable locator at all returns (None, skip): after
    resolution, the only way a row lacks document_path is an
    accession that cannot ground the bundle derivation, a catalog
    defect the pipeline's materialization cannot produce (its
    locator branch always yields a path), and the intake collects
    the row under the build's skip record instead of refusing the
    whole intake on it. The skip entry names the row's accession
    and the missing field. Every other defect refuses through
    validate_row, by name.
    """
    resolved = resolve_row(row)
    missing = missing_fields(resolved)
    if not missing:
        return resolved, None
    if tuple(missing) == SKIPPABLE_MISSING:
        return None, {
            "accession": resolved.get("accession"),
            "missing": list(missing),
        }
    return validate_row(resolved), None


def read_catalog_rows(path):
    """Yield catalog rows from a JSON-lines export, in file order."""
    for line in pathlib.Path(path).read_text().splitlines():
        if not line.strip():
            continue
        yield validate_row(json.loads(line))


def fiscal_year_of(row):
    """The filing's fiscal year: the period of report's year, falling
    back to the file date's year."""
    for field in ("period_of_report", "file_date"):
        value = row.get(field)
        if value:
            return int(str(value)[:4])
    raise ValueError("catalog row carries no dated field: " + str(row.get("accession")))


def filing_key_of(row):
    """The corpus key for a catalog row: cik_fiscal-year."""
    return f"{row['cik']}_{fiscal_year_of(row)}"
