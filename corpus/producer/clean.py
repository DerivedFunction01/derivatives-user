"""Filing cleaning: the edgar-sec-engine normalize call.

The corpus stage cleans each filing document with the published
edgar-sec-engine package. The producer carries no cleaning
composition of its own: cleaning is the package's single
normalize call, with the options this consumer selects
(table geometry off, cosmetic reflow off, attribute stripping
off, non-displaying strip on). XBRL and iXBRL removal is
normalize's standing default through the cleaner's first pass;
no separate strip call stands here, and no second cleaner is
authored (spec R-5). Cleaning correctness is the package's own
test burden; this side's fixtures assert nothing about what the
cleaner does to text.

The dependency is imported at call time so the rest of the
producer imports without it; a missing dependency is refused
by name.
"""

from __future__ import annotations

PIN = "edgar-sec-engine==2.1.0"


def _normalize():
    try:
        from edgar_sec.engine.document.html.cleaner import CleaningOptions
        from edgar_sec.engine.document.html.normalizer import (
            normalize_html_document,
        )
    except ImportError as exc:
        raise RuntimeError(
            "corpus cleaning requires the published dependency " + PIN
        ) from exc
    return CleaningOptions, normalize_html_document


def clean_to_text(raw):
    """One filing document's bytes to its cleaned text, through the
    package's normalize call with this consumer's options."""
    CleaningOptions, normalize_html_document = _normalize()
    html = raw.decode("utf-8", errors="replace")
    return str(
        normalize_html_document(
            html,
            options=CleaningOptions(
                build_table_geometry=False,
                reflow_cosmetics=False,
                strip_attributes=False,
                strip_non_displaying=True,
            ),
        )
    )
