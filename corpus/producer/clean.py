"""Filing cleaning: the edgar-sec-engine document/html forms.

The corpus stage cleans each filing document with the published
edgar-sec-engine package (pin in corpus/schema.json), in the
configuration the normalizer pricing account recommends:

- strip_non_displaying_blocks runs once, ahead of the normalizer.
  It is the F-04 cure, a named defect cure in this step: on the
  previously composed path the call was absent from the chain, so
  a filing's head, title, stylesheet, and script content reached
  the tokenizer as tokens, against the spec's assertion that
  non-displaying blocks are stripped. The one published call drops
  head, script, and style blocks whole.
- normalize_html_document then runs with its defaults
  (unwrap_false_tables left True). The producer carries no
  clean_html_for_parsing pre-call: the normalizer runs the cleaner
  internally as its first step, so a pre-call pays the cleaner
  chain (about seven passes) twice per document at zero token
  delta. The normalizer's internal clean is the one clean.

The unsafe-drop list binds this form entire: the ix:header and
ix:hidden whole-block drop, the inline XBRL unwrap, entity
decoding, the zero-width half of unicode whitespace sanitization,
and the ASCII render's cell separation all stand, as the package
composes them, and the render itself is never bypassed (cell
separation is load-bearing; decompose alone fuses adjacent cells).
No second cleaner is authored (spec R-5). Page markers stay
unadopted: they are not in this path. Table geometry's cost is
not capturable on the published surface and is not priced as a
saving; no hand-rolled path goes around it.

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
    """One filing document's bytes to its cleaned text: non-displaying
    blocks dropped whole, markup and inline XBRL cleaned by the
    normalizer's internal clean, entities decoded, tables rendered
    as text in place."""
    cleaner, normalizer = _forms()
    html = raw.decode("utf-8", errors="replace")
    html = cleaner.strip_non_displaying_blocks(html)
    return str(normalizer.normalize_html_document(html))
