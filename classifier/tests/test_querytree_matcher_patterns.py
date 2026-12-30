"""Parity controls for the querytree Step 3 patterns lane.

Expected values in this file were recorded from the pre-cure
implementation at the core tip
1ca7c32d4850690e7fb0a0e22bd0925fb330d665, before the matcher
cure landed in patterns.decompose, patterns._bracketing_ends,
and the paragraph branch of cells._pattern_claims. Fixtures
are fictional and minimal: each is the smallest case that
decides the behavior its test names.
"""
import pathlib
import tempfile

from classifier.querytree import cells as cells_mod
from classifier.querytree import patterns as patterns_mod

WIDTHS = {3, 4, 5, 6, 8, 10, 16, 18, 20}
NODE = {"form_id": "fx_t", "class": "fx",
        "legs": [{"kind": "phrase", "phrase": "velvet harbor"}]}

FULL_FORM = {'bound': False,
 'class': 'fx',
 'delta': 'pattern',
 'form_id': 'fx_t:pattern:3d74a9f252',
 'granularity': 'sentence',
 'legs': [{'kind': 'token', 'token': 'periodically'},
          {'kind': 'phrase', 'phrase': 'enter into'},
          {'kind': 'phrase', 'phrase': 'velvet harbor contracts'}],
 'measured_widths': [0, 1],
 'negations': [],
 'parent': 'fx_t',
 'pattern': {'slots': [{'slot': 'modality', 'text': 'periodically'},
                       {'slot': 'verb', 'text': 'enter into'},
                       {'slot': 'core',
                        'text': 'velvet harbor contracts'}]},
 'pattern_widths': [3, 3]}

MODALITY_ABSENT_FORM = {'bound': False,
 'class': 'fx',
 'delta': 'pattern',
 'form_id': 'fx_t:pattern:24c48dd4ef',
 'granularity': 'sentence',
 'legs': [{'kind': 'phrase', 'phrase': 'enter into'},
          {'kind': 'phrase', 'phrase': 'velvet harbor contracts'}],
 'measured_widths': [1],
 'negations': [],
 'parent': 'fx_t',
 'pattern': {'slots': [{'slot': 'verb', 'text': 'enter into'},
                       {'slot': 'core',
                        'text': 'velvet harbor contracts'}]},
 'pattern_widths': [3]}

RIGHTMOST_FORM = {'bound': False,
 'class': 'fx',
 'delta': 'pattern',
 'form_id': 'fx_t:pattern:95eb946cc3',
 'granularity': 'sentence',
 'legs': [{'kind': 'phrase', 'phrase': 'use'},
          {'kind': 'phrase', 'phrase': 'velvet harbor contracts'}],
 'measured_widths': [0],
 'negations': [],
 'parent': 'fx_t',
 'pattern': {'slots': [{'slot': 'verb', 'text': 'use'},
                       {'slot': 'core',
                        'text': 'velvet harbor contracts'}]},
 'pattern_widths': [3]}

PRIORITY_FORM = {'bound': False,
 'class': 'fx',
 'delta': 'pattern',
 'form_id': 'fx_t:pattern:c15edd653f',
 'granularity': 'sentence',
 'legs': [{'kind': 'token', 'token': 'periodically'},
          {'kind': 'phrase', 'phrase': 'enter into'},
          {'kind': 'phrase', 'phrase': 'velvet harbor contracts'}],
 'measured_widths': [0, 0],
 'negations': [],
 'parent': 'fx_t',
 'pattern': {'slots': [{'slot': 'modality', 'text': 'periodically'},
                       {'slot': 'verb', 'text': 'enter into'},
                       {'slot': 'core',
                        'text': 'velvet harbor contracts'}]},
 'pattern_widths': [3, 3]}

PREFIX_SUFFIX_FORM = {'bound': False,
 'class': 'fx',
 'delta': 'pattern',
 'form_id': 'fx_t:pattern:20e711236d',
 'granularity': 'sentence',
 'legs': [{'kind': 'token', 'token': 'may'},
          {'kind': 'phrase', 'phrase': 'use'},
          {'kind': 'phrase',
           'phrase': 'sparkle velvet harbor contracts'}],
 'measured_widths': [0, 0],
 'negations': [],
 'parent': 'fx_t',
 'pattern': {'slots': [{'slot': 'modality', 'text': 'may'},
                       {'slot': 'verb', 'text': 'use'},
                       {'slot': 'core',
                        'text': 'sparkle velvet harbor contracts'}]},
 'pattern_widths': [3, 3]}

SENT_FORM = {'bound': False,
 'class': 'fx',
 'delta': 'pattern',
 'form_id': 'fx_t:pattern:3d74a9f252',
 'granularity': 'sentence',
 'legs': [{'kind': 'token', 'token': 'periodically'},
          {'kind': 'phrase', 'phrase': 'enter into'},
          {'kind': 'phrase', 'phrase': 'velvet harbor contracts'}],
 'measured_widths': [0, 1],
 'negations': [],
 'parent': 'fx_t',
 'pattern': {'slots': [{'slot': 'modality', 'text': 'periodically'},
                       {'slot': 'verb', 'text': 'enter into'},
                       {'slot': 'core',
                        'text': 'velvet harbor contracts'}]},
 'pattern_widths': [3, 3]}

PARA_FORM = {'bound': False,
 'class': 'fx',
 'delta': 'pattern',
 'form_id': 'fx_t:pattern:ae367d6618',
 'granularity': 'paragraph',
 'legs': [{'kind': 'token', 'token': 'periodically'},
          {'kind': 'phrase', 'phrase': 'enter into'},
          {'kind': 'phrase', 'phrase': 'velvet harbor contracts'}],
 'measured_widths': [0, 1],
 'negations': [],
 'parent': 'fx_t',
 'pattern': {'slots': [{'slot': 'modality', 'text': 'periodically'},
                       {'slot': 'verb', 'text': 'enter into'},
                       {'slot': 'core',
                        'text': 'velvet harbor contracts'}]},
 'pattern_widths': [3, 3],
 'window_ends': ['item 7a', 'item 8']}

def test_decompose_full_form_dict():
    # Modality, verb, and core in order, with the suffix token
    # folded into the core span: the whole form dict is pinned.
    form = patterns_mod.decompose(
        "we periodically enter into forward velvet harbor "
        "contracts", NODE, {"foreign"}, WIDTHS)
    assert form == FULL_FORM


def test_decompose_verb_absent_is_none():
    # No slot verb occurs in the window before the core.
    assert patterns_mod.decompose(
        "we periodically hold velvet harbor contracts",
        NODE, set(), WIDTHS) is None


def test_decompose_modality_absent_form_has_no_modality_leg():
    form = patterns_mod.decompose(
        "we enter into forward velvet harbor contracts",
        NODE, set(), WIDTHS)
    assert form == MODALITY_ABSENT_FORM


def test_decompose_takes_the_rightmost_verb_occurrence():
    # The verb phrase occurs twice in range; the rightmost
    # start wins, so the verb-to-core gap measures zero.
    form = patterns_mod.decompose(
        "we use and use velvet harbor contracts",
        NODE, set(), WIDTHS)
    assert form == RIGHTMOST_FORM


def test_decompose_longer_verb_phrase_beats_shorter():
    # Both "enter into" and "enter" occur at the same start;
    # the longer phrase wins the verb slot.
    form = patterns_mod.decompose(
        "we periodically enter into velvet harbor contracts",
        NODE, set(), WIDTHS)
    assert form == PRIORITY_FORM


def test_decompose_width_snap_failure_is_none():
    # The verb-to-core gap exceeds every offered width.
    assert patterns_mod.decompose(
        "we enter into one two three four five velvet "
        "harbor contracts", NODE, set(), {3}) is None


def test_decompose_prefix_and_suffix_fold_into_core():
    # The prefix token before the core and the suffix token
    # after it both fold into the core span text.
    form = patterns_mod.decompose(
        "we may use sparkle velvet harbor contracts",
        NODE, {"sparkle"}, WIDTHS)
    assert form == PREFIX_SUFFIX_FORM


def test_paragraph_window_fires():
    body = ("item 7a risk factors. we periodically enter into "
            "forward velvet harbor contracts today. "
            "item 8 statements.")
    assert cells_mod._pattern_claims(PARA_FORM, body) is True


def test_paragraph_no_end_marker_is_false():
    body = ("item 7a risk factors. we periodically enter into "
            "forward velvet harbor contracts today.")
    assert cells_mod._pattern_claims(PARA_FORM, body) is False


def test_paragraph_later_window_fires_after_first_fails():
    # The first window fails the ordered test; the search
    # continues after that window's end marker and the second
    # window fires.
    body = ("item 7a filler words here item 8 middle. "
            "item 7a we periodically enter into forward velvet "
            "harbor contracts today item 8 end.")
    assert cells_mod._pattern_claims(PARA_FORM, body) is True


def test_paragraph_no_start_marker_is_false():
    body = ("we periodically enter into forward velvet harbor "
            "contracts today. item 8 statements.")
    assert cells_mod._pattern_claims(PARA_FORM, body) is False


def test_sentence_grain_two_sentence_bodies():
    # Sentence grain evaluates each sentence alone: legs
    # split across two sentences do not claim; a complete
    # second sentence does.
    split = ("we periodically enter into forward positions. "
             "velvet harbor contracts are held today.")
    whole = ("filler sentence here. we periodically enter "
             "into forward velvet harbor contracts today.")
    assert cells_mod._pattern_claims(SENT_FORM, split) is False
    assert cells_mod._pattern_claims(SENT_FORM, whole) is True


def test_bracketing_ends_marker_pair_found():
    body = ("item 7a risk factors. we hold velvet harbor "
            "contracts today. item 8 statements.")
    span = (body.index("we hold"), body.index("today.") + 5)
    assert patterns_mod._bracketing_ends(body, span) == \
        ("item 7a", "item 8")


def test_bracketing_ends_no_pair_is_none():
    assert patterns_mod._bracketing_ends(
        "no markers in this body at all", (0, 10)) is None


def test_bracketing_ends_span_at_body_start():
    # A span starting at the body head still brackets on the
    # marker pair that opens the body.
    body = "item 7a opening words item 8 closing words"
    assert patterns_mod._bracketing_ends(body, (0, 21)) == \
        ("item 7a", "item 8")


def test_bracketing_ends_later_pair_and_pair_fallback():
    body = "item 1a first part item 1b second part"
    assert patterns_mod._bracketing_ends(body, (10, 19)) == \
        ("item 1a", "item 1b")
    # The first pair's end marker is absent; a later pair
    # whose markers bracket the span decides instead.
    body = "item 7a alpha item 1a beta item 1b gamma"
    assert patterns_mod._bracketing_ends(body, (18, 22)) == \
        ("item 1a", "item 1b")


def test_bracketing_ends_span_inside_markers():
    body = ("item 7a risk factors. we hold velvet harbor "
            "contracts today. item 8 statements.")
    # A span beginning inside the start marker still counts
    # that marker as bracketing.
    assert patterns_mod._bracketing_ends(body, (2, 30)) == \
        ("item 7a", "item 8")
    # A span ending inside the end marker does not count
    # that marker: its first counted occurrence must start
    # at or after the span end.
    span = (22, body.index("item 8") + 5)
    assert patterns_mod._bracketing_ends(body, span) is None


CANDIDATE_SUMMARY = [('fx-gen2-6m-t10-anchor-pair:pattern:d114e08a33',
  'sentence',
  1,
  ('periodically', 'enter into', 'forward')),
 ('fx-gen2-6m-t10-anchor-pair:pattern:ee648ee40e',
  'doc',
  1,
  ('periodically', 'enter into', 'forward')),
 ('fx-gen2-6m-t11-parent-on-behalf:pattern:d114e08a33',
  'sentence',
  1,
  ('periodically', 'enter into', 'forward')),
 ('fx-gen2-6m-t11-parent-on-behalf:pattern:ee648ee40e',
  'doc',
  1,
  ('periodically', 'enter into', 'forward')),
 ('fx-gen2-6m-t15-acquisition-forward:pattern:d114e08a33',
  'sentence',
  1,
  ('periodically', 'enter into', 'forward')),
 ('fx-gen2-6m-t15-acquisition-forward:pattern:ee648ee40e',
  'doc',
  1,
  ('periodically', 'enter into', 'forward')),
 ('fx-gen2-6m-t9-leg-schedule:pattern:9288508c17',
  'doc',
  1,
  ('periodically', 'enter into', 'foreign')),
 ('fx-gen2-6m-t9-leg-schedule:pattern:bb5d20eb52',
  'sentence',
  1,
  ('periodically', 'enter into', 'foreign')),
 ('fx-gen2-f10-conjunction-split:pattern:4ae3f56e8a',
  'doc',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-gen2-f10-conjunction-split:pattern:a1e2977468',
  'sentence',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-gen2-f19-futures-stance:pattern:4ae3f56e8a',
  'doc',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-gen2-f19-futures-stance:pattern:a1e2977468',
  'sentence',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-gen2-f22-ex13-delegation:pattern:4ae3f56e8a',
  'doc',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-gen2-f22-ex13-delegation:pattern:a1e2977468',
  'sentence',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-gen2-f24-boilerplate:pattern:4ae3f56e8a',
  'doc',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-gen2-f24-boilerplate:pattern:a1e2977468',
  'sentence',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-gen2-f25-table-set:pattern:9288508c17',
  'doc',
  1,
  ('periodically', 'enter into', 'foreign')),
 ('fx-gen2-f25-table-set:pattern:bb5d20eb52',
  'sentence',
  1,
  ('periodically', 'enter into', 'foreign')),
 ('fx-gen2-f28-standards-adoption:pattern:4ae3f56e8a',
  'doc',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-gen2-f28-standards-adoption:pattern:a1e2977468',
  'sentence',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-gen2-f3-dedesignated:pattern:d114e08a33',
  'sentence',
  1,
  ('periodically', 'enter into', 'forward')),
 ('fx-gen2-f3-dedesignated:pattern:ee648ee40e',
  'doc',
  1,
  ('periodically', 'enter into', 'forward')),
 ('fx-gen2-f9-near-pairs:pattern:4ae3f56e8a',
  'doc',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-gen2-f9-near-pairs:pattern:a1e2977468',
  'sentence',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-prose-a7-instrument-menu:pattern:9288508c17',
  'doc',
  1,
  ('periodically', 'enter into', 'foreign')),
 ('fx-prose-a7-instrument-menu:pattern:bb5d20eb52',
  'sentence',
  1,
  ('periodically', 'enter into', 'foreign')),
 ('fx-prose-c4-permission:pattern:4ae3f56e8a',
  'doc',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-prose-c4-permission:pattern:a1e2977468',
  'sentence',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-prose-c5-programme-without-use:pattern:4ae3f56e8a',
  'doc',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-prose-c5-programme-without-use:pattern:a1e2977468',
  'sentence',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-prose-c6-potential-only:pattern:4ae3f56e8a',
  'doc',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-prose-c6-potential-only:pattern:a1e2977468',
  'sentence',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-prose-c7-hypothetical-routine:pattern:4ae3f56e8a',
  'doc',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-prose-c7-hypothetical-routine:pattern:a1e2977468',
  'sentence',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-prose-c8-policy-mechanics-false-friend:pattern:4ae3f56e8a',
  'doc',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-prose-c8-policy-mechanics-false-friend:pattern:a1e2977468',
  'sentence',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-prose-d1-policy-mitigation-risk-management:pattern:4ae3f56e8a',
  'doc',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('fx-prose-d1-policy-mitigation-risk-management:pattern:a1e2977468',
  'sentence',
  1,
  ('periodically', 'enter into', 'foreign currency contracts')),
 ('ir-gen2-6m-forward-starting:pattern:d114e08a33',
  'sentence',
  1,
  ('periodically', 'enter into', 'forward')),
 ('ir-gen2-6m-forward-starting:pattern:ee648ee40e',
  'doc',
  1,
  ('periodically', 'enter into', 'forward')),
 ('ir-gen2-f22-ex13:pattern:d114e08a33',
  'sentence',
  1,
  ('periodically', 'enter into', 'forward')),
 ('ir-gen2-f22-ex13:pattern:ee648ee40e',
  'doc',
  1,
  ('periodically', 'enter into', 'forward'))]

def test_pattern_candidates_over_fixture_store():
    # Candidates-level parity rides on the recorded summary:
    # each form id hashes its legs, widths, grain, and ends,
    # so the id list pins the decomposed content per bound
    # node over the staged window.
    from classifier.tests.test_querytree import _store
    from classifier.querytree import dbingest
    from classifier.querytree import expand as expand_mod
    with tempfile.TemporaryDirectory() as td:
        store = _store(pathlib.Path(td))
        body = ("we periodically enter into forward foreign "
                "currency contracts to hedge exposures.")
        dbingest.stage_hit_cache(store, [
            {"body": body, "filing_key": "1_2010",
             "span": [0, len(body)], "boundary_form": "window"}])
        expand_mod._STATIC_CACHE.clear()
        forms = patterns_mod.pattern_candidates(store)
    summary = [
        (f["form_id"], f["granularity"], f["specimens"],
         tuple(s["text"] for s in f["pattern"]["slots"]))
        for f in forms]
    assert summary == CANDIDATE_SUMMARY
