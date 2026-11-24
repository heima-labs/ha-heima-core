# D2 SUG-1 mutation evidence

2026-11-24. C-08 scoped to the MT2 decision functions in
`runtime/configuration_suggestions.py`. The temporary `pyproject.toml` mutmut
scope was restored after the run.

`mutmut run` then `scripts/v3_mutmut_triage.py` reported 201 killed, one timeout,
six survived, and zero message-only mutants. The timeout changes `_next_id`'s
suffix loop into a nonterminating loop when the first candidate is taken.

The six survivors are equivalent for a `Person` value. Mutants 158, 162, 163
change the `kind` argument of `encode_layer2_definition` from `"person"` to
`None`, `"XXpersonXX"`, or `"PERSON"`. That encoder branches only for `"sensor"`;
each value encodes the same `Person` dataclass. Mutants 190, 194, 195 make the
same substitutions for `object_definition_fingerprint`. It branches for
`"reaction"` and `"guard_profile"`, then calls the same Layer 2 encoder. The
resulting definition image and SHA-256 fingerprint are unchanged.

The unscoped baseline failed on an unrelated Fusion callback test under mutmut's
trampoline; the final run selected only MT2 decisions and its focused tests.
