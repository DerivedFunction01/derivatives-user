"""The corpus producer: catalog rows in, tokenized corpus out.

Reads filing catalog rows, fetches each accession the rows name,
cleans the filing documents with the edgar-sec-engine document/html
forms, tokenizes them end to end, and publishes the corpus parts and
manifest to the bucket corpus/schema.json names. The producer reads
nothing from the consumer; the schema is the only shared contract.
"""
