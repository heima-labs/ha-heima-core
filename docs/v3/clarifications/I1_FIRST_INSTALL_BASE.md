# I1 first-install websocket base and object queries — resolved by CA4-167

Planning commit `4d89c24f` fixes the base as `str | None`: `None` exactly when
no manifest is active. The base is compared on every apply, including an empty
impact record. Every `objects/list|get` result carries
`composed_generation_id: str | None`; without a manifest, list returns no
objects and get returns ordinary not-found with a null generation id. There
is no synthetic initial manifest or new error code. The original question
below records the pre-decision gap.

Layer 8 §11 says first-start steps are ordinary change sets, with each step
applied separately. Layer 8 §6.2 declares `ChangeSet.base_composed_generation_id:
str`; §6.3 repeats that type in `ChangePreview`; §6.4 compares it with the
active generation. Layer 0 §4.7 declares the first manifest's
`previous_composed_generation_id: str | None`, and storage has no synthetic
initial manifest. Layer 8 §13 specifies `objects/list|get` over the active
generation but gives no response when none exists.

**Decision needed:** Before the first manifest, what exact base value does a
websocket client send for preview/apply, and what does `objects/list|get` return
to an administrator? If the base is absent, should Layer 8 change the `ChangeSet`
and `ChangePreview` field to `str | None`, or is a specified sentinel intended?
For `objects/get`, should a missing active generation be distinguished from a
missing object in an active generation?

This blocks the fresh-install query and first apply paths of I1b–I1d. The
authenticated `session` command is implemented for a fresh install; it does
not manufacture an active manifest. Planning remains read only.
