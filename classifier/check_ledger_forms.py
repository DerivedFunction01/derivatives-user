"""Core-decisions, ledger-schema, census-parity, and form-usage checks extracted from classifier/check.py."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parent


def check_core_fixture_decisions() -> list[str]:
    """Step 5: the classifier core over fictional fixture filings
    of known content — a use statement deciding ACTIVE_YE with its
    span, an affirmative non-use statement deciding EXPLICIT_NONE
    on a priced form, silence over a class deciding NON_MENTION
    index-certified, a mention without a state claim standing
    UNSPLIT_MENTION, a defined-term mention not carried as a bare
    term — with control agreement priced over the fixture control
    set, and the standing form set compiling beside the fixtures."""
    from classifier.check import FIXTURE_F1_PRIMARY, FIXTURE_F2_PRIMARY, FIXTURE_F3_PRIMARY, FIXTURE_FORMS

    problems = []
    root = str(HOME.parent)
    if root not in sys.path:
        sys.path.insert(0, root)
    import json
    import tempfile

    from classifier.core import classify_filing, price_controls
    from classifier.formset import load_form_set
    from classifier.index_builder import build_filing_index

    run_id = "fixture-core-check"
    with tempfile.TemporaryDirectory() as tmp:
        forms_dir = Path(tmp) / "forms"
        forms_dir.mkdir()
        for form in FIXTURE_FORMS:
            (forms_dir / f"{form['id']}.json").write_text(
                json.dumps(form), encoding="utf-8"
            )
        form_set = load_form_set(forms_dir)

        def decide(key, accession, text):
            rec = build_filing_index(
                key, accession, [{"role": "primary", "name": "p.txt", "text": text}]
            )
            return {
                d["class"]: d for d in classify_filing(rec, form_set, run_id)
            }

        f1 = decide("10000102_2021", "1000010221000010", FIXTURE_F1_PRIMARY)
        f2 = decide("10000116_2019", "1000011619000011", FIXTURE_F2_PRIMARY)
        f3 = decide("10000120_2010", "1000012019000012", FIXTURE_F3_PRIMARY)

        if set(f1) != {"ir", "fx", "cp", "cr", "eq"}:
            problems.append("the fixture filing's decisions are not its five cells")
        ir = f1["ir"]
        if ir["state"] != "ACTIVE_YE" or ir["basis"] != "pattern-priced":
            problems.append("the use statement does not decide ACTIVE_YE")
        elif not any(
            e["form_id"] == "fixture-ir-use-swaps"
            and "interest rate swap" in e["sentence_text"]
            and e["section_key"]
            for e in ir["evidence"]
        ):
            problems.append("the ACTIVE_YE decision does not carry its span")
        fx = f1["fx"]
        if fx["state"] != "EXPLICIT_NONE":
            problems.append("the non-use statement does not decide EXPLICIT_NONE")
        elif not any(
            e["form_id"] == "fixture-fx-nonuse-forwards" for e in fx["evidence"]
        ):
            problems.append("the EXPLICIT_NONE decision cites no priced form")
        cr = f1["cr"]
        if cr["state"] != "NON_MENTION" or cr["basis"] != "index-certified":
            problems.append("silence over a class does not certify NON_MENTION")
        elif cr["evidence"] != {"lexicon": form_set.lexicon_identity("cr")}:
            problems.append("the absence does not cite its lexicon identity")
        if f1["cp"]["state"] != "UNSPLIT_MENTION" or f1["eq"]["state"] != (
            "UNSPLIT_MENTION"
        ):
            problems.append("a bare-term mention does not stand UNSPLIT_MENTION")
        if f2["ir"]["state"] != "UNSPLIT_MENTION":
            problems.append("the defined-term mention does not stand as a mention")
        for cls in ("fx", "cp", "cr", "eq"):
            if f2[cls]["state"] != "NON_MENTION":
                problems.append(
                    f"the defined term is carried as a bare term into {cls}"
                )
        gen = f2.get("gen")
        if gen is None or gen["state"] != "EXPLICIT_NONE":
            problems.append("the general statement does not land on the gen record")
        if f3["cp"]["state"] != "UNSPLIT_MENTION":
            problems.append("a mention without a state claim does not stand")
        if not any(
            e["form_id"] for e in f3["cp"]["evidence"]
        ):
            problems.append("the mention decision carries no citing form")
        if f3["cr"]["state"] != "NON_MENTION":
            problems.append("the silent class in the mention filing is not certified")
        for decisions in (f1, f2, f3):
            for d in decisions.values():
                if d["resolver"] != {
                    "run_id": run_id,
                    "form_set_version": form_set.version,
                }:
                    problems.append("a decision does not cite its resolver")
        controls = {
            ("10000102_2021", "ir"): "ACTIVE_YE",
            ("10000102_2021", "fx"): "EXPLICIT_NONE",
            ("10000102_2021", "cr"): "NON_MENTION",
            ("10000120_2010", "cp"): "UNSPLIT_MENTION",
            ("10000120_2010", "cr"): "NON_MENTION",
        }
        priced = price_controls(
            [d for decisions in (f1, f3) for d in decisions.values()], controls
        )
        for cls, slot in priced.items():
            if slot["agreement"] != 1.0 or slot["certifying_disagreements"] != 0:
                problems.append(f"control agreement is not clean for {cls}")
        fabricated = price_controls(
            [
                {
                    "key": "10000120_2010",
                    "accession": "1000012019000012",
                    "class": "eq",
                    "state": "NON_MENTION",
                }
            ],
            {("10000120_2010", "eq"): "ACTIVE_YE"},
        )
        if fabricated["eq"]["certifying_disagreements"] != 1:
            problems.append("a certifying-direction disagreement is not priced")

        era_forms = [
            dict(FIXTURE_FORMS[0], era_branches=["fas161"]),
            *FIXTURE_FORMS[1:],
        ]
        era_dir = Path(tmp) / "era-forms"
        era_dir.mkdir()
        for form in era_forms:
            (era_dir / f"{form['id']}.json").write_text(
                json.dumps(form), encoding="utf-8"
            )
        era_set = load_form_set(era_dir)
        rec = build_filing_index(
            "10000102_2021",
            "1000010221000010",
            [{"role": "primary", "name": "p.txt", "text": FIXTURE_F1_PRIMARY}],
        )
        gated = {d["class"]: d for d in classify_filing(rec, era_set, run_id)}
        if gated["ir"]["state"] == "ACTIVE_YE":
            problems.append("a form admitted in another era decides this filing")

    standing = load_form_set(HOME / "forms")
    if standing.version != load_form_set(HOME / "forms").version:
        problems.append("the standing form set's version is not stable")
    if standing.version == form_set.version:
        problems.append("the fixture and standing form sets share a version")
    for form in standing.forms:
        if not form.disposition:
            problems.append(f"standing form {form.id} carries no disposition")
        if form.state_claim == "NON_MENTION":
            problems.append(f"standing form {form.id} claims NON_MENTION")
    for cls, entries in standing.lexicons.items():
        if not entries:
            problems.append(f"the standing {cls} lexicon compiles empty")
        for entry in entries:
            if not entry.sources:
                problems.append(f"a standing {cls} lexicon entry cites no source")
    return problems


def check_rounds_ledger_schema() -> list[str]:
    """Step 6: the rounds ledger stands in SCHEMA §11's form — the
    standing ledger file validates; a fictional-fixture entry
    validates and appends to a fixture ledger; a malformed entry
    is refused by name, on validation and on append; a fixture
    round prices to its hand-computed values under the standing
    split and campaign counting; the round's misses populate the
    FN bucket census skeleton (classified where the round carries
    a classification, unclassified otherwise); and an entry whose
    error buckets do not reconcile with its prices — fn_buckets
    empty against false negatives standing, or sums off at any
    grain — is refused by name, on validation and on append."""
    import tempfile

    root = str(HOME.parent)
    if root not in sys.path:
        sys.path.insert(0, root)
    from classifier.rounds_ledger import (
        DEFAULT_LEDGER_PATH,
        append_entry,
        dev_oos_split,
        price_round,
        validate_entry,
        validate_ledger_file,
    )

    problems = validate_ledger_file(DEFAULT_LEDGER_PATH)

    if dev_oos_split("10000017_1998") != "oos":
        problems.append("the standing split misplaces 10000017_1998")
    if dev_oos_split("10000021_2005") != "dev":
        problems.append("the standing split misplaces 10000021_2005")

    gold = {
        ("10000017_1998", "ir"): "ACTIVE_YE",
        ("10000017_1998", "fx"): "INACTIVE",
        ("10000021_2005", "ir"): "EXITED_YE",
        ("10000021_2005", "fx"): "ACTIVE_YE",
        ("10000035_2015", "cp"): "NON_MENTION",
        ("10000045_2021", "eq"): "ACTIVE_YE",
        ("10000052_1998", "ir"): "INACTIVE",
    }
    decisions = [
        {"key": "10000017_1998", "class": "ir", "state": "ACTIVE_YE"},
        {"key": "10000017_1998", "class": "fx", "state": "ACTIVE_YE"},
        {"key": "10000021_2005", "class": "fx", "state": "NON_MENTION"},
        {"key": "10000035_2015", "class": "cp", "state": "ACTIVE_YE"},
        {"key": "10000045_2021", "class": "eq", "state": "EXITED_YE"},
        {"key": "10000052_1998", "class": "ir", "state": "NON_MENTION"},
        {"key": "10000035_2015", "class": "cr", "state": "ACTIVE_YE"},
        {"key": "10000017_1998", "class": "gen", "state": "EXPLICIT_NONE"},
    ]
    controls_in = {
        ("10000017_1998", "ir"): "ACTIVE_YE",
        ("10000017_1998", "fx"): "ACTIVE_YE",
        ("10000021_2005", "fx"): "EXITED_YE",
    }
    priced = price_round(decisions, gold, controls_in)
    expected_prices = {
        "ir": {
            "pre133": {"oos": {"precision": 1.0, "recall": 1.0, "tp": 1, "fp": 0, "fn": 0}},
            "fas133": {"dev": {"precision": None, "recall": 0.0, "tp": 0, "fp": 0, "fn": 1}},
        },
        "fx": {
            "pre133": {"oos": {"precision": 0.0, "recall": None, "tp": 0, "fp": 1, "fn": 0}},
            "fas133": {"dev": {"precision": None, "recall": 0.0, "tp": 0, "fp": 0, "fn": 1}},
        },
        "cp": {"offsetting": {"dev": {"precision": 0.0, "recall": None, "tp": 0, "fp": 1, "fn": 0}}},
        "cr": {"offsetting": {"dev": {"precision": 0.0, "recall": None, "tp": 0, "fp": 1, "fn": 0}}},
        "eq": {"asu2017": {"dev": {"precision": 1.0, "recall": 1.0, "tp": 1, "fp": 0, "fn": 0}}},
    }
    if priced["prices"] != expected_prices:
        problems.append(f"the fixture round prices off its hand-computed values: {priced['prices']}")
    if priced["counts"] != {"decided_cells": 7, "gen_records": 1}:
        problems.append(f"the fixture round's counts do not reconcile: {priced['counts']}")
    if priced["controls"].get("ir") != {
        "agreed": 1, "total": 1, "certifying_disagreements": 0, "agreement": 1.0,
    }:
        problems.append(f"the fixture round's ir controls misprice: {priced['controls'].get('ir')}")
    if priced["controls"].get("fx") != {
        "agreed": 1, "total": 2, "certifying_disagreements": 1, "agreement": 0.5,
    }:
        problems.append(f"the fixture round's fx controls misprice: {priced['controls'].get('fx')}")

    try:
        price_round([{"key": "10000017_1998", "class": "zz", "state": "ACTIVE_YE"}], gold)
        problems.append("a decision record with an unknown class prices silently")
    except ValueError:
        pass

    entry = {
        "round_id": "fixture-round",
        "frame": {
            "run_id": "fixture-round",
            "source": "the fictional fixture roster standing in this check",
            "selection": "every fixture filing",
            "counts": {"filings": {"value": 5, "read": "the fixture roster"}},
            "form_set": "fixture-form-set",
        },
        "prices": priced["prices"],
        "controls": priced["controls"],
        "errors": {
            "fp_buckets": {
                "fx": {"pre133": {"false_friend_prose": 1}},
                "cp": {"offsetting": {"carriage_error": 1}},
                "cr": {"offsetting": {"scope_error": 1}},
            },
            "fn_buckets": {
                "ir": {"fas133": {"vocabulary_gap": 1}},
                "fx": {"fas133": {"scope_miss": 1}},
            },
        },
        "fold_ins": [],
        "dispositions": [],
    }
    entry_problems = validate_entry(entry)
    if entry_problems:
        problems.append(f"the fixture entry does not validate: {entry_problems}")

    from classifier.rounds_ledger import UNCLASSIFIED_FN_BUCKET, fn_census

    expected_skeleton = {
        "fx": {"fas133": {UNCLASSIFIED_FN_BUCKET: 1}},
        "ir": {"fas133": {UNCLASSIFIED_FN_BUCKET: 1}},
    }
    if fn_census(decisions, gold) != expected_skeleton:
        problems.append(
            f"the fixture round's FN census skeleton is off: {fn_census(decisions, gold)}"
        )
    if priced["fn_census"] != expected_skeleton:
        problems.append("price_round does not emit the FN census skeleton")
    classified = fn_census(decisions, gold, {("10000021_2005", "ir"): "vocabulary_gap"})
    if classified.get("ir", {}).get("fas133") != {"vocabulary_gap": 1}:
        problems.append(f"a classified miss does not take its bucket: {classified}")
    try:
        fn_census(decisions, gold, {("10000021_2005", "ir"): "not_a_bucket"})
        problems.append("an FN classification naming an unnamed bucket prices silently")
    except ValueError:
        pass

    unpopulated = dict(
        entry,
        errors={"fp_buckets": entry["errors"]["fp_buckets"], "fn_buckets": {}},
    )
    if not any("fn_buckets" in p for p in validate_entry(unpopulated)):
        problems.append(
            "an entry with false negatives standing and fn_buckets empty is not refused"
        )
    mismatched = dict(
        entry,
        errors={
            "fp_buckets": entry["errors"]["fp_buckets"],
            "fn_buckets": {"ir": {"fas133": {"vocabulary_gap": 5}}},
        },
    )
    if not any("fn_buckets" in p for p in validate_entry(mismatched)):
        problems.append(
            "an entry whose fn_buckets do not reconcile with its prices is not refused"
        )

    malformed = {k: v for k, v in entry.items() if k != "prices"}
    if "missing required key: prices" not in validate_entry(malformed):
        problems.append("a malformed entry is not refused by name")
    bad_bucket = dict(entry, errors={"fp_buckets": {"not_a_bucket": 1}})
    if not any("not_a_bucket" in p for p in validate_entry(bad_bucket)):
        problems.append("an unnamed error bucket is not refused by name")

    with tempfile.TemporaryDirectory() as tmp:
        ledger = Path(tmp) / "ledger.jsonl"
        append_entry(entry, ledger)
        if validate_ledger_file(ledger):
            problems.append("the appended fixture ledger does not validate")
        try:
            append_entry(malformed, ledger)
            problems.append("a malformed entry appends without refusal")
        except ValueError:
            pass
        try:
            append_entry(unpopulated, ledger)
            problems.append("an unpopulated-FN entry appends without refusal")
        except ValueError:
            pass
        try:
            append_entry(entry, ledger)
            problems.append(
                "an entry whose round_id already stands appends without refusal"
            )
        except ValueError:
            pass
        dup = Path(tmp) / "dup.jsonl"
        dup.write_text(
            json.dumps(entry) + "\n" + json.dumps(entry) + "\n",
            encoding="utf-8",
        )
        if not any(
            "duplicate round_id" in p for p in validate_ledger_file(dup)
        ):
            problems.append(
                "a ledger carrying a duplicate round_id is not refused by name"
            )
    return problems


def _census_source_buckets(census) -> dict | None:
    """Resolve census.json's records_by_source keys to their roles.

    The census's buckets are coarse provenance classes; a form
    record's source field names the specific object it was drawn
    from, so the by-source join is a classification of the record's
    own string, stated once here: a battery/ or defs/ path opens
    its bucket; the register's read evidence and the §1 carriage
    record are the non-use seeds; a 6m mined construction names
    itself; a prose-type construction names itself; a production
    face rule inventory source names itself; any other
    generator2 source is a family, 6j, or 6k record. The bucket
    keys themselves are read from the census, never restated.
    """
    keys = list((census.get("records_by_source") or {}).keys())
    roles = {}
    for key in keys:
        if key.startswith("battery"):
            roles["battery"] = key
        elif "6m mined" in key:
            roles["mined"] = key
        elif "prose-type-only" in key:
            roles["prose"] = key
        elif key.startswith("defs/"):
            roles["defs"] = key
        elif "non-use" in key:
            roles["nonuse"] = key
        elif key.startswith("production face"):
            roles["production"] = key
        else:
            roles["families"] = key
    if len(roles) != 7 or len(set(roles.values())) != 7:
        return None
    return roles


def _census_source_bucket(source, roles) -> str | None:
    text = str(source)
    if text.startswith("battery/"):
        return roles["battery"]
    if text.startswith("defs/"):
        return roles["defs"]
    if text.startswith("the register's read evidence") or text.startswith(
        "docs/STRATEGY-SPEC.md"
    ):
        return roles["nonuse"]
    if "6m mined" in text:
        return roles["mined"]
    if "prose-type" in text:
        return roles["prose"]
    if text.startswith("production face rule inventory"):
        return roles["production"]
    if text.startswith("generator2"):
        return roles["families"]
    return None


def check_forms_census_parity() -> list[str]:
    """Step 3: the standing form records reconcile against the
    census record — every record accounted in census.json's counts
    by class, by claim, and by source; every exclusion named in
    both the census array and the per-class exclusion files, with
    its ground; no record standing outside the census. A record's
    id is its filename, the join the census was struck on."""
    from collections import Counter

    problems = []
    forms_dir = HOME / "forms"
    census_path = forms_dir / "census.json"
    if not census_path.is_file():
        return ["missing classifier/forms/census.json"]
    census = json.loads(census_path.read_text(encoding="utf-8"))

    records = []
    for path in sorted(forms_dir.glob("*.json")):
        if path.name == "census.json" or path.name.startswith(
            "census-exclusions"
        ):
            continue
        rec = json.loads(path.read_text(encoding="utf-8"))
        records.append(rec)
        if rec.get("id") != path.stem:
            problems.append(
                f"form record {path.name} carries id {rec.get('id')}"
            )
        if str(rec.get("state_claim")) == "NON_MENTION":
            problems.append(f"form {rec.get('id')} claims NON_MENTION")

    if census.get("records_total") != len(records):
        problems.append(
            f"census records_total={census.get('records_total')} "
            f"!= live {len(records)}"
        )
    by_class = Counter(str(rec.get("class")) for rec in records)
    if dict(census.get("records_by_class") or {}) != dict(by_class):
        problems.append(
            f"census records_by_class={census.get('records_by_class')} "
            f"!= live {dict(by_class)}"
        )
    by_claim = Counter(str(rec.get("state_claim")) for rec in records)
    if dict(census.get("records_by_claim") or {}) != dict(by_claim):
        problems.append(
            f"census records_by_claim={census.get('records_by_claim')} "
            f"!= live {dict(by_claim)}"
        )

    roles = _census_source_buckets(census)
    if roles is None:
        problems.append(
            "census records_by_source does not resolve to its seven buckets"
        )
    else:
        by_source = Counter()
        for rec in records:
            bucket = _census_source_bucket(rec.get("source"), roles)
            if bucket is None:
                problems.append(
                    f"form {rec.get('id')} source "
                    f"{rec.get('source')!r} classifies into no census bucket"
                )
            else:
                by_source[bucket] += 1
        if dict(census.get("records_by_source") or {}) != dict(by_source):
            problems.append(
                f"census records_by_source={census.get('records_by_source')} "
                f"!= live {dict(by_source)}"
            )

    census_items = set()
    for entry in census.get("exclusions") or []:
        item = str(entry.get("item") or "").strip()
        if not item or not str(entry.get("ground") or "").strip():
            problems.append("a census exclusion carries no item or no ground")
        census_items.add(item)
    file_items = set()
    for path in sorted(forms_dir.glob("census-exclusions-*.json")):
        for entry in json.loads(path.read_text(encoding="utf-8")):
            item = str(entry.get("item") or "").strip()
            if not item or not str(entry.get("ground") or "").strip():
                problems.append(
                    f"an exclusion in {path.name} carries no item or no ground"
                )
            file_items.add(item)
    for item in sorted(file_items - census_items):
        problems.append(
            f"exclusion {item} stands in the per-class files "
            "but not in census.json"
        )
    for item in sorted(census_items - file_items):
        problems.append(
            f"exclusion {item} stands in census.json "
            "but not in the per-class files"
        )
    return problems


def check_form_feature_usage() -> list[str]:
    """Non-breaking structural diagnostic (classifier/LOOP_GUARDS.md):
    prints live bound/inert counts, adopted/priced counts,
    fy_window+legs:[] no-ops, EXPLICIT_NONE/EXITED_YE bound counts,
    section/slot/dictionary/DEDESIGNATED usage counts, and whether
    sections.py preserves table/prose labels. Always exits 0 (returns
    no failures) so live runs are never broken by warnings."""
    root = str(HOME.parent)
    if root not in sys.path:
        sys.path.insert(0, root)
    from classifier.formset import load_form_set
    from classifier.sections import section_spans

    fs = load_form_set(HOME / "forms")
    total = len(fs.forms)
    bound = [f for f in fs.forms if f.binding is not None]
    inert = [f for f in fs.forms if f.binding is None]
    adopted = [f for f in fs.forms if f.status == "adopted"]
    loose = [f for f in fs.forms if f.status == "loose"]
    priced = [f for f in fs.forms if bool(f.price)]

    explicit_none_bound = sum(1 for f in bound if f.state_claim == "EXPLICIT_NONE")
    exited_ye_bound = sum(1 for f in bound if f.state_claim == "EXITED_YE")
    sections_used = sum(1 for f in bound if f.binding.sections)
    neg_scope_section = sum(
        1 for f in bound if any(n.scope == "section" for n in f.binding.negations)
    )
    dedesignated_tags = sum(
        1
        for f in fs.forms
        if "DEDESIGNATED" in str(f.state_claim).upper()
        or any("DEDESIGNATED" in str(v).upper() for _, v in f.tags)
    )

    def _walk_form_records(obj):
        if isinstance(obj, dict):
            if "id" in obj and "pattern" in obj:
                yield obj
            else:
                for val in obj.values():
                    yield from _walk_form_records(val)
        elif isinstance(obj, list):
            for item in obj:
                yield from _walk_form_records(item)

    fy_window_empty_legs = 0
    slots_json = 0
    dict_json = 0
    dedesignated_json = 0
    near_chain_json = 0
    between_json = 0
    boilerplate_json = 0
    temporal_json = 0
    for path in sorted((HOME / "forms").glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for rec in _walk_form_records(data):
            if rec.get("slots"):
                slots_json += 1
            if rec.get("dictionary"):
                dict_json += 1
            rec_dump = json.dumps(rec)
            if "DEDESIGNATED" in rec_dump:
                dedesignated_json += 1
            if "exclude_boilerplate" in rec_dump or "boilerplate_class" in rec_dump or "BOILERPLATE_CLASSES" in rec_dump:
                boilerplate_json += 1
            if "exclude_temporal" in rec_dump or "temporal_role" in rec_dump or "classify_temporal_span" in rec_dump:
                temporal_json += 1
            pat = rec.get("pattern") or {}
            leaf = pat.get("leaf") if isinstance(pat, dict) else None
            if isinstance(leaf, dict):
                legs = leaf.get("legs") or []
                if any(isinstance(lg, dict) and "near_chain" in lg for lg in legs):
                    near_chain_json += 1
                if any(isinstance(lg, dict) and "between" in lg for lg in legs):
                    between_json += 1
                sq = leaf.get("sentence")
                if (
                    isinstance(sq, dict)
                    and sq.get("fy_window") is not None
                    and not legs
                ):
                    fy_window_empty_legs += 1
                elif leaf.get("fy_window") is not None and not legs:
                    fy_window_empty_legs += 1
                for neg in leaf.get("negations") or []:
                    if (
                        isinstance(neg, dict)
                        and neg.get("fy_window") is not None
                        and not neg.get("legs")
                    ):
                        fy_window_empty_legs += 1

    boilerplate_py_refs = 0
    temporal_py_refs = 0
    for py_path in sorted(HOME.glob("*.py")):
        if py_path.name in ("boilerplate.py", "temporal.py", "check.py"):
            continue
        py_text = py_path.read_text(encoding="utf-8")
        if "classifier.boilerplate" in py_text or "boilerplate_sentence_indices" in py_text or "tag_boilerplate_sentences" in py_text:
            boilerplate_py_refs += 1
        if "classifier.temporal" in py_text or "classify_temporal_span" in py_text:
            temporal_py_refs += 1

    probe_spans = section_spans(
        [{"kind": "table", "text": "alpha beta"}],
        ["alpha", "beta"],
        lambda s: s.lower().split(),
        "probe.txt",
    )
    preserves_kind = bool(
        probe_spans and any(k in probe_spans[0] for k in ("kind", "block_kind", "label"))
    )

    ratio = (len(bound) / total) if total else 0.0
    print(
        f"DIAG       form-feature-usage: total={total} bound={len(bound)} "
        f"inert={len(inert)} ratio={ratio:.4f} adopted={len(adopted)} "
        f"loose={len(loose)} priced={len(priced)}"
    )
    print(
        f"DIAG       form-feature-usage: EXPLICIT_NONE_bound={explicit_none_bound} "
        f"EXITED_YE_bound={exited_ye_bound} fy_window_empty_legs={fy_window_empty_legs}"
    )
    print(
        f"DIAG       form-feature-usage: sections={sections_used} "
        f"neg_scope_section={neg_scope_section} slots_json={slots_json} "
        f"dictionary_json={dict_json} DEDESIGNATED_tags={dedesignated_tags} "
        f"DEDESIGNATED_json={dedesignated_json} sections_preserves_kind={preserves_kind}"
    )
    print(
        f"DIAG       form-feature-usage: near_chain={near_chain_json} "
        f"between={between_json} boilerplate_json={boilerplate_json} "
        f"boilerplate_py_refs={boilerplate_py_refs} temporal_json={temporal_json} "
        f"temporal_py_refs={temporal_py_refs}"
    )
    unused_primitives = []
    if near_chain_json == 0:
        unused_primitives.append("near_chain")
    if between_json == 0:
        unused_primitives.append("between")
    if boilerplate_json == 0 and boilerplate_py_refs == 0:
        unused_primitives.append("boilerplate")
    if temporal_json == 0 and temporal_py_refs == 0:
        unused_primitives.append("temporal")
    if unused_primitives:
        print(
            "WARN       form-feature-usage: unused primitives: "
            + ", ".join(unused_primitives)
        )
    if fy_window_empty_legs:
        print(
            f"WARN       form-feature-usage: {fy_window_empty_legs} form(s) have "
            "fy_window set with legs=[] (silent no-op)"
        )
    if sections_used == 0 or neg_scope_section == 0:
        print(
            f"WARN       form-feature-usage: unused section scoping "
            f"(sections={sections_used}, neg_scope_section={neg_scope_section})"
        )
    if dedesignated_tags == 0:
        print(
            "WARN       form-feature-usage: 0 compiled DEDESIGNATED tags/claims "
            f"(raw json mentions={dedesignated_json})"
        )
    if not preserves_kind:
        print(
            "WARN       form-feature-usage: sections.section_spans drops "
            "table/prose block kind labels"
        )
    return []


# name, owning step, callable or None (None = registered, unbuilt)
