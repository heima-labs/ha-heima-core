# A4 CA4-151 observation-set checkpoint alignment — 2026-10-22

Authoritative planning HEAD `718d16b`: Layer 0 §§7.1–7.3/13, Layer 2 §2.5/§3,
Layer 1 projection semantics and CA4-151 review. The prior A4 checkpoint
partition accepted a separate caller-chosen allowlist. It now accepts only a
frozen, generation-scoped `RecoveryObservationSet` pushed by Layer 2. The
staged Sensor field admits `none`, `observed`, or the single boolean casa-state
`power_evidence`. Full Actuator/Sensor membership production belongs to C1.

The checkpoint persists member kind/key plus generation/fingerprint in new
`v2` tables. A pre-CA4-151 development `v1` table cannot be mistaken for the
new layout. Missing or invalid projections erase only their member's prior
baseline. A stored snapshot is exposed for use only with an exact active set
identity. The dirty owner coalesces memory changes, avoids a clean tick's disk
I/O, and retains the exact failed attempt for retry on the serialized writer.
It currently owns only the observation-entry partition; recovery targets,
confirmations, immediate-write triggers and the HA 60-second recurrence still
need composition.

Five-method evidence:

- Decision table: valid member persists; missing/invalid member omits; outside
  member rejects; same instant/same snapshot is no-op; same instant/different
  snapshot rejects; failed write retains its original while later stages wait.
- Boundaries: zero members, duplicate members, two power-evidence Sensors,
  invalid boolean shape, 8 KiB envelope, adjacent instants, changed generation,
  expanded/removed membership and legacy `v1` table.
- MC/DC: generation and fingerprint independently deny reuse; power-evidence
  scope, read binding, output type and unique count each have a rejecting case;
  owner clean/pending/active gates have separate outcomes.
- Property tests: generated distinct Sensor members preserve exact membership;
  generated projection changes cannot alias staged bytes; generated staged
  values coalesce to the last value before a real SQLite dispatch.
- Mutation: `tests/v3/mutation_recovery_checkpoint.py` killed four selected
  mutations (stale deletion, envelope bound, stored identity, fingerprint).
  `tests/v3/mutation_recovery_checkpoint_owner.py` killed two (dirty gate,
  failed retry retention). Both use a copied tree and seeded pytest.

Verification: `PYTHONPATH=. PYTHONHASHSEED=3145 .venv-v3/bin/pytest -q -c
pytest-v3.ini tests/v3` passed **3,129**; mypy passed **113** V3 sources;
Ruff lint and format passed after formatting; `git diff --check` passed.
These are local tests, not live HA evidence. Fingerprint byte encoding and
kind/key sort order are implementation choices for the currently unspecified
canonical order; the stable generated value remains part of the pushed set.
