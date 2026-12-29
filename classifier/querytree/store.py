"""The tree store: one writer, hash-chained append-only files.

The writer holds an exclusive lock and folds submissions in order;
used as a context manager, it releases the lock on any exit.
"""
import fcntl
import hashlib
import json
import os
import pathlib

CHAINED = ("nodes.jsonl", "constructions.jsonl", "frontier.jsonl",
           "candidates.jsonl", "rounds.jsonl", "dispatch.jsonl",
           "screens.jsonl", "cells.jsonl")

BUDGET_KEYS = ("round_node_budget", "ceiling_budget", "pairs_budget",
               "filler_budget")


def set_budget(store, key, value):
    """Set one operator budget in the store's config, atomically.
    Budgets are operator state: the verbs read them at fire time,
    so a raised bound serves from the next launch, no re-init."""
    if key not in BUDGET_KEYS:
        raise ValueError(f"unknown budget: {key}")
    path = pathlib.Path(store) / "config.json"
    config = json.loads(path.read_text())
    if key == "filler_budget":
        config.setdefault("declared_bounds", {})[key] = int(value)
    else:
        config[key] = int(value)
    atomic_write(path, json.dumps(config, indent=1) + "\n")
    return read_budgets(store)


def read_budgets(store):
    """Every budget the engine reads, at its standing value."""
    path = pathlib.Path(store) / "config.json"
    config = json.loads(path.read_text()) if path.exists() else {}
    return {
        "round_node_budget": config.get("round_node_budget", 50),
        "ceiling_budget": config.get("ceiling_budget", 10000),
        "pairs_budget": config.get("pairs_budget")
                        or config.get("round_node_budget", 50),
        "filler_budget": (config.get("declared_bounds") or {}).get(
            "filler_budget", 500),
    }


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def node_hash(node):
    return sha(canon(node))


def _lines(path):
    return [l for l in pathlib.Path(path).read_text().splitlines()
            if l.strip()]


def read_chain_status(path):
    """Read a chain to its verified prefix; return (entries, tear).
    No read raises on a tear; the tear's index is the verdict's."""
    entries = []
    prev = ""
    tear = None
    for i, line in enumerate(_lines(path)):
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            tear = i
            break
        if not isinstance(entry, dict) or not all(
                k in entry for k in ("prev", "hash", "node")):
            tear = i
            break
        if entry["prev"] != prev or entry["hash"] != node_hash(entry["node"]):
            tear = i
            break
        entries.append(entry)
        prev = entry["hash"]
    return entries, tear


def read_chain(path):
    """Read a chained JSONL file's verified prefix."""
    return read_chain_status(path)[0]


def atomic_write(path, text):
    """Write a file atomically: staged, fsynced, renamed over."""
    path = pathlib.Path(path)
    staged = path.with_name(path.name + ".staged")
    with open(staged, "w") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(staged, path)
    dir_fh = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(dir_fh)
    finally:
        os.close(dir_fh)


def truncate_to_prefix(path, tear):
    """Truncate a chain file to its verified prefix at a tear.
    The repair writes atomically: staged, fsynced, renamed over."""
    path = pathlib.Path(path)
    lines = _lines(path)
    atomic_write(path, "".join(l + "\n" for l in lines[:tear]))


def verify_store(store):
    """Verify every chained file in a store; returns per-file counts.
    A tear stands under "tears" with its position and prefix count."""
    counts = {}
    tears = {}
    for name in CHAINED:
        path = pathlib.Path(store) / name
        if path.exists():
            entries, tear = read_chain_status(path)
            counts[name] = len(entries)
            if tear is not None:
                tears[name] = {"tear_at": tear, "prefix": len(entries)}
    if tears:
        counts["tears"] = tears
    return counts


class Writer:
    """The store's one writer: exclusive lock, ordered fold."""

    def __init__(self, store):
        self.store = pathlib.Path(store)
        self.store.mkdir(parents=True, exist_ok=True)
        self.lock = self.store / ".writer.lock"
        self._lock_fh = open(self.lock, "a+")
        try:
            fcntl.flock(self._lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit(f"writer lock held: {self.lock}")
        self.repairs = []
        self.prev = {}
        for name in CHAINED:
            path = self.store / name
            if path.exists():
                entries, tear = read_chain_status(path)
                if tear is not None:
                    truncate_to_prefix(path, tear)
                    self.repairs.append({
                        "kind": "repair", "file": name,
                        "tear_at": tear, "prefix": len(entries)})
                self.prev[name] = entries[-1]["hash"] if entries else ""
        for repair in self.repairs:
            self.append("dispatch.jsonl", repair)

    def append(self, name, node):
        h = node_hash(node)
        line = {"hash": h, "prev": self.prev.get(name, ""), "node": node}
        with open(self.store / name, "a") as fh:
            fh.write(canon(line) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        self.prev[name] = h
        return h

    def close(self):
        try:
            fcntl.flock(self._lock_fh, fcntl.LOCK_UN)
        finally:
            self._lock_fh.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False
