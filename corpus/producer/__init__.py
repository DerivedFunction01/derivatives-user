"""The corpus producer: catalog rows in, tokenized corpus out.

Reads filing catalog rows (from a JSON-lines export, or from the
filing catalog's DAG snapshot through catalog_intake), fetches each
accession the rows name, cleans the filing documents with the
published package's document/html forms, tokenizes them end to end,
and publishes the corpus parts and manifest to the bucket
corpus/schema.json names, in both cache forms (cache). The DAG
relation declarations stand in dag_specs, the common publication
discipline in publication, and every bucket's population path in
population. The producer reads nothing from the consumer; the
schema is the only shared contract.
"""
