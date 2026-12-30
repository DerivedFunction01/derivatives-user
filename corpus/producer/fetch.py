"""Accession fetch: the documents a catalog row names.

A fetcher returns one row's documents as (role, name, bytes) triples
in fetch order: the primary document first, Exhibit 13 second where
the row names one. Two fetchers stand: the local fetcher, which reads
a directory laid out by accession (the fixture and staging form), and
the archives fetcher, which reads the filings from the SEC archives
(the production form; venue work, never run from the authoring
machine).
"""

from __future__ import annotations

import pathlib
import urllib.request

ARCHIVES_BASE = "https://www.sec.gov/Archives/edgar/data"
USER_AGENT = "derivative-corpus-build/1.0 (research)"


def _documents_of(row):
    docs = [("primary", row["primary_document"])]
    if row.get("exhibit13_document"):
        docs.append(("exhibit13", row["exhibit13_document"]))
    return docs


class LocalFetcher:
    """Reads filing documents from a local directory: one directory
    per accession, named by the dashed accession, holding the
    documents under the names the catalog row carries."""

    def __init__(self, root):
        self.root = pathlib.Path(root)

    def fetch(self, row):
        out = []
        for role, name in _documents_of(row):
            path = self.root / row["accession"] / name
            out.append((role, name, path.read_bytes()))
        return out


class ArchivesFetcher:
    """Fetches filing documents from the SEC archives by accession.

    The production fetcher: a corpus build run fires it on a venue,
    never on the authoring machine.
    """

    def __init__(self, user_agent=USER_AGENT):
        self.user_agent = user_agent

    def url_for(self, row, name):
        cik = str(int(row["cik"]))
        accession = row["accession"].replace("-", "")
        return f"{ARCHIVES_BASE}/{cik}/{accession}/{name}"

    def fetch(self, row):
        out = []
        for role, name in _documents_of(row):
            request = urllib.request.Request(
                self.url_for(row, name),
                headers={"User-Agent": self.user_agent},
            )
            with urllib.request.urlopen(request) as response:
                out.append((role, name, response.read()))
        return out
