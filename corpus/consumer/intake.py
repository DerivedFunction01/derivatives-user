"""Engine intake over the corpus: records, and the standing slice form.

documents() yields the schema's document records as they stand, for
stages that consume the token stream. slice_rows() yields the slice
form the standing engine stages read (doc, year, text), with the text
rebuilt from the record's sentences, so the engine's measure and
pairs stages take the corpus without a change on their side.
"""

from __future__ import annotations


def documents(corpus):
    """The corpus's document records, in order."""
    yield from corpus.records()


def text_of(record):
    """A record's text: its sentences joined in order."""
    return " ".join(" ".join(sentence) for sentence in record["sentences"])


def slice_rows(corpus):
    """The standing slice form over the corpus: doc, year, text."""
    for record in corpus.records():
        yield {
            "doc": record["filing_key"],
            "year": record["fiscal_year"],
            "text": text_of(record),
        }
