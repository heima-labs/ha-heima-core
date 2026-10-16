# Queue overflow loss markers — impact before implementation

Parent `d848c1f` committed on request; upstream `2e51cee`, no push. Planning
`aa4455a` read-only, dirty CA4-106/107 L6/L8/navigation scope unchanged. Owning
L0 §4.0/§4.1/§4.4/§4.6/§10/§13, L1 §3 PersistedProjection/numeric domain.

Implement loss-marker value mechanics before connecting the overflow controller.
One stream's marker merges first/latest discarded when; state and event streams
remain different even at identical WHAT+WHERE. No discarded values or provenance
are retained by a marker. Reuse immutable PreparedPendingFact and assigned order.

Representation choice: flat normalized projections referring to a stable core-
staged stream_ref, rather than copying an arbitrarily long Location/type into
8 KiB metadata. A LossStreamBinding maps that ref to (kind,fact_type,Location).
It is staging metadata, not a new HouseFact identity/source/authorization token.
Validate finite binding tables as a bijection (exact repeated registration is
harmless); reject aliases/reused refs to keep at most one loss marker per stream.
Future owner must persist/resolve that mapping before or atomically with markers
and preserve refs across restart/generation changes. No UUID/default/hash mapping
or claim that construction proves durability is introduced.

GlobalQueueLoss records historical first/latest lost instants and an independent
invalidation instant + AppendOrder. Opening folds all replaced pending stream
markers; later lost ranges extend that same record. Separate advancement function
accepts only coherent non-regressing invalidation boundaries, including idempotent
same-boundary application. Ordinary new losses do not advance invalidation.
No closure, re-seed or receipt is inferred from a marker's last_lost_at.

Canonical projections use the existing copied immutable depth-two/8 KiB validator
and numeric domain. Reserve MAX_PAYLOAD_BYTES (8 KiB) for one global marker,
derived from the normalized projection bound, within the existing queue budget.
Actual global marker bytes draw from that reserve; do not count twice. Stream
markers count additionally until replaced. Staging validates refs against a
full-shape marker with canonical instant lengths so runtime facts cannot silently
truncate a marker. This is an internal metadata layout, not a new SQL migration.

Expected files: queue_loss.py, tests and mutation supplement, config, evidence,
README/working-resume. No change to pending container/current index/buffer. No
actual eviction, in-flight lease discard, writer transaction, acknowledgement,
baseline registry or closure implemented yet. Controller depends on these values.

Five-method plan: kind/binding and stream/global merge tables; time/order and 8 KiB
boundaries; MC/DC on introduced compounds; generated merge semilattice/idempotence
and global invalidation invariants; fresh mutmut and frozen/slots/semantic seeds.

## Evidence

55 focused and 1864 full V3 tests pass (seed 3145); Ruff lint/format 103 files,
mypy 39 source files. Two generated properties cover merge extent, commutativity /
idempotence and unchanged global invalidation while later losses extend the range.
Local functional properties disable timing deadlines, preserving examples/shrinking.
No HA, writer/crash, actual eviction or slow-hardware throughput evidence claimed.

Decision tables cover binding kind/WHAT/WHERE, missing/malformed inputs, duplicate
and conflicting registration, overlapping/disjoint/same-time stream ranges,
replaced markers, ordinary extension versus invalidation advancement, same-cycle /
later-cycle ordering and idempotent boundaries. BVA includes 8 KiB −1/exact/+1,
zone and multiroom identities, 20,000-character Location ids, exact/succeeding /
preceding invalidation instants, canonical numeric bounds and missing projections.
A first loss in an earlier replaced marker survives global opening. last_lost_at
is never a gap end or recovery receipt.

### MC/DC for the two binding conflict decisions

Each decision is `A and B`, with safe comparisons even for the absent lookup:
A = existing mapping is not None; B = existing mapping differs from candidate.
For the first guard the mapping is ref → logical stream; for the second it is
logical stream → ref. The same candidate table supplies these pairs:

| Scenario | A | B | Reject |
| --- | --- | --- | --- |
| New ref and new stream | False | True (None differs) | False |
| Exact duplicate registration | True | False | False |
| Existing ref mapped to another kind/WHAT/WHERE | True | True | True (first guard) |
| Existing stream mapped to a new ref | True | True | True (second guard) |

For each guard, new versus conflicting mapping independently changes A with B
held True; duplicate versus conflicting mapping independently changes B with A
held True. Other guard does not cause rejection in the selected passing pairs.
Tests: test_staged_binding_bijection_table and canonical multiroom duplicate case.
Other decisions are sequential single-condition guards.

Final fresh mutation: 335 generated, 215 killed, 120 reviewed equivalent generic
error prose; zero errors/timeouts/skips/untested/interrupted. All 14 semantic seeds
killed with clean 55-test baseline. Initial non-equivalent survivors exposed missing
zone-copy and opening-equality tests, now covered without changing correct source.
Exact diffs/proofs: [QUEUE_LOSS_MUTANTS.md](QUEUE_LOSS_MUTANTS.md). Scope 33 modules.

## Integration obligations

This is value mechanics, not the overflow controller or schema. Future staging /
writer owner must persist a bijective mapping before or atomically with markers,
keep refs stable across restarts/generations, and not reassign refs while retained
history can use them. Constructing a binding does not establish that durability.
Unknown/uncommitted mapping cannot certify complete history.

8 KiB reservation derives from the existing normalized projection cap. Actual
canonical marker bytes are measured exactly, draw from that reservation and must
not be charged twice. Ordinary stream markers count additionally until replaced;
controller must merge ranges and reclaim markers in its budget accounting.
No new quota or arbitrary identifier truncation is introduced.

Markers do not drop a pending item, reconcile an in-flight lease, acknowledge a
boundary, recover a baseline or close the global epoch. Invalid coordinator orders
outside the existing projection numeric domain reject before producing metadata;
no range is silently normalized. Live current/buffer/observers remain unchanged.
