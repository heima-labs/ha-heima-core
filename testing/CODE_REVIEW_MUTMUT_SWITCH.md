# Mutmut switch (review queue item 2)

Mutation scope is selected by mutant-name pattern at run time; source generation
covers all 268 V3 Python modules. The 197 hand-written runner scripts and the
`mutation_result` helper/tests were removed. Historical evidence is unchanged.

`mutmut run 'custom_components.heima.v3.contracts.timing*'`: 149 generated,
91 killed, 40 survived, 18 not checked; this exploratory wide scope was not
reviewed because no decision logic changed in this tooling slice. Within it,
`Window.__post_init__` and `Window.canonical_bytes`: 12 generated, 12 killed,
0 message-only survivors, 0 other survivors. A repeat narrow run generated no
new files, then stopped on an intermittent clean-suite recovery test before
mutation; its result is not counted as validation. The ordinary full V3 suite
with seed 3145 passed 4,792 tests. No production behavior changed.
