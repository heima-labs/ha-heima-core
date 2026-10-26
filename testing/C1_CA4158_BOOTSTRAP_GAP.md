# CA4-158 composed bootstrap upgrade gap

Date: 2026-10-26. Planning `ed46e7a8` was clean and read only. Layer 0 §4.7
requires a restart to restage the committed generation against current core
code, compare affected consumers, persist a system-actor successor manifest and
invalidations atomically, and exclude invalid consumers in memory if that write
fails. Layer 2 §9 CA4-158 applies this to core producer version changes.

Current `adapters/ha/startup.py` reads the latest manifest into an
`UnvalidatedComposition`, but no owner restages and activates all layer
definitions from it. `restage_supported_layer2_archive.py` requires exact
definition bytes and fingerprints, so a changed core version is rejected
before impact comparison. The strict Layer-2 archive reader also rejects the
earlier four-map envelope. `registry_impact.py` can compare two staged Layer-2
candidates, and `fact_consumer_impact.py` can classify an exact binding, but
there is no all-layer consumer inventory or system-actor upgrade transaction.

Implementation order: preserve typed old execution signatures and contracts
while restaging against current code; stage complete Layer-2–7 consumer
bindings; classify exact dependency changes; build the bootstrap commit and
in-memory exclusion/retry owner; then activate the resulting generation.
Corrupt archives must still reject separately from a supported semantic
upgrade. This is an audit, with no code or tests in this slice.
