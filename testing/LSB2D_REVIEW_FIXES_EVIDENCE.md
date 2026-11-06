# LSb-2d — review corrections

D-LS-6 gives every state/event stream an id from only `[kind, fact_type,
where.key]`. The exact `state.`/`event.` prefix and canonical SHA-256 digest are
asserted across all active bindings. The first tracked Person replaces the
untracked presence producer with a Fusion: an integration test commits the swap,
runs a cycle, reopens the same SQLite store, and checks that the one durable
`presence.household` binding retains its ref. Relocation still changes the key
and ref. Terminal and bootstrap-orphan bindings use the same identity function;
provenance remains in the terminal fact, not in its loss-stream ref.

Terminal keys now come once from old/new composed state claims in
`Layer2CutoverPlan`. Tests cover removal, relocation, retained claims, a removed
Layer-4 resolver claim, and no terminal for a producer replacement at the same
key. `Layer2ProducerImpact` no longer carries a second terminal set. The plan
requires both composed claim tuples; `changed_actuators` and startup latest
headers have no implicit empty default.

Casa retention compares resolver id and execution fingerprint. A semantic-only
upstream change keeps the baseline and gap; a changed fingerprint drops them.
The swap test observes the instant of the cutover before the next cycle can
advance its episode baseline.

C-08: the first mutmut preflight stopped on that asynchronous test race, before
collecting mutant results. After the test fix, one completed run on `_stream_ref`,
`terminal_loss_binding`, `plan_layer2_cutover` and `retain_unimpacted` generated
102 mutants: 98 killed, 4 survived, 0 message-only. All four survivors are on
pre-existing lines outside LSb-2d (old resolver loop control and Layer-2 fusion
set branches); no changed-line survivor remains. No second completed run.

The isolated V3 lab store was not opened here. An existing V3 lab store with the
older family-prefixed refs needs its `loss_stream_bindings_v1` cleared once before
reuse, as D-LS-6 specifies (V3-CLEAN-START). The fresh-store restart test does
not exercise that administrative cleanup.
