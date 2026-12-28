"""Fictional-fixture tests for the local_window negation scope:
the closed scope vocabulary at compile (classifier/formset.py)
and the window branch at evaluation (classifier/core.py)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from classifier.core import capture_firings
from classifier.formset import compile_form_set
from classifier.index_builder import build_filing_index
from classifier.leaves import LeafEvaluator

FORM_ID = "ir-probe-window"

# One sentence: the negation stands 16 tokens from the positive
# anchor — inside its sentence, outside the default window.
TEXT_FAR_IN_SENTENCE = (
    "Zephyr swap positions grew during the year and the desk "
    "reviewed each legacy book before the unwind review closed "
    "quietly."
)
# Two sentences: the negation stands 7 tokens from the positive
# anchor — outside its sentence, inside the default window.
TEXT_NEAR_ACROSS_SENTENCES = (
    "The zephyr swap book grew steadily this year. "
    "Unwind notices arrived later that same week."
)
# One sentence, the negation exactly 12 tokens from the anchor:
# the default window's edge — subtraction takes it.
TEXT_AT_THE_WINDOW = (
    "Zephyr swap positions grew during the year and the desk "
    "reviewed each unwind review closed quietly today."
)
# One sentence, the negation 13 tokens from the anchor: one past
# the default window's edge — the anchor survives.
TEXT_PAST_THE_WINDOW = (
    "Zephyr swap positions grew during the year and the desk "
    "reviewed each single unwind review closed quietly today."
)


def _record(scope=None, window=None):
    negation = {"legs": [{"token": "unwind"}]}
    if scope is not None:
        negation["scope"] = scope
    if window is not None:
        negation["window"] = window
    return {
        "id": FORM_ID,
        "class": "ir",
        "era_branches": ["pre133", "fas133", "fas161", "offsetting", "asu2017"],
        "state_claim": "ACTIVE_YE",
        "tags": [{"kind": "instrument", "value": "zephyr swap"}],
        "price": {},
        "status": "loose",
        "pattern": {
            "leaf": {
                "legs": [{"phrase": "zephyr swap"}],
                "or_series": [],
                "negations": [negation],
            }
        },
    }


def _index(text):
    return build_filing_index(
        "fictional_2016",
        "acc_fictional",
        [{"name": "primary", "role": "primary", "text": text}],
    )


def _fires(record, text):
    form_set = compile_form_set([record])
    capture = capture_firings(_index(text), form_set, "run_fictional")
    return bool(capture.matches_by_form[FORM_ID])


def _distance(text):
    evaluator = LeafEvaluator.from_record(_index(text), 2016)
    anchor = evaluator.phrase_positions(["zephyr", "swap"])[0]
    negation = evaluator.positions("unwind")[0]
    return abs(anchor - negation)


def test_local_window_fires_beyond_the_window_inside_the_sentence():
    assert _distance(TEXT_FAR_IN_SENTENCE) == 16
    assert _fires(_record(scope="local_window"), TEXT_FAR_IN_SENTENCE)
    # The sentence-scope twin subtracts the anchor's sentence
    # entire: the same filing, the same negation, no firing.
    assert not _fires(_record(scope="sentence"), TEXT_FAR_IN_SENTENCE)


def test_local_window_subtracts_across_sentences_inside_the_window():
    assert _distance(TEXT_NEAR_ACROSS_SENTENCES) == 7
    assert not _fires(_record(scope="local_window"), TEXT_NEAR_ACROSS_SENTENCES)
    # The sentence-scope twin spares the anchor: the negation
    # stands in another sentence.
    assert _fires(_record(scope="sentence"), TEXT_NEAR_ACROSS_SENTENCES)


def test_the_default_window_edges_at_twelve_tokens():
    assert _distance(TEXT_AT_THE_WINDOW) == 12
    assert not _fires(_record(scope="local_window"), TEXT_AT_THE_WINDOW)
    assert _distance(TEXT_PAST_THE_WINDOW) == 13
    assert _fires(_record(scope="local_window"), TEXT_PAST_THE_WINDOW)


def test_the_declared_window_is_the_one_read():
    # Seven tokens of distance: subtracted under the default
    # window of 12, surviving under a declared window of 4.
    assert not _fires(_record(scope="local_window"), TEXT_NEAR_ACROSS_SENTENCES)
    assert _fires(
        _record(scope="local_window", window=4), TEXT_NEAR_ACROSS_SENTENCES
    )
    binding = compile_form_set([_record(scope="local_window")]).forms[0].binding
    assert binding.negations[0].window == 12
    binding = compile_form_set(
        [_record(scope="local_window", window=4)]
    ).forms[0].binding
    assert binding.negations[0].window == 4


def test_the_window_stands_in_the_artifact_only_for_local_window():
    local = compile_form_set([_record(scope="local_window", window=4)])
    neg_form = local.artifact["forms"][0]["binding"]["negations"][0]
    assert neg_form["scope"] == "local_window"
    assert neg_form["window"] == 4
    sentence = compile_form_set([_record(scope="sentence")])
    neg_form = sentence.artifact["forms"][0]["binding"]["negations"][0]
    assert "window" not in neg_form
    assert local.version != sentence.version


def _compile_error(record):
    try:
        compile_form_set([record])
    except ValueError as exc:
        return str(exc)
    raise AssertionError("the record compiled without error")


def test_an_unknown_scope_fails_compilation_naming_the_record():
    # bare_plus_carveout, the fork taxonomy's anchor-strategy
    # value, names no scope here and must fail by name.
    for scope in ("bare_plus_carveout", "paragraph"):
        message = _compile_error(_record(scope=scope))
        assert FORM_ID in message
        assert scope in message


def test_a_window_where_no_branch_reads_one_fails_compilation():
    message = _compile_error(_record(scope="sentence", window=5))
    assert FORM_ID in message
    message = _compile_error(_record(scope="section", window=5))
    assert FORM_ID in message


def test_a_window_that_is_not_a_positive_integer_fails_compilation():
    for window in (0, -3, "wide", 2.5, True):
        message = _compile_error(_record(scope="local_window", window=window))
        assert FORM_ID in message
