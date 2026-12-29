"""FP-evidence clusterer: cluster false-positive instances
({form, doc, sentence}) by their sentences' boilerplate
classes and content signature. Emits a JSON artifact."""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

from classifier.boilerplate import BOILERPLATE_CLASSES

_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = frozenset(
    "the a an and or of to in on for with as is are was were be been "
    "by at from that this it its not no".split()
)


def sentence_classes(sentence: str) -> list[str]:
    tokens = _TOKEN.findall(sentence.lower())
    found = []
    for name, phrases in BOILERPLATE_CLASSES.items():
        for phrase in phrases:
            width = len(phrase)
            if any(
                tuple(tokens[i:i + width]) == phrase
                for i in range(len(tokens) - width + 1)
            ):
                found.append(name)
                break
    return sorted(found)


def signature(sentence: str) -> str:
    tokens = [t for t in _TOKEN.findall(sentence.lower()) if t not in _STOP]
    return " ".join(tokens[:6])


def _field(instance, *names):
    for name in names:
        value = instance.get(name) if isinstance(instance, dict) \
            else getattr(instance, name, None)
        if value is not None:
            return value
    return None


def sentence_of(instance) -> str:
    """The firing's sentence, from its actual carrier.

    A capture_firings Match (or its evidence dict) carries the
    sentence as sentence_text; a span-carried instance resolves
    through its sentence_start / sentence_end over the source
    document text it carries; the legacy sentence key stands last.
    """
    text = _field(instance, "sentence_text", "sentence")
    if text:
        return str(text)
    start = _field(instance, "sentence_start")
    end = _field(instance, "sentence_end")
    doc = _field(instance, "text", "body", "document_text")
    if start is not None and end is not None and doc:
        return str(doc)[int(start):int(end)]
    return ""


def cluster(instances: list[dict]) -> dict:
    groups: dict[tuple, list] = defaultdict(list)
    for instance in instances:
        sentence = sentence_of(instance)
        key = (
            tuple(sentence_classes(sentence)),
            signature(sentence),
        )
        groups[key].append((instance, sentence))
    clusters = []
    for (classes, sig), members in groups.items():
        clusters.append(
            {
                "boilerplate_classes": list(classes),
                "signature": sig,
                "count": len(members),
                "forms": sorted({str(_field(m, "form", "form_id"))
                                 for m, _ in members}),
                "docs": sorted({str(_field(m, "doc", "document"))
                                for m, _ in members}),
                "example": members[0][1][:160],
            }
        )
    clusters.sort(key=lambda c: (-c["count"], c["signature"]))
    return {"instances": len(instances), "clusters": clusters}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--in", dest="source", required=True)
    parser.add_argument("--out", dest="target", required=True)
    args = parser.parse_args()
    instances = [
        json.loads(line)
        for line in Path(args.source).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    artifact = cluster(instances)
    Path(args.target).write_text(
        json.dumps(artifact, indent=1) + "\n", encoding="utf-8"
    )
    print(
        f"fp_cluster: {artifact['instances']} instances, "
        f"{len(artifact['clusters'])} clusters -> {args.target}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
