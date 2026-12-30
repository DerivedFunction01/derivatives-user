"""The tree store: one writer, hash-chained append-only chains.
The store of record is one SQLite file (WAL, synchronous FULL);
a pre-form store of JSONL chain files imports at first open.
"""
import fcntl
import hashlib
import json
import os
import pathlib
import sqlite3

CHAINED = ("nodes.jsonl", "constructions.jsonl", "frontier.jsonl",
           "candidates.jsonl", "rounds.jsonl", "dispatch.jsonl",
           "screens.jsonl", "cells.jsonl")

BUDGET_KEYS = ("round_node_budget", "ceiling_budget", "pairs_budget",
               "filler_budget", "ceiling_beam", "ceiling_depth",
               "ceiling_alpha", "exploration_share",
               "repricing_tenure")
FLOAT_BUDGET_KEYS = ("ceiling_alpha", "exploration_share")

DB_NAME = "store.db"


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
    elif key in FLOAT_BUDGET_KEYS:
        config[key] = float(value)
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
        "ceiling_beam": config.get("ceiling_beam", 1),
        "ceiling_depth": config.get("ceiling_depth", 0),
        "ceiling_alpha": config.get("ceiling_alpha", 0),
        "exploration_share": float(config.get("exploration_share", 0)),
        "repricing_tenure": config.get("repricing_tenure"),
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
    """Read a chain file to its verified prefix; (entries, tear).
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


# The database form: one table of chained rows, one marker table.

def _q(words):
    """Assemble one SQL statement from its words."""
    return " ".join(words)


_SCHEMA = (
    _q(["CREATE", "TABLE", "IF", "NOT", "EXISTS",
        "entries(chain", "TEXT,", "seq", "INTEGER,",
        "prev", "TEXT,", "hash", "TEXT,", "node_key",
        "TEXT,", "payload", "TEXT,", "PRIMARY",
        "KEY(chain,", "seq))"]),
    _q(["CREATE", "INDEX", "IF", "NOT", "EXISTS",
        "entries_key", "ON", "entries(chain,", "node_key)"]),
    _q(["CREATE", "INDEX", "IF", "NOT", "EXISTS",
        "entries_hash", "ON", "entries(chain,", "hash)"]),
    _q(["CREATE", "TABLE", "IF", "NOT", "EXISTS",
        "import_markers(chain", "TEXT", "PRIMARY", "KEY,",
        "source_count", "INTEGER,", "tip", "TEXT)"]),
)


def _db_path(store):
    return pathlib.Path(store) / DB_NAME


def db_stands(store):
    """Whether the store's database form stands."""
    return _db_path(store).exists()


def _connect(store):
    """Open the store's database: WAL, synchronous FULL.
    Every open is read-write, so a hot journal rolls back
    before anything is served from the database."""
    conn = sqlite3.connect(str(_db_path(store)))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=FULL")
    for stmt in _SCHEMA:
        conn.execute(stmt)
    conn.commit()
    return conn


def _node_key(name, node):
    if name == "screens.jsonl":
        return node.get("candidate")
    if name == "cells.jsonl":
        return node.get("cell")
    return None


def _insert(conn, name, seq, prev, node):
    h = node_hash(node)
    conn.execute(
        "INSERT INTO entries VALUES (?,?,?,?,?,?)",
        (name, seq, prev, h, _node_key(name, node), canon(node)))
    return h


def _db_chain_status(conn, name):
    """A chain's verified prefix from the database, streamed.
    Returns (count, tip, tear) without holding the chain."""
    prev = ""
    count = 0
    tear = None
    rows = conn.execute(
        _q(["SELECT", "seq,", "prev,", "hash,", "payload",
            "FROM", "entries", "WHERE", "chain=?",
            "ORDER", "BY", "seq"]), (name,))
    for seq, e_prev, e_hash, payload in rows:
        node = json.loads(payload)
        if e_prev != prev or e_hash != node_hash(node):
            tear = seq
            break
        prev = e_hash
        count += 1
    return count, prev, tear


def _import_chain(conn, store, name, repairs):
    """Import one JSONL chain and its marker, one transaction.
    A torn chain imports its verified prefix; its repair is
    queued for the dispatch chain, imported before all others."""
    path = pathlib.Path(store) / name
    entries, tear = read_chain_status(path)
    prev = ""
    with conn:
        for seq, entry in enumerate(entries):
            got = _insert(conn, name, seq, prev, entry["node"])
            assert got == entry["hash"]
            prev = got
        conn.execute("INSERT INTO import_markers VALUES (?,?,?)",
                     (name, len(entries), prev))
    if tear is not None:
        repairs.append({"kind": "repair", "file": name,
                        "tear_at": tear, "prefix": len(entries)})
    return len(entries)


def ensure_db(store):
    """Form the database, importing any unmarked JSONL chains.
    First open completes any chain lacking its marker before
    anything is served; the import is the only migration act."""
    store = pathlib.Path(store)
    repairs = []
    if not db_stands(store) and not any(
            (store / name).exists() for name in CHAINED):
        return repairs
    conn = _connect(store)
    try:
        marked = {r[0] for r in conn.execute(
            "SELECT chain FROM import_markers")}
        order = ["dispatch.jsonl"] + [n for n in CHAINED
                                      if n != "dispatch.jsonl"]
        for name in order:
            if name not in marked and (store / name).exists():
                _import_chain(conn, store, name, repairs)
    finally:
        conn.close()
    return repairs


def _entries_from_db(store, name):
    conn = _connect(store)
    try:
        count, _tip, tear = _db_chain_status(conn, name)
        rows = conn.execute(
            _q(["SELECT", "prev,", "hash,", "payload",
                "FROM", "entries", "WHERE", "chain=?",
                "ORDER", "BY", "seq", "LIMIT", "?"]),
            (name, count))
        return [{"prev": p, "hash": h, "node": json.loads(pl)}
                for p, h, pl in rows]
    finally:
        conn.close()


def read_chain(path):
    """Read a chain's verified prefix, in whichever form stands.
    The database form serves when it stands; a chain file when
    it stands; an absent chain reads as empty."""
    path = pathlib.Path(path)
    if db_stands(path.parent):
        return _entries_from_db(path.parent, path.name)
    if path.exists():
        return read_chain_status(path)[0]
    return []


def iter_chain(store, name):
    """Stream a chain's verified entries, one row at a time."""
    store = pathlib.Path(store)
    if db_stands(store):
        conn = _connect(store)
        try:
            prev = ""
            rows = conn.execute(
                _q(["SELECT", "prev,", "hash,", "payload",
                    "FROM", "entries", "WHERE", "chain=?",
                    "ORDER", "BY", "seq"]), (name,))
            for e_prev, e_hash, payload in rows:
                node = json.loads(payload)
                if e_prev != prev or e_hash != node_hash(node):
                    break
                prev = e_hash
                yield {"prev": e_prev, "hash": e_hash, "node": node}
        finally:
            conn.close()
    elif (store / name).exists():
        yield from read_chain_status(store / name)[0]


def candidate_hashes(store):
    """The hashes of a store's candidate chain, as a set."""
    store = pathlib.Path(store)
    if db_stands(store):
        conn = _connect(store)
        try:
            return {r[0] for r in conn.execute(
                "SELECT hash FROM entries WHERE chain=?",
                ("candidates.jsonl",))}
        finally:
            conn.close()
    return {e["hash"] for e in read_chain(store / "candidates.jsonl")}


def unscreened_candidates(store):
    """Candidates lacking a screen artifact, (hash, node) pairs.
    In the database form an indexed anti-join, no chain read."""
    store = pathlib.Path(store)
    if db_stands(store):
        conn = _connect(store)
        try:
            rows = conn.execute(
                _q(["SELECT", "c.hash,", "c.payload",
                    "FROM", "entries", "c", "WHERE",
                    "c.chain=?", "AND", "c.hash", "NOT", "IN",
                    "(SELECT", "node_key", "FROM", "entries",
                    "WHERE", "chain=?", "AND", "node_key",
                    "IS", "NOT", "NULL)", "ORDER", "BY",
                    "c.seq"]),
                ("candidates.jsonl", "screens.jsonl"))
            return [(h, json.loads(pl)) for h, pl in rows]
        finally:
            conn.close()
    screened = {e["node"].get("candidate")
                for e in read_chain(store / "screens.jsonl")}
    return [(e["hash"], e["node"])
            for e in read_chain(store / "candidates.jsonl")
            if e["hash"] not in screened]


def latest_by_key(store, name):
    """The latest entry per node key in a chain, newest first.
    Streams newest to oldest, keeping the first entry per key."""
    out = {}
    store = pathlib.Path(store)
    if db_stands(store):
        conn = _connect(store)
        try:
            rows = conn.execute(
                _q(["SELECT", "prev,", "hash,", "node_key,",
                    "payload", "FROM", "entries", "WHERE",
                    "chain=?", "AND", "node_key", "IS", "NOT",
                    "NULL", "ORDER", "BY", "seq", "DESC"]),
                (name,))
            for e_prev, e_hash, key, payload in rows:
                if key not in out:
                    out[key] = {"prev": e_prev, "hash": e_hash,
                                "node": json.loads(payload)}
            return out
        finally:
            conn.close()
    for e in read_chain(store / name):
        key = _node_key(name, e["node"])
        if key is not None:
            out[key] = e
    return out


def verify_store(store):
    """Verify every chain in a store; returns per-chain counts.
    A tear stands under "tears" with its position and prefix.
    Verification streams: its memory is flat in the store's size."""
    store = pathlib.Path(store)
    counts = {}
    tears = {}
    if db_stands(store):
        conn = _connect(store)
        try:
            for name in CHAINED:
                count, _tip, tear = _db_chain_status(conn, name)
                counts[name] = count
                if tear is not None:
                    tears[name] = {"tear_at": tear, "prefix": count}
        finally:
            conn.close()
    else:
        for name in CHAINED:
            path = store / name
            if path.exists():
                entries, tear = read_chain_status(path)
                counts[name] = len(entries)
                if tear is not None:
                    tears[name] = {"tear_at": tear,
                                   "prefix": len(entries)}
    if tears:
        counts["tears"] = tears
    return counts


def export_store(store, out_dir):
    """Write the store's chains out as JSONL chain files.
    The export reproduces the file form byte for byte: canon
    lines in insertion order, from whichever form stands."""
    store = pathlib.Path(store)
    out_dir = pathlib.Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    counts = {}
    for name in CHAINED:
        entries = read_chain(store / name)
        if not entries and not db_stands(store) \
                and not (store / name).exists():
            continue
        text = "".join(canon(e) + "\n" for e in entries)
        atomic_write(out_dir / name, text)
        counts[name] = len(entries)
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
        self.repairs = ensure_db(self.store)
        self._conn = _connect(self.store) \
            if db_stands(self.store) else None
        self.prev = {}
        self._seq = {}
        if self._conn is not None:
            for name in CHAINED:
                count, tip, tear = _db_chain_status(self._conn, name)
                if tear is not None:
                    with self._conn:
                        self._conn.execute(
                            "DELETE FROM entries"
                            " WHERE chain=? AND seq>=?", (name, tear))
                    count, tip, _t = _db_chain_status(self._conn, name)
                    self.repairs.append({
                        "kind": "repair", "file": name,
                        "tear_at": tear, "prefix": count})
                self.prev[name] = tip
                self._seq[name] = count
        else:
            for name in CHAINED:
                path = self.store / name
                if path.exists():
                    entries, tear = read_chain_status(path)
                    if tear is not None:
                        truncate_to_prefix(path, tear)
                        self.repairs.append({
                            "kind": "repair", "file": name,
                            "tear_at": tear, "prefix": len(entries)})
                    self.prev[name] = entries[-1]["hash"] \
                        if entries else ""
        for repair in self.repairs:
            self.append("dispatch.jsonl", repair)

    def append(self, name, node):
        h = node_hash(node)
        if self._conn is not None:
            seq = self._seq.get(name, 0)
            with self._conn:
                got = _insert(self._conn, name, seq,
                              self.prev.get(name, ""), node)
            assert got == h
            self._seq[name] = seq + 1
        else:
            line = {"hash": h, "prev": self.prev.get(name, ""),
                    "node": node}
            with open(self.store / name, "a") as fh:
                fh.write(canon(line) + "\n")
                fh.flush()
                os.fsync(fh.fileno())
        self.prev[name] = h
        return h

    def close(self):
        try:
            if self._conn is not None:
                self._conn.close()
                self._conn = None
        finally:
            try:
                fcntl.flock(self._lock_fh, fcntl.LOCK_UN)
            finally:
                self._lock_fh.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False
