"""The corpus consumer: the re-formed engine's intake.

Reads the cached corpus files (a local mirror of the bucket, or
the bucket itself; the producer's two forms are indistinguishable
to it), verifies every part's sha256 against the manifest before
reading it, and runs the compiled word lists over the corpus token
stream to the hit store: the consumer's named, schema-carrying
output in the DAG snapshots-root form, published and read back
under the pair identity (corpus identity, list-set identity).
The consumer is the engine's intake (build, match, store, and the
command form in __main__); the standing slice form survives only
as an export in intake, for stages outside the re-formed engine.
The consumer imports nothing from the producer; the schema is the
only shared contract.
"""
