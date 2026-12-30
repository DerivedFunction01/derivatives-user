"""Generator-extension controls: the pattern family and its
census face."""
import pathlib
import tempfile

from classifier.tests.test_querytree import _entries, _nodes, _store

from classifier.querytree import dbingest


def test_pattern_fold_is_sentence_grained():
    import json as _json
    from classifier.querytree import cells as cells_mod
    from classifier.querytree import patterns as patterns_mod
    from classifier.querytree.db import Writer
    store = _store(tempfile.mkdtemp())
    anchor = {"form_id": "fx_anchor_t", "risk_class": "fx",
              "legs": [{"kind": "phrase",
                        "phrase": "foreign exchange"}],
              "era_branches": ["fas161"], "bound": True}
    with Writer(store) as writer:
        writer.append("nodes", anchor)
    widths = {3, 4, 5, 6, 8, 10, 16, 18, 20}
    form = patterns_mod.decompose(
        "we periodically enter into forward foreign exchange "
        "contracts", anchor, {"foreign"}, widths)
    assert form is not None
    form["era_branches"] = ["fas161"]
    form["parent"] = anchor["form_id"]
    with Writer(store) as writer:
        writer.append("candidates", form)
    body_a = ("we periodically enter into forward foreign "
              "exchange contracts today.")
    body_b = ("we periodically enter into forward positions. "
              "foreign exchange contracts are held today.")
    hits = pathlib.Path(tempfile.mkdtemp()) / "hits.jsonl"
    rows = [
        {"doc": "100_2010", "form_id": anchor["form_id"],
         "gold": "ACTIVE_YE", "body": body_a},
        {"doc": "101_2010", "form_id": None,
         "gold": "EXPLICIT_NONE", "body": body_b},
    ]
    hits.write_text("\n".join(_json.dumps(r) for r in rows))
    out = cells_mod.compute_cells(store, hits)
    face = out["faces"]["fx|fas161"]
    assert face["tp"] == 1 and face["claimed"] == 1
    assert face["fp_by_label"] == {}


def test_pattern_grains_evaluate_at_their_own_grain():
    from classifier.querytree import cells as cells_mod
    from classifier.querytree import patterns as patterns_mod
    widths = {3, 4, 5, 6, 8, 10, 16, 18, 20}
    node = {"form_id": "fx_t", "class": "fx",
            "legs": [{"kind": "phrase", "phrase": "foreign exchange"}]}
    spec = ("we periodically enter into forward foreign "
            "exchange contracts")
    sent = patterns_mod.decompose(spec, node, {"foreign"}, widths)
    doc = patterns_mod.decompose(spec, node, {"foreign"}, widths,
                                 grain="doc")
    para = patterns_mod.decompose(
        spec, node, {"foreign"}, widths, grain="paragraph",
        window_ends=("item 7a", "item 8"))
    a = "we periodically enter into forward foreign exchange " \
        "contracts today."
    r = "we periodically enter into forward positions. " \
        "foreign exchange contracts are held today."
    p = "item 7a risk factors. " + a + " item 8 statements."
    q = "item 7a risk factors. we periodically enter into " \
        "forward positions. item 8 statements. foreign " \
        "exchange contracts are held."
    assert cells_mod._pattern_claims(sent, a)
    assert not cells_mod._pattern_claims(sent, r)
    assert cells_mod._pattern_claims(doc, r)
    assert cells_mod._pattern_claims(para, p)
    assert not cells_mod._pattern_claims(para, q)
    assert not cells_mod._pattern_claims(para, a)


def test_pattern_paragraph_fold_claims_inside_the_window():
    import json as _json
    from classifier.querytree import cells as cells_mod
    from classifier.querytree import patterns as patterns_mod
    from classifier.querytree.db import Writer
    store = _store(tempfile.mkdtemp())
    anchor = {"form_id": "fx_anchor_t", "risk_class": "fx",
              "legs": [{"kind": "phrase",
                        "phrase": "foreign exchange"}],
              "era_branches": ["fas161"], "bound": True}
    with Writer(store) as writer:
        writer.append("nodes", anchor)
    widths = {3, 4, 5, 6, 8, 10, 16, 18, 20}
    form = patterns_mod.decompose(
        "we periodically enter into forward foreign exchange "
        "contracts", anchor, {"foreign"}, widths,
        grain="paragraph", window_ends=("item 7a", "item 8"))
    form["era_branches"] = ["fas161"]
    form["parent"] = anchor["form_id"]
    with Writer(store) as writer:
        writer.append("candidates", form)
    body_p = ("item 7a risk factors. we periodically enter "
              "into forward foreign exchange contracts today. "
              "item 8 statements.")
    body_q = ("item 7a risk factors. we periodically enter "
              "into forward positions. item 8 statements. "
              "foreign exchange contracts are held.")
    hits = pathlib.Path(tempfile.mkdtemp()) / "hits.jsonl"
    rows = [
        {"doc": "100_2010", "form_id": anchor["form_id"],
         "gold": "ACTIVE_YE", "body": body_p},
        {"doc": "101_2010", "form_id": None,
         "gold": "EXPLICIT_NONE", "body": body_q},
    ]
    hits.write_text("\n".join(_json.dumps(r) for r in rows))
    out = cells_mod.compute_cells(store, hits)
    face = out["faces"]["fx|fas161"]
    assert face["tp"] == 1 and face["claimed"] == 1
    assert face["fp_by_label"] == {}


if __name__ == "__main__":
    test_pattern_fold_is_sentence_grained()
    test_pattern_grains_evaluate_at_their_own_grain()
    test_pattern_paragraph_fold_claims_inside_the_window()
