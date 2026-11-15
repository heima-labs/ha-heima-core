export const formKinds = Object.freeze({
  house: ['room'],
  devices: ['sensor', 'actuator', 'fusion_rule'],
  people: ['person'],
  automations: ['guard_profile', 'reaction'],
});

const identityField = Object.freeze({
  room: 'room_id', sensor: 'sensor_id', actuator: 'actuator_id',
  fusion_rule: 'fusion_id', person: 'ha_person_id',
});

export const numericNullableFields = Object.freeze(['to_true', 'to_false',
  'unavailable_grace', 'maximum_delay_seconds', 'minimum_delay_seconds',
  'seed_delay_seconds', 'hold_duration', 'support']);

export function ownerLayer(kind) {
  return kind === 'reaction' || kind === 'guard_profile' ? 'layer5' : 'layer2';
}

export const HYSTERESIS = 'numeric.hysteresis_condition.v1';

export const formVariants = Object.freeze({sensor: ['numeric'], fusion_rule: ['hysteresis']});

export function ambientDarkBinding(subject) {
  return {capability_id: 'ambient_dark', version: '1', fact_type: '',
    where: {scope: 'room', room_id: subject?.room_id ?? ''}};
}

export function addAmbientDark(payload) {
  if (payload.bindings.some(binding => binding.capability_id === 'ambient_dark')) return payload;
  const result = structuredClone(payload);
  result.bindings.unshift(ambientDarkBinding(result.subject));
  return result;
}

export function newPayload(kind, descriptor, variant = null) {
  const room = {scope: 'room', room_id: ''};
  if (kind === 'sensor' && variant === 'numeric') return {
    sensor_id: '', entity_id: '', where: room, fact_type: '', unit: 'lx'};
  if (kind === 'fusion_rule' && variant === 'hysteresis') return {
    fusion_id: '', formula_id: HYSTERESIS, input: {fact_type: '', where: room},
    configuration: {source_unit: 'lx', direction: 'below', entry_threshold: 20, exit_threshold: 40},
    produces: ''};
  switch (kind) {
    case 'room': return {room_id: '', ha_area_id: null, display_name: '', floor: 0, enclosure: 'interior'};
    case 'sensor': return {
      sensor_id: '', entity_id: '', where: room, fact_type: '', mapping: {on: true, off: false},
      default: false, physical_evidence_admission: 'immediate', correlation_group: '',
      recovery_observation: 'observed',
    };
    case 'actuator': return {
      actuator_id: '', entity_id: '', where: room,
      hold_duration: 1800,
      channels: [{controlled_channel: 'on_off', channel_kind: 'light',
        observable_state_contract_id: 'light_state_v1', actuation_adapter_id: 'ha_light_v1',
        hold_scope: 'channel'}],
    };
    case 'fusion_rule': return {
      fusion_id: '', inputs: [{fact_type: '', where: room}],
      configuration: {bindings: [{input_index: 0, role: 'primary', true_weight: 1,
        false_weight: 1, required_for_false: true}], true_threshold: 1, false_threshold: 1},
      where: room, stability: {to_true: null, to_false: null, unavailable_grace: null},
    };
    case 'person': return {ha_person_id: '', household_role: 'resident', ha_user_id: null};
    case 'guard_profile': return {subject: room, bindings: [{capability_id: 'occupancy',
      version: '1', fact_type: 'occupancy', where: {scope: 'casa', room_id: null},
      pass_value: 'present'}]};
    case 'reaction':
      if (!descriptor) return null;
      return {
        reaction_descriptor_id: descriptor.reaction_descriptor_id,
        reaction_descriptor_version: descriptor.version,
        display_name: null,
        subject: room,
        trigger: {kind: 'state_transition', fact_type: 'occupancy', where: structuredClone(room),
          from_value: 'absent', to_value: 'present'},
        canonical_envelope: structuredClone(descriptor.permitted_direct_envelope),
        bundle: [{actuator_id: '', controlled_channel: 'on_off',
          action_intent: descriptor.legal_action_intents[0], parameters: {power: true}}],
        guard_profile_id: '', timing_path_id: null, maximum_delay_seconds: null,
      };
    default: return null;
  }
}

export function makeEdit(kind, objectId, payload) {
  return {owner_layer: ownerLayer(kind), object_kind: kind, object_id: objectId,
    operation: 'add', expected_fingerprint: null, payload};
}

export function unwrap(value) {
    if (Array.isArray(value)) return value.map(unwrap);
    if (value === null || typeof value !== 'object') return value;
    if (Object.hasOwn(value, '$fields')) return unwrap(value.$fields);
    if (Object.hasOwn(value, '$map')) return Object.fromEntries(
      value.$map.map(([key, item]) => [key, unwrap(item)]));
    if (Object.hasOwn(value, '$set')) return value.$set.map(unwrap);
    if (value.$type === 'PreparedPayload') return unwrap(value.value);
    return Object.fromEntries(Object.entries(value).map(([key, item]) => [key, unwrap(item)]));
}

export function savedPayload(kind, definition) {
  const fields = definition.$fields;
  if (kind === 'reaction' || kind === 'guard_profile') {
    const config = kind === 'reaction' ? definition.configuration : definition.definition;
    const starter = newPayload(kind, kind === 'reaction' ? {
      reaction_descriptor_id: config.reaction_descriptor_id,
      version: config.reaction_descriptor_version,
      permitted_direct_envelope: config.canonical_envelope,
      legal_action_intents: [config.bundle[0]?.action_intent],
    } : null);
    const payload = Object.fromEntries(Object.keys(starter).filter(key =>
      Object.hasOwn(config, key)).map(key => [key, structuredClone(config[key])]));
    if (kind === 'reaction') for (const key of ['minimum_delay_seconds', 'seed_delay_seconds']) {
      if (Object.hasOwn(config, key)) payload[key] = config[key];
    }
    if (kind === 'reaction') payload.display_name = definition.display_name ?? null;
    return payload;
  }
  const row = unwrap(fields);
  if (kind === 'room' || kind === 'person') return row;
  if (kind === 'sensor' && row.sensor_input.unit_contract) return {
    sensor_id: row.sensor_input.read.sensor_id,
    entity_id: row.sensor_input.read.binding.entity_id,
    where: {scope: row.where.scope, room_id: row.where.room_id},
    fact_type: row.fact_type,
    unit: row.sensor_input.unit_contract.canonical_unit,
  };
  if (kind === 'fusion_rule' && row.strategy.formula_id === HYSTERESIS) return {
    fusion_id: row.fusion_id, formula_id: HYSTERESIS,
    input: {fact_type: row.inputs[0].fact_type,
      where: {scope: row.inputs[0].where.scope, room_id: row.inputs[0].where.room_id}},
    configuration: row.strategy.configuration,
    produces: row.produces,
  };
  if (kind === 'sensor') return {
    sensor_id: row.sensor_input.read.sensor_id,
    entity_id: row.sensor_input.read.binding.entity_id,
    where: {scope: row.where.scope, room_id: row.where.room_id},
    fact_type: row.fact_type,
    mapping: row.sensor_input.interpretation.mapping,
    default: row.sensor_input.interpretation.default,
    physical_evidence_admission: row.physical_evidence_admission,
    correlation_group: row.correlation_group,
    recovery_observation: row.recovery_observation,
  };
  if (kind === 'actuator') return {
    actuator_id: row.actuator_id, entity_id: row.entity_id,
    where: {scope: row.where.scope, room_id: row.where.room_id},
    hold_duration: row.hold_duration?.seconds ?? null,
    channels: row.channels,
  };
  if (kind === 'fusion_rule') return {
    fusion_id: row.fusion_id,
    inputs: row.inputs.map(input => ({fact_type: input.fact_type,
      where: {scope: input.where.scope, room_id: input.where.room_id}})),
    configuration: row.strategy.configuration,
    where: {scope: row.where.scope, room_id: row.where.room_id},
    stability: Object.fromEntries(['to_true', 'to_false', 'unavailable_grace'].map(key =>
      [key, row.stability[key]?.seconds ?? null])),
  };
  return null;
}

export function savedEdit(current, operation, payload = null) {
  return {owner_layer: ownerLayer(current.object_kind), object_kind: current.object_kind,
    object_id: current.object_id, operation, expected_fingerprint: current.fingerprint,
    payload: operation === 'remove' ? null : payload};
}

export function reactionRenameEdit(current, name) {
  return {owner_layer: 'layer5', object_kind: 'reaction', object_id: current.object_id,
    operation: 'rename', expected_fingerprint: current.fingerprint,
    payload: {display_name: name === '' ? null : name}};
}

export function objectIdFor(kind, payload, requestedId = '') {
  return identityField[kind] ? payload[identityField[kind]] : requestedId;
}

export function setPayloadField(payload, path, raw) {
  const result = structuredClone(payload);
  const parts = path.slice(1).split('/');
  let parent = result;
  for (const part of parts.slice(0, -1)) parent = parent[part];
  const key = parts.at(-1);
  const previous = parent[key];
  parent[key] = typeof previous === 'boolean' ? raw === 'true'
    : typeof previous === 'number' ? raw === '' ? null : Number(raw)
      : previous === null ? raw === '' ? null : numericNullableFields.includes(key) ? Number(raw) : raw
        : raw;
  if (key === 'scope' && Object.hasOwn(parent, 'room_id')) {
    if (raw === 'casa') parent.room_id = null;
    else if (raw === 'room' && parent.room_id === null) parent.room_id = '';
  }
  if (parts[0] === 'subject' && result.trigger) {
    result.trigger.where = structuredClone(result.subject);
  }
  if (path === '/timing_path_id') {
    if (raw) {
      result.minimum_delay_seconds ??= null;
      result.seed_delay_seconds ??= null;
      result.trigger.from_value = 'present';
      result.trigger.to_value = 'absent';
    } else {
      result.timing_path_id = null;
      delete result.minimum_delay_seconds;
      delete result.seed_delay_seconds;
      result.maximum_delay_seconds = null;
    }
  }
  return result;
}

export function putEdit(edits, edit) {
  const key = item => [item.owner_layer, item.object_kind, item.object_id].join('\0');
  return [...edits.filter(item => key(item) !== key(edit)), edit]
    .sort((left, right) => key(left) < key(right) ? -1 : key(left) > key(right) ? 1 : 0);
}

export function changeSet(base, edits) {
  return {base_composed_generation_id: base, edits};
}

export function commonGeneration(responses) {
  const generation = responses[0]?.composed_generation_id;
  if (generation === undefined || responses.some(response =>
    response.composed_generation_id !== generation)) {
    throw new Error('Inconsistent object query generation');
  }
  return generation;
}

// An error bound to another object (its CA4-180 reference) never sits beside this form's fields.
export function foreignError(error, own) {
  return error.object_kind !== own.kind || error.object_id !== own.id;
}

export function fieldErrors(errors, path, own) {
  return errors.filter(error => !foreignError(error, own) && error.field_path === path);
}

// Pointers the form renders an error slot for; the descriptor-provided envelope is opaque.
export function renderedPointers(payload, prefix = '', pointers = new Set()) {
  for (const [key, value] of Object.entries(payload)) {
    const path = `${prefix}/${key}`;
    pointers.add(path);
    if (key === 'canonical_envelope' || value === null || typeof value !== 'object') continue;
    if (Array.isArray(value)) {
      value.forEach((item, index) => {
        pointers.add(`${path}/${index}`);
        if (item !== null && typeof item === 'object') renderedPointers(item, `${path}/${index}`, pointers);
      });
    } else renderedPointers(value, path, pointers);
  }
  return pointers;
}

// Errors without a field slot, or of another object, are shown at the form top (Layer 8 §6.2).
export function topErrors(errors, payload, own) {
  const pointers = renderedPointers(payload);
  return errors.filter(error => foreignError(error, own) || error.field_path === null
    || !pointers.has(error.field_path));
}
