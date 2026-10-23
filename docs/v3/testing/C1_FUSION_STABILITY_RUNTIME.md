# C1 Fusion stability runtime core — 2026-10-23

Contract: planning `0ca57a3`, Layer 2 §5.2. Pure per-rule ephemeral state
tracks one pending value dwell or unavailable grace with an elapsed due,
token and generation. The caller supplies the latest raw candidate and last
actually committed output. A same-value candidate retains its original
deadline; a valid deadline publishes only a freshly recomputed candidate.
Unavailable evidence cancels dwell. Grace retains the last available fact
until its deadline, then commits one current unavailable fact if still
unavailable. Returning evidence cancels grace. Same-value epistemic changes
use the full Layer-0 `FactChangeFingerprint` and commit without new dwell.

Five-method evidence:

- **Decision table:** instant true, delayed false, repeat, return, different
  value, unavailable with/without grace, fresh return, valid/stale callback.
- **Boundaries:** before/at due, no prior fact versus prior available fact,
  zero elapsed versus positive Window, current versus old generation/token.
- **MC/DC:** availability, prior committed availability and grace setting
  independently control retention; value equality and fingerprint equality
  independently select no write versus immediate epistemic update.
- **Property based:** generated start instants show repeated candidates keep
  the same due time.
- **Mutation:** four selected mutants killed: accepting a stale callback,
  skipping grace, restarting dwell and ignoring same-value epistemic change.

Focused 8 and full V3 3,459 passed with seed 3145 and the session-local
Hypothesis no-deadline profile; Ruff lint/format, mypy 154 sources and diff
check passed. Layer-0 `AtJob` adapter, targeted DAG reevaluation and active
generation composition remain open.
