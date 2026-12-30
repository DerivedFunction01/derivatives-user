"""The filing corpus: producer, schema, and consumer as separated surfaces.

The producer (corpus.producer) builds the tokenized whole-filing corpus
from filing catalog rows and publishes it to its bucket. The consumer
(corpus.consumer) reads the published corpus back for the engine. The
only shared contract between them is corpus/schema.json: the bucket,
the manifest form, the catalog-row fields the producer reads, and the
document record the consumer yields.
"""
