# CA4-204a mutation check

C-08 scope: changed decision branches in `compute_physical_evidence`. The selected
`mutmut run 'custom_components.heima.v3.runtime.physical_evidence_formula.x_compute_physical_evidence*' --max-children 4`
generated 158 mutants: 117 killed, 24 message-only survivors, 17 other survivors.
The preflight used the focused physical-evidence and Room-generation tests after
a broad preflight hit an unrelated active-cycle timing failure. The temporary
mutation test selection was restored after the run.

Manual checks after adding decision tests killed six behavioral survivors:
`34` (later available group), `66`/`67` (conflict blocks continuation),
`68` (later immediate True after conflict), and `127`/`128` (exact required
quorum and false threshold). Each targeted `MUTANT_UNDER_TEST` test run failed
on the expected assertion; the unmutated focused file passed 74 tests.

Remaining 11 non-message survivors: `54`, `57`, `59`, `61` substitute `None`
for a false-initialized flag, which has identical truth behavior here; `154`
mutates only a `cast` type argument. `21`, `74`, `76`, `79`, `80`, `92` mutate
unchanged lines outside C-08's changed-line scope.
