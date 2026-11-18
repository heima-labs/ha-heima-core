# I7f — CA4-195 safe direction and home-found form fixes

Planning HEAD: `e50b720e`. The home installation was not accessed or changed.

## Behavior

- The registered `light_state.power_off.safe_direction.v1` validator accepts only the complete power-off-only light target. Compiled routine members derive `safe_direction` or `default` at staging and archive reload without changing stored Layer-5 data.
- The required guard set is the union of member requirements. All-off bundles can use a profile without occupancy; power-on or mixed bundles reject such a profile with `invalid_value` at `/guard_profile_id`. An occupancy binding, when present, remains exact and still vetoes at admission. Guardless due decisions omit the occupancy value from their delay signature and still pass through common hold, ownership and action-guard admission.
- A Formula compiler's plain `ValueError` or `TypeError` is a typed `invalid_value` staging error at `/strategy/configuration`. In this commit the wrap also replaced a compiler's own `StagingFailure` (a `ValueError` subclass); I7f-r (`2c0b75e9`) restores its code, path, params and `fusion_rule` identity.
- Panel numeric fields re-enter as numbers after clearing. Draft Cancel clears validation alerts, and a guard profile can remove or restore its occupancy binding. The en/it label and bundled panel were rebuilt.

## Verification

- `bash scripts/v3_gates.sh CA4-195`: 5,656 V3 tests passed; Ruff format/check, mypy (323 files), economy, diff and spec coverage passed. Coverage marks S1–S8 and S11; only S9, S10 and S12 are uncovered.
- `frontend/` Node suite: 40 passed.
- An existing occupancy-bound home archive restage regression remains covered. New tests exercise due-boundary admission and hold release, a return before due, unavailable room occupancy, bound occupancy veto, variant derivation and required-set rejection, typed Formula errors, and panel behavior.
- C-08 selected-function run: 193 killed, 14 survived. Three survivors identified a redundant service-selection branch in variant reconstruction; that branch was removed. The focused rerun of `compiled_light_variant` killed 43 mutants and left four `typing.cast` argument changes, which have no runtime effect. Of the other initial survivors, six alter pre-existing trigger comparisons outside this slice, and one changes a guard lookup whose result is ignored by the following guardless branch. No survivor changes the new required-set union or guardless admission behavior. The mutmut sandbox needed the current `frontend/` tree and `rsync --delete` of tests because its old copy included a removed CA4-194 test; this was temporary and did not change tracked configuration.

## Limits

- S9: identical-safe-target coalescing is not implemented in this slice.
- S10: there is no translation registration API; the one frozen light translation follows the existing delay-permission pattern.
- S12: presence simulation is not implemented.
- CA4-194b, ambient-dark self-illumination, and home deployment remain separate work.
