# C1 registered HA Actuator channel read

Owner: planning `c9a4dd8a`, Layer 0 §5.1.1–§5.1.1.1 and Layer 2 §6.1.

`HAActuatorChannelReader` binds one staged Actuator/channel/contract/adapter,
a finite ordered set of core facet bounds, and a core extractor. It reads
only that Actuator's registered HA entity from the in-memory state registry.
An unavailable or unextractable state forwards availability loss; an
available state must yield every declared scalar facet in canonical JSON
within its declared byte bound. It forwards a canonical report with
`unknown` origin to the cycle ingress. No HA State or unrelated attributes
are retained. Errors block further reads and require cycle abort.

The maximal `ChannelStateValue` is checked at construction using all facet
keys, doubled escaping bound for each canonical JSON-text value, the longest
origin and a 32-character edge id. A channel that cannot fit Layer 1's
8 KiB value limit is rejected before use. This is a conservative admission
bound; the Layer-2 registry still needs to publish its finite core facet
contracts as part of full composed generation staging. The reader cannot
authenticate a direct device command or approved physical control; those
origins need a separate verified ingress path.

## Five methods

- **Decision table:** available first read → initial state; identical report
  → no fact; changed report → unknown-origin state without manual event;
  unavailable HA state → unavailable fact and epoch break; recovery → initial
  state. Missing staged Actuator/channel or mismatched contract/adapter rejects
  before HA access. Incomplete, oversized, composite and extra facets and an
  invalid HA State shape block the reader.
- **Boundary values:** canonical `false` uses the exact five-byte facet bound;
  longer value rejects. For the staged test identity, a 3974-byte declared
  facet yields an 8192-byte maximal payload and stages; 3975 rejects. Empty
  and duplicate facet sets, invalid/65-byte keys, and availability recovery
  are covered.
- **MC/DC:** channel admission independently varies missing channel,
  contract mismatch and adapter mismatch with all other fields valid;
  facet extraction independently varies missing and extra keys. The state
  availability branch varies unknown/unavailable versus a valid state.
- **Property based:** seeded Hypothesis Boolean HA reports (1–7 reports,
  10 examples, shrinking enabled) assert one initial state plus one per
  adjacent physical change and zero manual events.
- **Mutation testing:** isolated temporary source/test copy,
  `tests/v3/mutation_ha_actuator_reader.py`; four selected mutants killed:
  wrong HA entity, lost unavailable reset, ignored facet byte bound and
  false manual classification. No selected survivor.

## Verification

- Focused reader tests: 19 passed, seed 3145.
- Full V3 suite: 4,638 passed, seed 3145.
- Ruff lint/format on the V3 source/tests and mypy on 256 V3 source files
  passed. Final diff check is rerun before commit.
- No live HA test, planning edit, push or merge.
