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


def validate_row(row):
    """Return one catalog row, or refuse it by name.

    A row missing a required field is refused: the accession it
    cannot name is a row the build cannot fetch. Every intake form
    (a JSON-lines export, the catalog DAG intake in catalog_intake)
    validates through this one home.
    """
    missing = [name for name in REQUIRED if not row.get(name)]
    if missing:
        raise ValueError(
            "catalog row missing required fields: " + ", ".join(missing)
        )
    return row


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
