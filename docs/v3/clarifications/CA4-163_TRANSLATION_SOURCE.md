# CA4-163 Reaction descriptor label source — resolved by CA4-164

Planning commit `3d961e32` (CA4-164) closes this clarification. Layer 5 §4.2
and Layer 8 §12 make `reaction_descriptor.<reaction_descriptor_id>.label` the
authoritative key in the versioned core translation resources (`en` source,
`it` shipped). It is not a `RegisteredReactionDescriptor` field and does not
enter a semantic fingerprint.

The resource test requires a non-empty label for every registered descriptor
in every shipped locale, unique per locale. Layer 2 §2.7 uses the translated
label and the subject `LocationKey` as the composed collision key. Rendering
uses that label plus the subject's effective name. A presentation-only
collision after a core upgrade produces a diagnostic to resolve with an
explicit name; it never invalidates the Reaction.

Implementation remains pending until the real Layer-5 Reaction catalog and
Layer-8 core resource owner exist. Planning is read only.
