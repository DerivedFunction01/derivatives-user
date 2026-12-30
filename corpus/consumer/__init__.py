"""The corpus consumer: the engine-side intake over the bucket corpus.

Reads the published corpus (a local mirror of the bucket, or the
bucket itself), verifies every part against the manifest before
reading it, and yields the schema's document records. The consumer
imports nothing from the producer; the schema is the only shared
contract.
"""
