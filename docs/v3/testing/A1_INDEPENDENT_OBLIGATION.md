# A1: fact-only cycle cannot omit an independent obligation

Date: 2026-10-19. Authority: planning Layer 0 §§4.1, 4.4, 4.6 and the
Layer 1 `HouseFact` contract; see `LAYER01_CYCLE_OWNER_HANDOFF.md`. This is
one corrective slice of A1 in `DEVELOPMENT_PLAN.md`, not complete A1.

Before the fix, an independent `audit` item registered in the shared
`AccountingInventory` before, between or after two fact admissions was left
pending while `LossFreeCycleOwner.seal` accepted the fact-only batch. The new
regression failed in all three positions with `DID NOT RAISE RuntimeError`.
The same omission was possible after seal but before dispatch. The owner now
records the inventory sequence at construction and refuses seal or dispatch
when the total accepted sequence differs from the number of obligations it
owns. `AccountingInventory.register` allocates monotonically, so any foreign
registration in this interval necessarily changes that count. No SQL attempt
or queue acknowledgement follows the refusal. The independent item remains
pending for a future owner that actually writes its audit payload.

| Decision table row | Extra obligation | Time | Expected |
| --- | --- | --- | --- |
| 1 | No | Before seal or dispatch | Existing loss-free fact path remains eligible |
| 2 | Audit | Before first fact | Seal refuses |
| 3 | Audit | Between facts | Seal refuses |
| 4 | Audit | After last fact | Seal refuses |
| 5 | Audit | After seal, before dispatch | Dispatch refuses |

Boundary values are zero versus one independent obligation and insertion at
every boundary of a two-fact cycle. The existing zero/one fact tests continue
to check the separate empty-cycle refusal. The new guard has one atomic
predicate, so MC/DC has no compound decision to decompose; rows 1–5 show the
false/true outcomes. A Hypothesis test varies one to five facts and the
insertion position, asserting no marker is written and the obligation stays
pending. The original count property still verifies the no-audit path.

Verification: 15 focused tests passed; full V3 suite 2,663 passed with seed
3145. Ruff lint and full format passed on 205 files, mypy on 76 source files,
`git diff --check` passed. Five targeted mutation scripts killed their mutants:
the original overflow/loss/ack mutations and two new mutations omitting the
seal/dispatch guard. The mutation harness required the unmodified baseline to
pass and a pytest assertion failure to count a kill. No HA live run, process
kill or planning/V2 edit was made.

Remaining A1 work: admit event facts through an authenticated producer path,
account append-positioned and independent audit with its real write, handle
empty cycles, and derive the complete producer inventory from a validated
active composition. This guard issues no producer, intake, coverage, watermark
or gap-closure proof. A2 still owns durable loss/validity composition.
