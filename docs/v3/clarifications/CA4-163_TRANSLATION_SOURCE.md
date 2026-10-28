# CA4-163 Reaction descriptor label source

Layer 2 §2.1 and CA4-163 require a Reaction's composed name to render the translated descriptor label plus the subject's effective name. The collision key uses the translated descriptor label and the subject `LocationKey` in every shipped locale. Layer 5 §3.2's `RegisteredReactionDescriptor` lists semantic and behavioral fields but no presentation label or translation key. The implementation has no Layer-5 Reaction stager or shipped descriptor-label catalog yet.

**Question for the product/spec owner:** Which versioned, shipped source supplies each Reaction descriptor's `en` and `it` label for staging collision checks and later rendering? Should it be a key derived from `reaction_descriptor_id`, an explicit field on the registered descriptor, or a separate core translation catalog? The choice must keep live subject names out of collision admission and semantic fingerprints.

No rejected alternative in `IMPLEMENTATION_DECISIONS.md` settles this label-source contract. Opening composition already uses a shared `en`/`it` source; its approach cannot determine Reaction descriptor labels without an authoritative catalog. Continue independent C1 work while this remains open. Planning is read only.
