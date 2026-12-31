"""Filing catalog rows: the producer's metadata intake.

A catalog row names one filing occurrence: its accession, CIK, form,
file date, period of report, and the documents to fetch (the primary
document, and Exhibit 13 where the row names one). Rows arrive as a
JSON-lines export of the filing catalog; the fields read here are the
ones corpus/schema.json declares.
"""

from __future__ import annotations

import json
import pathlib

REQUIRED = ("accession", "cik", "form", "file_date", "primary_document")

SKIPPABLE_MISSING = ("primary_document",)


def missing_fields(row):
    """The required fields a catalog row lacks, in declaration
    order."""
    return [name for name in REQUIRED if not row.get(name)]


def validate_row(row):
    """Return one catalog row, or refuse it by name.

    A row missing a required field is refused: the accession it
    cannot name is a row the build cannot fetch. Every intake form
    (a JSON-lines export, the catalog DAG intake in catalog_intake)
    validates through this one home.
    """
    missing = missing_fields(row)
    if missing:
        raise ValueError(
            "catalog row missing required fields: " + ", ".join(missing)
        )
    return row


def partition_row(row):
    """One catalog row's intake disposition, as a (row, skip) pair.

    A row that validates returns (row, None). A row whose only
    missing field is the primary document returns (None, skip):
    the catalog of record carries such rows at scale, no fetch can
    cure the defect (the row names no document to fetch), and the
    intake collects the row under the build's skip record instead
    of refusing the whole intake on it. The skip entry names the
    row's accession and the missing field. Every other defect
    refuses through validate_row, by name.
    """
    missing = missing_fields(row)
    if not missing:
        return row, None
    if tuple(missing) == SKIPPABLE_MISSING:
        return None, {
            "accession": row.get("accession"),
            "missing": list(missing),
        }
    return validate_row(row), None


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
