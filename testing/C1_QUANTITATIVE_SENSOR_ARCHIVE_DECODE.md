# C1 quantitative Sensor archive decode

Owning contract: planning `1aba40d`, Layer 2 §3.3 and §9. The decoder accepts
only Numeric and Bucket interpretations, rebuilds their unit contracts against
the current frozen core conversion registry, and requires a fresh HA state-unit
snapshot when `source_unit_authority=ha_state_metadata`. Declared attribute
units use their explicit contract. It returns typed definitions for fresh
candidate staging; it does not activate a stored generation.

Decision table: numeric/state and bucket/state with matching HA unit accept;
numeric/attribute and bucket/attribute accept without consulting enclosing
state metadata; missing or changed state unit rejects; missing conversion,
changed conversion version, unknown interpretation and invalid numeric bounds
reject. The four valid variants reproduce the original Sensor semantic
fingerprints. Boundary cases include a missing unit, exact source-unit match,
different unit, a finite bucket threshold, and reversed bounds. MC/DC: the
state metadata check varies binding kind and unit authority independently;
the source-unit match varies unit presence and equality; converter acceptance
varies reference presence/version against the exact pair. Property-based test:
finite generated bucket thresholds survive canonical archive roundtrip.

Mutation testing used three temporary source edits, each restored before the
next run: replacing the fresh HA lookup with the declared unit, forcing the
archived conversion version to `1`, and dropping numeric bounds. The focused
tests killed all three (pytest exit 1 each). Focused pytest: 13 passed. Full
V3 suite: 3,821 passed with two benign pytest rewrite warnings, seed 3145.
Ruff lint passed; focused format passed; mypy passed on 190 sources; diff
check passed. No live HA test, push, merge or planning edit.

The current combined archive restager still handles Mapping Sensors only;
integrating mixed Sensor variants needs a complete typed Sensor inventory
decoder and a fresh HA source-unit snapshot at the candidate boundary.
