"""The tree store: one writer, hash-chained append-only files.

The writer holds an exclusive lock and folds submissions in order;
used as a context manager, it releases the lock on any exit.
"""
import hashlib
import json
import pathlib

CHAINED = ("nodes.jsonl", "constructions.jsonl", "frontier.jsonl",
           "candidates.jsonl", "rounds.jsonl", "dispatch.jsonl")


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def node_hash(node):
    return sha(canon(node))


def read_chain(path):
    """Read a chained JSONL file; returns its entries, verified."""
    entries = []
    prev = ""
    for line in pathlib.Path(path).read_text().splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        if entry["prev"] != prev or entry["hash"] != node_hash(entry["node"]):
            raise ValueError(f"chain broken in {path}")
        entries.append(entry)
        prev = entry["hash"]
    return entries


def verify_store(store):
    """Verify every chained file in a store; returns per-file counts."""
    counts = {}
    for name in CHAINED:
        path = pathlib.Path(store) / name
        if path.exists():
            counts[name] = len(read_chain(path))
    return counts


class Writer:
    """The store's one writer: exclusive lock, ordered fold."""

    def __init__(self, store):
        self.store = pathlib.Path(store)
        self.store.mkdir(parents=True, exist_ok=True)
        self.lock = self.store / ".writer.lock"
        if self.lock.exists():
            raise SystemExit(f"writer lock held: {self.lock}")
        self.lock.write_text("engine\n")
        self.prev = {}
        for name in CHAINED:
            path = self.store / name
            if path.exists():
                entries = read_chain(path)
                self.prev[name] = entries[-1]["hash"] if entries else ""

    def append(self, name, node):
        h = node_hash(node)
        line = {"hash": h, "prev": self.prev.get(name, ""), "node": node}
        with open(self.store / name, "a") as fh:
            fh.write(canon(line) + "\n")
        self.prev[name] = h
        return h

    def close(self):
        if self.lock.exists():
            self.lock.unlink()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False
