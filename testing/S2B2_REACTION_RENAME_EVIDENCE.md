# S2b-2 — Reaction display names

## Contract and implementation

Layer 5 §4.2 and Layer 2 §2.7: `display_name` is presentation metadata in the
Layer-5 archive/catalog. The direct payload accepts an optional name. A successor
`rename` edit carries only `{display_name: str | null}` and checks the exact active
base and expected object fingerprint. It creates a composed and Layer-5 generation,
while retaining the archived configuration, plan fingerprint, configuration
generation, authority and pending jobs. A `replace` remains a revalidation that
creates a configuration successor. The HA entity feed reads the catalog name.

Staging validates trimmed NFC length and compares explicit names after casefold.
Composed names collide by descriptor label and stable subject key in every shipped
locale. Where the subject has a stable explicit Room name, explicit names are also
compared with the rendered composed name. Live HA names are not read for collision
checks. Existing archives without the optional metadata retain their original bytes
on an unchanged restage.

## Behavioral evidence

- Rename commit: empty impact, unchanged configuration and plan fingerprint, one
  SQLite configuration generation, unchanged authorized mode, updated catalog/HA
  entity name, and name retained after same-store restart.
- Duplicate composed and explicit names reject; explicit names use trim, NFC and
  casefold. Explicit and stable composed names also collide. A composed name may
  exceed the explicit 64-character limit. An empty, overlong, or wrongly typed
  explicit name reports the typed field error.
- A saved archive without `display_name` restages byte-identically and can then
  be renamed. An unnamed replacement payload retains the existing catalog name;
  a later unrelated Layer-5 addition retains its configuration generation id.
- Existing two-Reaction fixtures now supply distinct explicit names, including the
  isolated lab scenario. The archive-backed entity fixture exercises catalog reads.
- Decision table: unnamed unique, unnamed duplicate, distinct explicit, normalized
  explicit duplicate, rename and invalid name have separate behavioral cases.
  Boundary cases cover blank, 64 and 65 characters. A Hypothesis property checks
  casefold collisions over 20 generated names. The changed compound restage decision
  has replacement, rename, saved-generation and ordinary-add cases in the successor
  tests; each branch can change the outcome independently.

## Gates

`bash scripts/v3_gates.sh CA4-180`: 5,330 tests passed; Ruff format/check, mypy
(310 source files), economy and diff check passed. CA4-180/S5 remains uncovered:
proposal/adoption UI is a later slice. CA4-164 has no numbered scenarios.

C-08: one completed `mutmut run` on 360 generated mutants selected by changed
source lines in `stage_routine_reactions` and `restage_routine_reactions`:
256 killed, 104 survived on the pre-triage code. Triage found 16 message-only
survivors; typed staging-error mutations are excluded by C-08, and `cast` changes
are runtime no-ops. Behavioral survivors exposed the missing explicit/composed
collision and old-archive tests, plus a redundant rename branch. The focused
tests above were added and the branch removed. The rename lookup was consolidated
to one map. The count is the pre-triage run; no second broad mutation run was made
under C-08. Typed errors are covered by full error tuples and payload pointer
fuzz tests under the C-08 exception.
