"""One-pass matching over the package's declared token streams.

The corpus token stream is the matcher's one consumed stream
for corpus matching (spec section 6, D-11): the consumer
registers it as the "corpus" stream, and no corpus text is
matched under any other stream. The package's three standing
tokenizers are three further streams, serving the package's
internal pattern, screen, and derivation surfaces only, never
corpus matching, preserved exactly as they stand: they
disagree on apostrophes
and on digit-letter runs, and no stream is unified into another
here. Each stream is named for its home module:

- "anchors": anchors.tokens, over the compiled pattern
  anchors.TOK. Keeps one apostrophe group inside a word and
  keeps digit runs as their own tokens.
- "screen": screen._tokens, over the compiled pattern
  screen.TOK. Letter-digit runs stay together as one token.
- "derive": derive.tokens, over the compiled pattern
  derive.TOK. Letters only; digits split runs and drop out.

Matching is one pass of Aho-Corasick over the token alphabet
(the Matcher class below), replacing slice comparison at every
start position. The DocumentIndex class carries each document
tokenized once per requested stream, with token offsets and
sentence spans computed once, so consumers never re-tokenize
or re-split a body.

Offset rule: tokenize returns, for each token, the (start, end)
character offsets of its match. The standing tokenizers match
against the lowered text, so the offsets index the lowered
text. Where lowering preserves length, which covers every
character whose lowercase form is a single character, the
offsets also index the original text and satisfy
text[start:end].lower() == token. Known exception: a character
whose lowercase form expands to more than one character (for
example U+0130) shifts every later offset relative to the
original text. Tokens still equal the standing tokenizer's
output on such input; only the offsets' frame differs, and it
is the lowered text's frame. This module states the exception
rather than repairing it, because repairing it would change
either the tokens or the offsets' meaning per input.
"""
from collections import deque

from . import anchors as anchors_mod
from . import derive as derive_mod
from . import screen as screen_mod

STREAMS = {
    "anchors": anchors_mod.TOK,
    "screen": screen_mod.TOK,
    "derive": derive_mod.TOK,
}

STREAM_TOKENIZERS = {
    "anchors": anchors_mod.tokens,
    "screen": screen_mod._tokens,
    "derive": derive_mod.tokens,
}


class EmptyPatternError(ValueError):
    """A pattern whose token tuple is empty was offered to a
    Matcher. Empty patterns are refused at construction;
    consumers own the empty-pattern edge in their own terms."""


def tokenize(stream, text):
    """(tokens, offsets) for text under the named stream.

    tokens equals the stream's standing tokenizer output on
    every input. offsets holds one (start, end) pair per token,
    in the frame stated in the module docstring.
    """
    pattern = STREAMS[stream]
    lowered = text.lower()
    tokens = []
    offsets = []
    for match in pattern.finditer(lowered):
        tokens.append(match.group())
        offsets.append((match.start(), match.end()))
    return tokens, offsets


class Matcher:
    """Aho-Corasick over token tuples, for one declared stream.

    Constructed from a mapping of pattern id to token tuple,
    the patterns already tokenized in the matcher's stream.
    Use from_texts to build one from raw pattern texts through
    the stream's own tokenizer.

    Hit order: match returns hits ordered by end index
    ascending; hits sharing an end index are ordered by start
    index ascending (the longest pattern first); hits with the
    same start and end (distinct pattern ids over one token
    tuple) are ordered as their ids were inserted into the
    construction mapping. The order is a property of the
    construction and the input token list only, so the same
    matcher over the same tokens returns the identical hit
    list on every call. Consumers regroup hits as they need.
    """

    def __init__(self, stream, patterns):
        if stream not in STREAMS:
            raise KeyError(f"unknown token stream {stream!r}")
        self.stream = stream
        self.patterns = {}
        children = [{}]
        outputs = [[]]
        for pattern_id, toks in patterns.items():
            toks = tuple(toks)
            if not toks:
                raise EmptyPatternError(
                    f"pattern {pattern_id!r} has an empty token tuple")
            self.patterns[pattern_id] = toks
            node = 0
            for tok in toks:
                nxt = children[node].get(tok)
                if nxt is None:
                    nxt = len(children)
                    children[node][tok] = nxt
                    children.append({})
                    outputs.append([])
                node = nxt
            outputs[node].append(pattern_id)
        self._children = children
        self._fail = self._build_failures(children, outputs)
        self._outputs = outputs

    @staticmethod
    def _build_failures(children, outputs):
        """Breadth-first failure links; each node's output list
        gains its failure node's outputs after its own, so a
        node's outputs run longest pattern first."""
        fail = [0] * len(children)
        queue = deque()
        for tok, node in children[0].items():
            fail[node] = 0
            queue.append(node)
        while queue:
            node = queue.popleft()
            outputs[node] = outputs[node] + outputs[fail[node]]
            for tok, nxt in children[node].items():
                queue.append(nxt)
                back = fail[node]
                while back and tok not in children[back]:
                    back = fail[back]
                fail[nxt] = children[back].get(tok, 0)
        return fail

    @classmethod
    def from_texts(cls, stream, texts):
        """Build a Matcher from a mapping of pattern id to raw
        pattern text, tokenized by the stream's own tokenizer."""
        patterns = {}
        for pattern_id, text in texts.items():
            toks, _offsets = tokenize(stream, text)
            patterns[pattern_id] = tuple(toks)
        return cls(stream, patterns)

    def match(self, tokens):
        """Every hit as (pattern_id, start, end), in the order
        stated in the class docstring. end is exclusive: a hit
        covers tokens[start:end]. Overlapping hits, and hits
        where one pattern is a prefix of another, all appear.
        One pass over tokens; the cost is the token count plus
        the hit count."""
        hits = []
        node = 0
        children = self._children
        fail = self._fail
        outputs = self._outputs
        for index, tok in enumerate(tokens):
            while node and tok not in children[node]:
                node = fail[node]
            node = children[node].get(tok, 0)
            for pattern_id in outputs[node]:
                start = index + 1 - len(self.patterns[pattern_id])
                hits.append((pattern_id, start, index + 1))
        return hits


class _Document:
    __slots__ = ("body", "by_stream", "spans")

    def __init__(self, body, by_stream, spans):
        self.body = body
        self.by_stream = by_stream
        self.spans = spans


class DocumentIndex:
    """Per-run index over an ordered list of (doc_id, body)
    pairs, built once.

    Each document is tokenized once per requested stream and
    its sentence spans are computed once, through
    patterns.sentence_spans. Build cost is linear in the total
    token count across documents and requested streams.
    Accessors return the stored objects; reads never recompute.
    """

    def __init__(self, documents, streams):
        streams = tuple(streams)
        for stream in streams:
            if stream not in STREAMS:
                raise KeyError(f"unknown token stream {stream!r}")
        self._streams = streams
        self._doc_ids = []
        self._docs = {}
        # Imported here, not at module level: patterns imports
        # this module, so a module-level import would cycle.
        from . import patterns as patterns_mod
        for doc_id, body in documents:
            by_stream = {}
            for stream in streams:
                by_stream[stream] = tokenize(stream, body)
            spans = patterns_mod.sentence_spans(body)
            self._doc_ids.append(doc_id)
            self._docs[doc_id] = _Document(body, by_stream, spans)

    @property
    def doc_ids(self):
        """Document ids in the order they were supplied."""
        return list(self._doc_ids)

    @property
    def streams(self):
        """The streams this index was built over."""
        return self._streams

    def body(self, doc):
        """The document's body text."""
        return self._docs[doc].body

    def tokens(self, doc, stream):
        """The document's tokens under the named stream."""
        return self._docs[doc].by_stream[stream][0]

    def offsets(self, doc, stream):
        """The document's token offsets under the named stream,
        one (start, end) pair per token, in token order."""
        return self._docs[doc].by_stream[stream][1]

    def sentence_spans(self, doc):
        """The document's sentence spans as (start, end) pairs,
        as computed once at build by patterns.sentence_spans."""
        return self._docs[doc].spans

    def sentences(self, doc):
        """The document's sentence texts, sliced from its body
        by its stored sentence spans."""
        body = self._docs[doc].body
        return [body[start:end]
                for start, end in self._docs[doc].spans]
