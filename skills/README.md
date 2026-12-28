# Skills home

One directory per skill, each holding a SKILL.md. Skills in this tree
are generic: no live programme specifics, no infrastructure paths, no
identity or denylist literals. The exceptions are this repo's own
skills, whose subject is this tree: the execution-flow skills
rule-generation, frame-pricing, audit-gates, and async-probe-loop,
which carry the repo's generation, pricing, auditing, and probe
flow. A new skill starts
from _template/ and lands only gate-green.

Shared starter skill `pillar_breadth_audit` (in `skills/review/pillar_breadth_audit/`) is synced byte-identical from the starter canonical and audits missing, stubbed, or incompatible whole-domain pillars and cross-lane integration seams before milestone gates or promotions. All skills in this repository are agent-agnostic and require no external cloud Drive dependencies.
