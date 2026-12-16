const axis = (slot, scopes) => ({slot_id: slot, partition_id: 'boolean.v1',
  value_kind: 'categorical', legal_subject_scopes: scopes,
  buckets: [true, false].map(value => ({kind: 'boolean', value,
    label_key: `when.${slot}.${value}`})),
  producer_requirement: {fact_type: `${slot}.active`, value_contract: {kind: 'boolean',
    vocabulary: null, canonical_unit: null, schema_id: null},
    location_kinds: slot === 'privacy' ? ['room'] : ['casa'], slot: null,
    device_classes: [], fusion: null}});

const envelope = {axes: [], supported_cells: [{axis_values: [], support: null, calibrated: null}]};

export const ROUTINE = {
  object_kind: 'reaction', object_id: 'kitchen', fingerprint: 'fingerprint-kitchen',
  definition: {reaction_id: 'kitchen', reaction_descriptor_id: 'routine.actuation_bundle',
    reaction_descriptor_version: '1', display_name: 'Kitchen lights', group_label: null,
    subject: {scope: 'room', room_id: 'kitchen'},
    canonical_descriptor_configuration: {trigger: {kind: 'state_transition'},
      guard_profile_id: 'kitchen_guard', canonical_envelope: envelope,
      bundle: [{actuator_id: 'ceiling', controlled_channel: 'power',
        parameters: {power: true}}]}},
  descriptor: {reaction_descriptor_id: 'routine.actuation_bundle', version: '1',
    permitted_direct_envelope: envelope,
    optional_direct_axes: [axis('quiet_hours', ['room', 'zone', 'casa']),
      axis('privacy', ['room'])]},
};
