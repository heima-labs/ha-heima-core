# RC-1a-FIX verification limit

The system hook regression stages an authored Reaction, then supplies a newly
invalidated Reaction through the runtime's current invalidation set. It verifies
that the system transaction appends a disabled authority head, and that first
start appends none. The fixture retains the Room: removing it also removes the
owner of an authored Opening, so Layer-2 topology staging stops before the
system commit hook. Room removal with authored consumers belongs to RC-3 holds.

The Room answer tests cover changed and unchanged editable fields, a recorded
default, preservation of a prior recorded default, and a later HA floor change.
A generated floor property checks preservation across unrelated name edits.
The invalid-answer test checks the whole warning projection. Bootstrap uses the
same Room diagnostic collection and logs each diagnostic after restaging.
