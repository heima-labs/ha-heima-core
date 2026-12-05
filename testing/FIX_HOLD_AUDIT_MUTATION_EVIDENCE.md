# FIX-HOLD-AUDIT mutation scope

`mutmut run` with two function-name globs generated 72,868 project mutants and
started the global queue. It was interrupted after 384 attempts. The two target
functions' results were then triaged: 181 killed, 76 survived, one not checked.
All 76 survivors change existing fact-field projection or source metadata lines
outside this slice. No survivor changes the new construction or blocker branches.
The unchecked mutant changes `<` to `<=` when assigning an already equal earliest
instant; both yield the same state and are equivalent.

Decision table covered: successful construction and admission; ValueError and
TypeError construction failures; admission False with one claim diagnostic; repeat
failure on a stream; failure on a second stream. Boundary: equal operation-specific
audit status versus a different channel. A generated offset across earlier, equal,
and later instants checks that the owner retains the minimum blocker and one gap
per stream. The compound earliest-time decision has None, later, and earlier
cases; equal is observationally the same assignment.
