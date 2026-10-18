# Atomic composed-generation history — 2026-10-18

Scope: Layer 0 §4.7 and Layer 2 §2.5. The new storage operation appends one
`ComposedGenerationManifest` and every newly referenced layer definition inside
one SQLite writer transaction. The same transaction runs owning-layer
invalidation callbacks before inserting the manifest. Every reference must
resolve to a stored or newly staged definition; `(layer, generation_id)` cannot
change fingerprint or canonical content. The candidate's parent must be the
latest manifest, and its `effective_at` cannot precede that parent's time.
Exact replay is a no-op and never repeats invalidations. A failed callback,
missing reference, stale base or content conflict rolls the whole write back.
Replay also checks the indexed parent and time columns against the canonical
manifest bytes; an inconsistent row cannot silently become a no-op.

The staging factory immediately detaches each definition as RFC-8785 bytes.
It does not impose HouseFact's 8 KiB/depth limits on configuration history.
The storage layer deliberately does not invent a layer-specific decoder,
validator, fingerprint formula, actor authentication, impact confirmation or
cycle-clock authority; each owner must provide those before dispatch. A
manifest object or SQL candidate result is not itself a durable activation
receipt. The HA bootstrap prepares these tables but has no active manifest
and performs no pointer swap or intake closure.

Five-method evidence:

- Decision table: first commit, exact replay, next commit with four reused
  records, wrong parent, missing record, callback failure, changed manifest ID
  content, changed layer fingerprint/content, and corrupt replay are exercised.
- Boundaries: zero versus one prior manifest; zero, one and five new layer
  records; two to five sequential commits; equal and earlier effective time.
- MC/DC: tests independently switch both terms of the new effective-time
  decision (`latest exists`, `candidate earlier`), both arms of record
  membership/duplicate rejection, and invalidation type/callability.
- Property: Hypothesis checks 2–5 sequential successful manifests, each with
  exactly five resolvable new layer records, using seed 3145.
- Mutation: `tests/v3/mutation_composed_generation_sql.py` killed 5 of 5
  targeted semantic mutants: stale base, omitted layer records, omitted
  invalidations, mismatched staged fingerprint and backward effective time.

Validation: 2,475 V3 tests passed; changed Python passed Ruff lint/format and
mypy passed on 68 component sources. The isolated HA 2026.6.3 lab created both
new schema tables on restart, retained zero manifests and kept process gap 1
open. No staged configuration was activated or tested live.
