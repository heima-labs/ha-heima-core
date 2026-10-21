# A3 — global fact-store byte watermark, 2026-10-21

**Contract:** planning `23d3e9d`, Layer 0 §4.3. After ordinary time and
per-type count maintenance, `EnforceGlobalWatermark` measures the SQLite
`cycle_facts_v1` table and all its B-tree indexes using `dbstat`. Its default
watermark is 512 MiB; a stricter value can be staged for a bounded test or
installation. It deletes globally oldest eligible facts one at a time,
remeasuring after each deletion, and writes the affected stream markers in
the same transaction. It never deletes the latest state per
`FactIdentityKey`. If protected records alone leave the fact store above
the watermark, it reports that pressure and preserves them. A SQLite build
without `dbstat` fails the operation rather than estimating payload-only
bytes that could undercount indexes.

| Technique | Evidence |
|---|---|
| Decision table | Below/above watermark; old/new event; eligible/protected state; no candidate with remaining pressure; valid/above-512-MiB limit. |
| Boundary values | One large event fits; a second crosses the measured one-record footprint and only the oldest is removed; a tiny test watermark exhausts events but retains protected states. |
| MC/DC | Byte pressure, chronology and state protection independently determine deletion; marker creation depends on an actual victim. |
| Property | Hypothesis seed 3145 varies 1–4 event records under a tiny watermark; all evictable events leave and the marker records the latest evicted fact instant. |
| Mutation | `mutation_global_retention_watermark.py`: 3/3 selected mutants killed (newest first, latest-state eviction, missing stream marker). |

Focused suite: 5 passed. Repeated `dbstat` measurement is background work;
large stores may need a future batch optimization that preserves oldest-first
selection and exact watermark stopping.
Full V3: 2,969 passed (seed 3145); mypy 96 sources, Ruff lint/format and
diff check passed.
