"""Fictional-fixture tests for the optimization tools: the
clusterer groups by class and signature, the tuner picks at
the bar, the sweep splits frontier from dominated."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from classifier.tools.fp_cluster import cluster
from classifier.tools.pareto_sweep import sweep
from classifier.tools.width_tune import tune


def test_fp_cluster_groups_shared_boilerplate_sentences():
    instances = [
        {"form": "fx-fictional-1", "doc": "fictional_2010",
         "sentence": "From time to time the Company will enter "
                     "into forward exchange contracts."},
        {"form": "fx-fictional-2", "doc": "fictional_2011",
         "sentence": "The Company may enter into derivative "
                     "contracts under this policy."},
        {"form": "ir-fictional-3", "doc": "fictional_2012",
         "sentence": "Open market purchases settled in the quarter."},
    ]
    artifact = cluster(instances)
    assert artifact["instances"] == 3
    assert len(artifact["clusters"]) == 3
    tagged = [
        c for c in artifact["clusters"] if c["boilerplate_classes"]
    ]
    assert tagged and "policy_may_use" in tagged[0]["boilerplate_classes"]


def test_fp_cluster_reads_the_firings_actual_carriers():
    from classifier.core import Match

    doc_text = ("Open market purchases settled in the quarter. "
                "The Company may enter into derivative contracts "
                "under this policy.")
    span_start = doc_text.index("The Company may")
    instances = [
        # the evidence-dict shape: sentence_text, form_id, document
        {"form_id": "fx-fictional-1", "document": "fictional_2010",
         "sentence_text": "From time to time the Company will enter "
                          "into forward exchange contracts."},
        # a Match object, as capture_firings returns it
        Match(form_id="fx-fictional-2", cls="fx",
              state_claim="ACTIVE_YE", tags=(),
              document="fictional_2011", section_key="s",
              sentence_start=0, sentence_end=41,
              sentence_text="Open market purchases settled in "
                            "the quarter."),
        # a span-carried instance: offsets over the source document
        {"form_id": "ir-fictional-3", "document": "fictional_2012",
         "sentence_start": span_start, "sentence_end": len(doc_text),
         "text": doc_text},
    ]
    artifact = cluster(instances)
    assert artifact["instances"] == 3
    assert len(artifact["clusters"]) == 3
    assert all(c["signature"] for c in artifact["clusters"])
    tagged = [c for c in artifact["clusters"]
              if "policy_may_use" in c["boilerplate_classes"]]
    assert len(tagged) == 2
    forms = {f for c in artifact["clusters"] for f in c["forms"]}
    assert forms == {"fx-fictional-1", "fx-fictional-2",
                     "ir-fictional-3"}


def test_width_tune_picks_clearing_width_of_highest_f1():
    rows = [
        {"form": "fictional", "width": 3, "tp": 8, "fp": 4, "fn": 2},
        {"form": "fictional", "width": 6, "tp": 9, "fp": 1, "fn": 1},
        {"form": "fictional", "width": 9, "tp": 9, "fp": 3, "fn": 1},
    ]
    result = tune(rows, bar=0.9)["forms"]["fictional"]
    assert result["pick"] == 6
    assert result["pick_clears_bar"] is True
    assert len(result["sweep"]) == 3


def test_width_tune_flags_below_bar_when_none_clears():
    rows = [
        {"form": "fictional", "width": 3, "tp": 5, "fp": 5, "fn": 0},
        {"form": "fictional", "width": 6, "tp": 6, "fp": 4, "fn": 0},
    ]
    result = tune(rows, bar=0.9)["forms"]["fictional"]
    assert result["pick_clears_bar"] is False
    assert result["pick"] == 6


def test_pareto_sweep_splits_frontier_from_dominated():
    rows = [
        {"id": "wide", "tp": 90, "fp": 10, "fn": 30},
        {"id": "tight", "tp": 60, "fp": 2, "fn": 60},
        {"id": "weak", "tp": 50, "fp": 20, "fn": 70},
    ]
    artifact = sweep(rows)
    frontier_ids = {e["id"] for e in artifact["frontier"]}
    assert frontier_ids == {"wide", "tight"}
    assert artifact["dominated"][0]["id"] == "weak"
    assert artifact["dominated"][0]["dominated_by"] in frontier_ids
