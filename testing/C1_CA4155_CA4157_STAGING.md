# C1 CA4-155/157 staging and Formula declaration boundary

Planning `aa8ed5b` was read only. Layer 1 §3 and Layer 2 §§2.3, 2.9, 4,
5.3, 9 own this slice. CA4-154 Mapping staging/decoder behavior was already
implemented and remains covered by the V3 suite. CA4-155 adds exact structured
schema identity for the two core household claims, validates their closed
value constructors and rejects all structured Fusion inputs. CA4-157 rejects
empty calendar classifiers at their staging boundary and during archived
Calendar restage. CA4-156's two numeric output declarers are pure inputs to
the upcoming Formula registry migration.

Regression-first evidence: the new empty-classifier test failed because no
exception was raised; archived empty Calendar data failed late with a generic
categorical-vocabulary error. The four-kind contract test failed on the absent
`schema_id` parameter; structured Direct/Precedence tests failed to reject;
candidate staging allowed a Direct Fusion from `household.guest_stay`; all
eight wrong-field household value cases were accepted. The new declarer test
failed to import its two functions. Each then passed after implementation.

Decision table: Mapping boolean/categorical cases remain admitted, invalid
Mapping sets rejected; Calendar nonempty accepts and empty rejects; the
household claims carry distinct structured schema IDs; every non-Formula
strategy rejects structured input; both numeric Formula declarers return
their configured output and hysteresis requires a `None` self slot. Boundaries:
empty versus one Calendar category, exact versus missing structured schema
ID, and canonical versus duplicate/out-of-order guest rooms. MC/DC: each
FactValueContract kind independently requires only its own field; the
structured-input gate changes Direct and Precedence admission while the
strategy stays fixed; hysteresis self-slot presence changes declaration.
Existing Hypothesis properties for canonical categorical vocabulary and
Calendar classification remain green. Four temporary source mutants were
killed and restored: permit empty Calendar, permit structured Fusion, skip
guest active type, and forget the hysteresis self slot.

Focused staging tests: 110 passed; full V3 suite: 3,853 passed, seed 3145,
with two benign rewrite warnings. Ruff lint, mypy 193 sources and focused
format passed outside the two previously committed Fusion format-drift files;
diff check passed. No live HA test, push, merge or planning edit.
`RegisteredFormula`/DAG still needs CA4-156 integration; composed impact and
consumer diagnostics still need downstream work.
