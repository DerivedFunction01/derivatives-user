"""Unit tests for forward-only proof-of-work ledger checks (GAP-001..GAP-004)."""

from __future__ import annotations

from classifier.rounds_ledger import prices_sha256, validate_proof_of_work


def _sample_prices(tp: int = 10, fp: int = 2, fn: int = 3, oos_tp: int = 2, oos_fp: int = 1, oos_fn: int = 1) -> dict:
    return {
        "ir": {
            "asu2017": {
                "dev": {"tp": tp, "fp": fp, "fn": fn, "precision": 0.8, "recall": 0.7},
                "oos": {"tp": oos_tp, "fp": oos_fp, "fn": oos_fn, "precision": 0.67, "recall": 0.67},
            }
        }
    }


def test_gap001_rejects_undeclared_duplicate_prices() -> None:
    prices = _sample_prices()
    h = prices_sha256(prices)
    entry = {
        "round_id": "r87",
        "run_id": "r87-fresh-run",
        "parent_commit": "a9e2daa5ef02d35459178c1a3da8ca942f965e3e",
        "frame": {"run_id": "r87-fresh-run", "n_filings": 8293},
        "prices": prices,
    }
    probs = validate_proof_of_work(entry, {h: "r85"}, {"r85-run": "r85"}, {"r85"})
    assert any("GAP-001" in p for p in probs), probs


def test_gap001_accepts_declared_carried_from() -> None:
    prices = _sample_prices()
    h = prices_sha256(prices)
    entry = {
        "round_id": "r87",
        "run_id": "r87-fresh-run",
        "parent_commit": "a9e2daa5ef02d35459178c1a3da8ca942f965e3e",
        "carried_from": "r85",
        "frame": {"run_id": "r87-fresh-run", "n_filings": 8293},
        "prices": prices,
    }
    probs = validate_proof_of_work(entry, {h: "r85"}, {"r85-run": "r85"}, {"r85"})
    assert probs == [], probs


def test_gap002_rejects_zero_fn_placeholder_at_scale() -> None:
    prices = _sample_prices(tp=4895, fp=2464, fn=0, oos_tp=10, oos_fp=5, oos_fn=0)
    entry = {
        "round_id": "r87",
        "run_id": "r87-zero-fn",
        "parent_commit": "a9e2daa5ef02d35459178c1a3da8ca942f965e3e",
        "frame": {"run_id": "r87-zero-fn", "n_filings": 8293},
        "prices": prices,
    }
    probs = validate_proof_of_work(entry, {}, {}, set())
    assert any("GAP-002" in p for p in probs), probs


def test_gap003_rejects_empty_oos_split() -> None:
    prices = _sample_prices(oos_tp=0, oos_fp=0, oos_fn=0)
    entry = {
        "round_id": "r87",
        "run_id": "r87-empty-oos",
        "parent_commit": "a9e2daa5ef02d35459178c1a3da8ca942f965e3e",
        "frame": {"run_id": "r87-empty-oos", "n_filings": 8293},
        "prices": prices,
    }
    probs = validate_proof_of_work(entry, {}, {}, set())
    assert any("GAP-003" in p for p in probs), probs


def test_gap004_rejects_duplicate_run_id_and_short_parent() -> None:
    prices = _sample_prices()
    entry = {
        "round_id": "r87",
        "run_id": "r86-dup",
        "parent_commit": "",
        "frame": {"run_id": "r86-dup", "n_filings": 8293},
        "prices": prices,
    }
    probs = validate_proof_of_work(entry, {}, {"r86-dup": "r86"}, {"r86"})
    assert any("GAP-004" in p and "parent_commit" in p for p in probs), probs
    assert any("GAP-004" in p and "duplicate run_id" in p for p in probs), probs


def test_historical_rounds_before_r87_exempt() -> None:
    prices = _sample_prices(oos_tp=0, oos_fp=0, oos_fn=0)
    entry = {
        "round_id": "r84",
        "run_id": "r83-dup",
        "parent_commit": "",
        "frame": {"run_id": "r83-dup", "n_filings": 8293},
        "prices": prices,
    }
    probs = validate_proof_of_work(entry, {}, {"r83-dup": "r83"}, {"r83"})
    assert probs == [], probs


def test_gap001_accepts_origin_carry_aliases() -> None:
    prices = _sample_prices()
    h = prices_sha256(prices)
    for alias in ("carried_metrics_from", "carried_prices_from"):
        entry = {
            "round_id": "r88",
            "run_id": f"r88-alias-{alias}",
            "parent_commit": "fd9699ac69074c3c2d556f1e1dc9c451ad949d65",
            alias: "r85",
            "frame": {"run_id": f"r88-alias-{alias}", "n_filings": 8293},
            "prices": prices,
        }
        probs = validate_proof_of_work(entry, {h: "r85"}, {"r85-run": "r85"}, {"r85"})
        assert probs == [], (alias, probs)
