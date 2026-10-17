# Process continuity gate through orderly stop

Owning contract: planning Layer 0 §4.4 at `9b93c16`. This slice joins the
existing durable startup opening, intake-based closure, accounting drain and
orderly observation stop inside `StartupInterruptionGate`.

The gate permits drain only after a matched durable interruption closure, at
an instant no earlier than that closure. It
freezes the supplied accounting inventory at a final instant, refuses
historical reads during drain, and dispatches the stop only after the inventory
issues its all-written proof. It publishes the stop only after matched writer
settlement. An uncertain post-COMMIT result is reconciled by retrying the same
stop operation; the proof is checked again before retry. The next startup
consumes the stored stop atomically with its new interruption opening.

This is a process-local gate. `CompleteIntakeEvidence` still comes from a
caller-supplied collector: no HA adapter proves that its staged binding set
matches the active Layer 2 `ReadBinding` inventory, that it was freshly read
from HA, or that source health belongs to the active generation. The gate
freezes this accounting inventory, but there is no real HA producer admission
owner to attest complete registration or shutdown ordering. It does not yet
publish a full historical result or compose other gap scopes.

## Five-method evidence

| Technique | Cases |
|---|---|
| Decision table | No closure rejects drain; durable closure permits it; no drain rejects stop; all-written proof permits stop; uncertain COMMIT retains uncertainty and exact retry reconciles it; settled stop rejects a second dispatch. |
| Boundary value analysis | Before versus after closure COMMIT; a drain instant before the closure or with malformed text rejects; the instant drain starts closes reads, including an interval wholly before the drain; stop becomes visible only after its matched settlement. |
| MC/DC | Durable closure independently controls drain; frozen inventory and all-written proof independently control stop dispatch; current attempt and matched completion independently control publication; drain state independently closes history reads. |
| Property-based testing | Ten generated historical intervals on either side of the drain boundary are rejected after the drain starts, seed 3145. Existing stop properties check generated watermark boundaries. |
| Mutation testing | Four new semantic mutants allow drain before closure, move drain before the closure instant, permit a historical read during drain, or forget durable stop publication; all are killed. The 15 earlier process-gap mutants remain killed. |

The temporal boundary regression failed before the gate rejected a drain
instant preceding the durable closure. Full V3 suite: 2,403 passed, seed
3145; process-gap mutations 19/19 killed. Ruff, format,
mypy on 61 sources, and diff check passed. No live HA test ran.
