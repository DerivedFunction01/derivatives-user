# Loop flow

One standing loop stands in this repo: the classifier
iteration loop. Its governing surfaces are
[LOOP-SPEC.md](LOOP-SPEC.md) for the iteration's form, the
disposition order, the conviction classes, the lifecycle, the
write-off gate, and the review rotation;
[LOOP_GUARDS.md](../classifier/LOOP_GUARDS.md) for the guards
on the loop; [SPEC.md](SPEC.md) and `classifier/RULES.md` for
the disposition and pricing doctrine the loop runs under; the
write-off register at `classifier/writeoff_register.json`; the
dimension-challenge register at
`classifier/dimension_register.json`; and the seed register at
`classifier/seed_register.json`. The loop's roles stand in
[roles.md](roles.md).

## The classifier iteration loop

```mermaid
flowchart TD
    A[Draw the item under the seed register's draw policy] --> B[Price on its frame, at the standing bar, DEV/OOS with blind controls]
    B --> C[Test: the price stands behind a test or a specimen]
    C --> D{Clears the bar}
    D -- yes --> E[Adopt]
    D -- no --> F[Combine features first: price in combination against the incumbent set]
    F --> G[Then tighten: thresholds, windows, tiers]
    G --> H[Then re-price on the same frame]
    H --> I{Clears the bar}
    I -- yes --> E
    I -- no --> J{Write-off stands: the combination and tightening record behind it, or a standing owner ruling}
    J -- no --> F
    J -- yes --> K{Write-off gate: register growth since the row's stamp crosses its named reprice condition}
    K -- REPRICE-DUE --> H
    K -- clear --> L[Write off, on the write-off register]
    E --> M[Light pass on the landing: ITERATION items 1-20]
    L --> M
    M --> N[One heavy review per cycle, rotating: adversarial_challenger, component_gap_detection, pillar_breadth_audit, correction_loop]
    N --> A
```
