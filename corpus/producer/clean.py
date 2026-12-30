"""Filing cleaning: the edgar-sec-engine document/html forms.

The corpus stage cleans each filing document with the published
edgar-sec-engine package (pin in corpus/schema.json): the cleaner's
composed pipeline first (inline XBRL unwrapped, ix:header and
ix:hidden dropped whole as pure metadata, entities decoded, web-only
chrome stripped), then the normalizer's document rendering to text.
Taxonomy member tokens, repeated CIK and date strings, and numeric
entities are the leakage this stage exists to remove; they live in
the header and hidden blocks the pipeline drops, not in prose.

The dependency is imported at call time so the rest of the producer
imports without it; a missing dependency is refused by name.
"""

from __future__ import annotations

PIN = "edgar-sec-engine==2.0.1"


def _forms():
    try:
        from edgar_sec.engine.document.html import cleaner, normalizer
    except ImportError as exc:
        raise RuntimeError(
            "corpus cleaning requires the published dependency " + PIN
        ) from exc
    return cleaner, normalizer


def clean_to_text(raw):
    """One filing document's bytes to its cleaned text: markup, inline
    XBRL, and entities gone; tables rendered as text in place."""
    cleaner, normalizer = _forms()
    html = raw.decode("utf-8", errors="replace")
    return str(normalizer.normalize_html_document(cleaner.clean_html_for_parsing(html)))
