"""The tree store: one writer, hash-chained append-only files.

The writer holds an exclusive lock and folds submissions in order;
used as a context manager, it releases the lock on any exit.
"""
import hashlib
import json
import os
import pathlib

CHAINED = ("nodes.jsonl", "constructions.jsonl", "frontier.jsonl",
           "candidates.jsonl", "rounds.jsonl", "dispatch.jsonl")


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def node_hash(node):
    return sha(canon(node))


def _lines(path):
    return [l for l in pathlib.Path(path).read_text().splitlines()
            if l.strip()]


def read_chain(path, tolerate_torn=False):
    """Read a chained JSONL file; returns its entries, verified.
    A torn final line is the uncommitted tail, tolerated only there."""
    entries = []
    prev = ""
    lines = _lines(path)
    for i, line in enumerate(lines):
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            if tolerate_torn and i == len(lines) - 1:
                break
            raise ValueError(f"chain broken in {path}: torn line {i}")
        if entry["prev"] != prev or entry["hash"] != node_hash(entry["node"]):
            raise ValueError(f"chain broken in {path}")
        entries.append(entry)
        prev = entry["hash"]
    return entries


def truncate_torn_tail(path):
    """Drop a torn final line from a chain file; returns 1 if dropped."""
    lines = _lines(path)
    if not lines:
        return 0
    try:
        json.loads(lines[-1])
        return 0
    except json.JSONDecodeError:
        pathlib.Path(path).write_text(
            "".join(l + "\n" for l in lines[:-1]))
        return 1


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
        self.torn_dropped = 0
        if self.lock.exists():
            try:
                holder = int(self.lock.read_text().strip())
            except ValueError:
                holder = None
            if holder is not None:
                try:
                    os.kill(holder, 0)
                    raise SystemExit(f"writer lock held: {self.lock}")
                except ProcessLookupError:
                    pass
                except PermissionError:
                    raise SystemExit(f"writer lock held: {self.lock}")
            self.lock.unlink()
        self.lock.write_text(f"{os.getpid()}\n")
        self.prev = {}
        for name in CHAINED:
            path = self.store / name
            if path.exists():
                self.torn_dropped += truncate_torn_tail(path)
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
