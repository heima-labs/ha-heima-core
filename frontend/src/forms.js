import {suggestionStaged} from './suggestions.js';

export const formKinds = Object.freeze({
  house: ['room', 'zone', 'opening'],
  devices: ['sensor', 'actuator', 'fusion_rule', 'actuator_defaults'],
  people: ['person', 'recipient'],
  automations: ['reaction', 'guard_profile', 'sensor', 'fusion_rule'],
  notifications: ['recipient'],
});

// Descriptor metadata is supplied by the backend; the automation's name, Room and
// goal content are the decisions that stay open. Prefilled engine values are Advanced.
export function reactionPresentationFields(payload) {
  const configuration = payload.canonical_descriptor_configuration || {};
  const entries = [
    ...Object.entries(payload).filter(([key]) => key !== 'canonical_descriptor_configuration')
      .map(([key, value]) => [key, value, `/${key}`]),
    ...Object.entries(configuration)
      .map(([key, value]) => [key, value, `/canonical_descriptor_configuration/${key}`]),
  ];
  const goalContent = new Set(['/display_name', '/subject',
    '/canonical_descriptor_configuration/trigger',
    '/canonical_descriptor_configuration/bundle']);
  return {
    visible: entries.filter(([, , path]) => goalContent.has(path)),
    advanced: entries.filter(([, , path]) => !goalContent.has(path)),
  };
}

const identityField = Object.freeze({
  room: 'room_id', zone: 'zone_id', sensor: 'sensor_id', actuator: 'actuator_id',
  fusion_rule: 'fusion_id', person: 'ha_person_id',
  recipient: 'recipient_id',
});

// Optional text fields: clearing the input restores null, never an empty string.
export const textNullableFields = Object.freeze(['physical_evidence_admission',
  'physical_evidence_vacancy',
  'correlation_group']);

export const numericNullableFields = Object.freeze(['to_true', 'to_false',
  'unavailable_grace', 'maximum_delay_seconds', 'minimum_delay_seconds',
  'seed_delay_seconds', 'hold_duration', 'support', 'seconds',
  'entry_threshold', 'exit_threshold', 'floor', 'reliability', 'input_index',
  'true_weight', 'false_weight', 'true_threshold', 'false_threshold',
  'threshold', 'min_available', 'min_available_weight', 'upper_bound']);

export function ownerLayer(kind) {
  return kind === 'recipient' ? 'layer6'
    : kind === 'reaction' || kind === 'guard_profile' ? 'layer5' : 'layer2';
}

export const HYSTERESIS = 'numeric.hysteresis_condition.v1';
export const PHYSICAL_EVIDENCE = 'physical_evidence.weighted_evidence';

export const formVariants = Object.freeze({sensor: ['numeric'], fusion_rule: ['hysteresis']});

function defaultForField(field) {
  if (field.default !== null && field.default !== undefined) {
    const value = structuredClone(field.default);
    if (field.widget === 'list' && field.length !== null && field.length !== undefined) {
      while (value.length < field.length) value.push(defaultListItem(field.item_fields || []));
      value.length = field.length;
    }
    return value;
  }
  if (field.widget === 'object') return Object.fromEntries((field.item_fields || []).filter(item => item.field_path)
    .map(item => [item.field_path.slice(1), defaultForField(item)]));
  if (field.widget === 'list') {
    const values = Array.isArray(field.default) ? structuredClone(field.default) : [];
    if (field.length !== null && field.length !== undefined) {
      while (values.length < field.length) values.push(defaultListItem(field.item_fields || []));
      values.length = field.length;
    }
    return values;
  }
  if (field.widget === 'map') return {};
  if (field.widget === 'text') return field.required_decision ? '' : null;
  return field.default ?? null;
}

export function payloadFromSchema(schema) {
  return Object.fromEntries(schema.fields.map(field => [field.field_path.slice(1), defaultForField(field)]));
}

export function defaultListItem(fields) {
  const root = fields.find(field => field.field_path === '');
  if (root) return defaultForField(root);
  return Object.fromEntries(fields.map(field => [field.field_path.slice(1), defaultForField(field)]));
}

export function schemaVariantFor(field, value) {
  return (field.variants || []).find(variant => {
    if (Object.keys(variant.match || {}).length) {
      return Object.entries(variant.match).every(([key, expected]) => {
        const actual = key.startsWith('/') ? key.slice(1).split('/').reduce((part, segment) =>
          part?.[segment.replaceAll('~1', '/').replaceAll('~0', '~')], value) : value?.[key];
        return actual === expected;
      });
    }
    if (variant.variant === 'null') return value === null;
    if (value === null || value === undefined) return false;
    if (variant.widget === 'object' || variant.widget === 'duration')
      return typeof value === 'object' && !Array.isArray(value);
    if (variant.widget === 'list') return Array.isArray(value);
    if (variant.widget === 'text') return typeof value === 'string';
    if (variant.widget === 'number') return typeof value === 'number';
    if (variant.widget === 'boolean') return typeof value === 'boolean';
    return false;
  }) || null;
}

export function canonicalChoice(value) {
  if (Array.isArray(value)) return `[${value.map(canonicalChoice).join(',')}]`;
  if (value !== null && typeof value === 'object') return `{${Object.keys(value).sort().map(key =>
    `${JSON.stringify(key)}:${canonicalChoice(value[key])}`).join(',')}}`;
  return JSON.stringify(value);
}

export function referenceChoices(field, value, items = {}, edits = []) {
  const removedClaims = new Set();
  if (field.reference === 'state_producer') {
    for (const edit of edits.filter(item => ['remove', 'replace'].includes(item.operation) &&
      ['sensor', 'fusion_rule'].includes(item.object_kind))) {
      const active = (items[edit.object_kind] || []).find(item => item.object_id === edit.object_id);
      const definition = active?.definition;
      if (!definition) continue;
      const factType = edit.object_kind === 'sensor' ? definition.fact_type : definition.produces;
      removedClaims.add(canonicalChoice(field.choice_values
        ? {fact_type: factType, where: definition.where} : factType));
    }
  }
  const kept = (field.choices || []).map((choice, index) => ({choice,
    fields: field.choice_values?.[index]})).filter(({choice, fields}) => !removedClaims.has(
    canonicalChoice(field.choice_values
      ? {fact_type: fields?.['/fact_type'], where: fields?.['/where']} : choice)));
  const choices = kept.map(item => item.choice);
  const values = kept.map(item => item.fields);
  const add = (choice, fields = null) => {
    if (!choices.includes(choice)) {
      choices.push(choice);
      if (field.choice_values) values.push(fields);
    }
  };
  if (field.reference === 'state_producer') {
    for (const edit of edits.filter(item => ['add', 'replace'].includes(item.operation) &&
      ['sensor', 'fusion_rule'].includes(item.object_kind))) {
      const definition = edit.payload || {};
      if (field.requirement && !pendingProducerMatches(edit.object_kind, definition, field.requirement)) continue;
      const fact_type = edit.object_kind === 'sensor' ? definition.fact_type : definition.produces;
      if (!fact_type) continue;
      if (!field.choice_values) add(fact_type);
      else if (definition.where) {
        const ref = {fact_type, where: definition.where, previous_cycle: false};
        add(canonicalChoice(ref), {'/fact_type': fact_type,
          '/where': definition.where, '/previous_cycle': false});
      }
    }
  } else if (field.reference) {
    for (const edit of edits.filter(item => item.operation === 'add' && item.object_kind === field.reference))
      add(edit.object_id);
  }
  const selected = field.choice_values ? (value == null ? '' : canonicalChoice(value)) : value;
  if (selected !== null && selected !== undefined && selected !== '') {
    add(selected, field.choice_values ? {'/fact_type': value.fact_type,
      '/where': value.where, '/previous_cycle': value.previous_cycle} : null);
  }
  return {choices, values: field.choice_values ? values : null, selected: selected ?? ''};
}

export function candidateObjects(kind, items = {}, edits = []) {
  const candidates = new Map((items[kind] || []).map(item => [item.object_id,
    {id: item.object_id, definition: item.definition}]));
  for (const edit of edits.filter(item => item.object_kind === kind)) {
    if (edit.operation === 'remove') candidates.delete(edit.object_id);
    else if (edit.operation === 'add' || edit.operation === 'replace')
      candidates.set(edit.object_id, {id: edit.object_id, definition: edit.payload});
  }
  return [...candidates.values()];
}

export function openingSecurityBinding(items = {}, edits = []) {
  const where = {scope: 'casa', room_id: null, zone_id: null, room_ids: null};
  const alarm = candidateObjects('sensor', items, edits).find(item =>
    item.definition?.fact_type === 'security.alarm_mode' &&
    item.definition?.where?.scope === 'casa');
  return {occupancy: {fact_type: 'occupancy', where},
    alarm_mode: alarm ? {fact_type: 'security.alarm_mode', where} : null};
}

export function subjectRoomIds(subject, items = {}, edits = []) {
  if (subject?.scope === 'room') return [subject.room_id];
  if (subject?.scope === 'zone') return candidateObjects('zone', items, edits)
    .find(item => item.id === subject.zone_id)?.definition?.room_ids || [];
  if (subject?.scope === 'casa') return candidateObjects('room', items, edits).map(item => item.id);
  return [];
}

export function memberChannelChoices(member, subject, descriptor, items = {}, edits = [], haName = () => '') {
  const pairs = descriptor?.member_channel_pairs?.[member.action_intent] || [];
  const rooms = new Set(subjectRoomIds(subject, items, edits));
  const choices = candidateObjects('actuator', items, edits).flatMap(item => {
    if (item.definition?.where?.scope !== 'room' ||
      (subject?.scope !== 'casa' && !rooms.has(item.definition.where.room_id))) return [];
    const channels = item.definition.channels || [];
    return channels.filter(channel => pairs.some(pair =>
      pair.channel_kind === channel.channel_kind &&
      pair.actuation_adapter_id === channel.actuation_adapter_id)).map(channel => ({
      actuator_id: item.id, controlled_channel: channel.controlled_channel,
      label: `${item.definition.display_name || haName(item.definition.entity_id) || item.id}${
        channels.length > 1 ? ` · ${channel.controlled_channel}` : ''}`,
    }));
  });
  if (member.actuator_id && !choices.some(choice => choice.actuator_id === member.actuator_id &&
    choice.controlled_channel === member.controlled_channel)) {
    const selected = candidateObjects('actuator', items, edits).find(item =>
      item.id === member.actuator_id)?.definition;
    choices.push({actuator_id: member.actuator_id, controlled_channel: member.controlled_channel,
      label: `${selected?.display_name || haName(selected?.entity_id) || member.actuator_id}${
        (selected?.channels?.length || 0) > 1 ? ` · ${member.controlled_channel}` : ''}`});
  }
  return choices;
}

export function memberChannelOffers(member, subject, descriptor, suggestions, templates,
  items = {}, edits = []) {
  const pairs = descriptor?.member_channel_pairs?.[member.action_intent] || [];
  const adapters = new Set(pairs.map(pair => pair.actuation_adapter_id));
  const rooms = new Set(subjectRoomIds(subject, items, edits));
  const allowed = templateId => templateId?.startsWith('layer2.channel.') &&
    adapters.has(templateId.slice('layer2.channel.'.length));
  return {
    suggestions: suggestions.filter(item => item.key?.source === 'actuator_entity' &&
      rooms.has(item.room_id) && allowed(item.template_id) &&
      !suggestionStaged(item, edits)),
    templates: memberPickerTemplates(member, descriptor, templates).filter(template => template.question),
  };
}

export function memberPickerTemplates(member, descriptor, templates) {
  const adapters = new Set((descriptor?.member_channel_pairs?.[member.action_intent] || [])
    .map(pair => pair.actuation_adapter_id));
  return (templates || []).filter(template => template.template_id?.startsWith('layer2.channel.') &&
    adapters.has(template.template_id.slice('layer2.channel.'.length)));
}

export function memberPickerTemplateFor(member, descriptor, templates, entityId, deviceClass) {
  return memberPickerTemplates(member, descriptor, templates).find(({picker = {}}) =>
    (!picker.domains?.length || picker.domains.includes(entityId.split('.')[0])) &&
    (!picker.device_classes?.length || picker.device_classes.includes(deviceClass)));
}

export function firstMemberChannel(payload, pairs) {
  const channel = (payload.channels || []).find(item => pairs.some(pair =>
    pair.channel_kind === item.channel_kind &&
    pair.actuation_adapter_id === item.actuation_adapter_id));
  return channel ? {actuator_id: payload.actuator_id,
    controlled_channel: channel.controlled_channel} : null;
}

export function bindGoalNeedChannel(consumer, descriptor, actuator) {
  const bundle = consumer.canonical_descriptor_configuration.bundle;
  const pairsFor = intent => descriptor?.member_channel_pairs?.[intent] || [];
  const index = bundle.findIndex(member => !member.actuator_id &&
    firstMemberChannel(actuator, pairsFor(member.action_intent)));
  const intent = index < 0 && (descriptor?.legal_action_intents || [])
    .find(value => firstMemberChannel(actuator, pairsFor(value)));
  if (index < 0 && !intent) return consumer;
  const member = index < 0 ? {action_intent: intent, actuator_id: '',
    controlled_channel: '', parameters: {}} : bundle[index];
  const choice = firstMemberChannel(actuator, pairsFor(member.action_intent));
  const updated = [...bundle];
  const bound = {...member, ...choice};
  if (index < 0) updated.push(bound); else updated[index] = bound;
  return {...consumer, canonical_descriptor_configuration: {
    ...consumer.canonical_descriptor_configuration, bundle: updated}};
}

export function generatedProducerOffers(need, suggestions, templates) {
  if (!need || need.met) return {suggestions: [], templates: []};
  return {
    suggestions: (need.suggestion_keys || []).map(key => suggestions.find(item =>
      item.key?.source === key.source && item.key?.source_id === key.source_id)).filter(Boolean),
    templates: (templates || []).filter(item => (need.template_ids || []).includes(item.template_id)),
  };
}

export function pendingProducerMatches(kind, definition, requirement) {
  const where = definition.where;
  if (!where || !requirement.location_kinds?.includes(where.scope)) return false;
  const factType = kind === 'sensor' ? definition.fact_type : definition.produces;
  if (!factType || (requirement.fact_type && factType !== requirement.fact_type)) return false;
  if (requirement.fusion) {
    const strategy = definition.strategy;
    return kind === 'fusion_rule' && strategy?.kind === 'formula_strategy' &&
      strategy.formula_id === requirement.fusion.strategy_id &&
      Object.entries(requirement.fusion.parameters || {}).every(([key, value]) =>
        canonicalChoice(strategy.configuration?.[key]) === canonicalChoice(value));
  }
  // Sensor value contracts are established by interpretation at staging. A requirement
  // without a Fusion must expose its contract explicitly to be a pending choice.
  return canonicalChoice(definition.value_contract) === canonicalChoice(requirement.value_contract);
}

export function locationLabel(where, objectLabel, translate, language) {
  if (where?.scope === 'casa') return translate('scope.casa');
  if (where?.scope === 'room') return objectLabel('room', where.room_id);
  if (where?.scope === 'zone') return objectLabel('zone', where.zone_id);
  if (where?.scope === 'rooms') return new Intl.ListFormat(language).format(
    (where.room_ids || []).map(id => objectLabel('room', id)));
  return '';
}

export function referenceLabel(field, choice, name, items, edits, translate, language,
  haName = () => '') {
  if (field.reference === 'state_producer') {
    if (!field.choice_values) return choice;
    const ref = JSON.parse(choice);
    const where = locationLabel(ref.where, (kind, id) => objectLabel(kind, id, items, edits),
      translate, language);
    return [ref.fact_type, where, ref.previous_cycle ? translate('choice.previous_cycle.true') : '']
      .filter(Boolean).join(' · ');
  }
  const found = [...(items[field.reference] || []), ...edits.filter(edit =>
    edit.operation === 'add' && edit.object_kind === field.reference).map(edit =>
    ({object_id: edit.object_id, definition: edit.payload}))]
    .find(item => item.object_id === choice);
  return found ? found.definition?.display_name ||
    haName(field.reference, found.definition) || choice : translate(`choice.${name}.${choice}`);
}

function objectLabel(kind, id, items, edits) {
  const field = {reference: kind};
  return referenceLabel(field, id, '', items, edits, () => id, 'en');
}

export function ambientDarkBinding(subject) {
  return {capability: {capability_id: 'ambient_dark', version: '1'},
    canonical_binding: {fact_type: '', where: {scope: 'room', room_id: subject?.room_id ?? '',
      zone_id: null, room_ids: null}}};
}

export function addAmbientDark(payload) {
  if (payload.bindings.some(binding => binding.capability.capability_id === 'ambient_dark')) return payload;
  const result = structuredClone(payload);
  result.bindings.unshift(ambientDarkBinding(result.subject));
  return result;
}

export function addOccupancy(payload) {
  if (payload.bindings.some(binding => binding.capability.capability_id === 'occupancy')) return payload;
  const result = structuredClone(payload);
  result.bindings.push({capability: {capability_id: 'occupancy', version: '1'},
    canonical_binding: {fact_type: 'occupancy', where: {scope: 'casa', room_id: null,
      zone_id: null, room_ids: null}}});
  return result;
}

export function newPayload(kind, descriptor, variant = null) {
  const room = {scope: 'room', room_id: '', zone_id: null, room_ids: null};
  const mapping = {kind: 'mapping_interpretation', mapping: {on: true, off: false},
    default: {kind: 'no_default'}};
  if (kind === 'sensor' && variant === 'numeric') {
    const payload = newPayload(kind);
    payload.interpretation = {kind: 'numeric_interpretation'};
    payload.unit = 'lx';
    payload.unit_contract = {source_unit: 'lx', canonical_unit: 'lx',
      source_unit_authority: 'ha_state_metadata', conversion_ref: null};
    // Not occupancy evidence (Layer 2 §2.4): no evidence policy, no recovery role.
    payload.physical_evidence_admission = null;
    payload.physical_evidence_vacancy = null;
    payload.recovery_observation = 'none';
    return payload;
  }
  if (kind === 'fusion_rule' && variant === 'hysteresis') {
    const payload = newPayload(kind);
    payload.inputs.push({fact_type: payload.produces, where: structuredClone(payload.where), previous_cycle: true});
    payload.produces = 'occupancy.physical';
    payload.inputs[1].fact_type = payload.produces;
    payload.strategy = {kind: 'formula_strategy', formula_id: HYSTERESIS,
      configuration: {source_unit: 'lx', direction: 'below', entry_threshold: 20, exit_threshold: 40}};
    return payload;
  }
  switch (kind) {
    case 'room': return {room_id: '', ha_area_id: null, display_name: null, floor: 0, enclosure: 'interior'};
    case 'zone': return {zone_id: '', display_name: null, room_ids: ['']};
    case 'sensor': return {
      sensor_id: '', binding: {kind: 'state_read_binding', entity_id: '', source: 'state'},
      where: room, fact_type: '', interpretation: mapping, device_id: null,
      related_opening_id: null, unit: null, unit_contract: null, max_source_age: null,
      numeric_bounds: null, expected_device_class: null, expected_state_class: null,
      reliability: 1, physical_evidence_admission: 'immediate',
      physical_evidence_vacancy: 'required',
      recovery_observation: 'observed', correlation_group: null, display_name: null,
    };
    case 'actuator': return {
      actuator_id: '', entity_id: '', where: room, opening_id: null, is_external: null,
      display_name: null, actuator_role: null, channels: [{controlled_channel: 'on_off', channel_kind: 'light',
        observable_state_contract_id: 'light_state_v1', actuation_adapter_id: 'ha_light_v1',
        hold_scope: 'channel'}], device_id: null, hold_duration: {seconds: 1800},
      power_recovery_policy: 'never',
    };
    case 'actuator_defaults': return {hold_duration: {seconds: 1800}};
    case 'fusion_rule': return {
      fusion_id: '', inputs: [{fact_type: '', where: room, previous_cycle: false}],
      strategy: {kind: 'formula_strategy', formula_id: PHYSICAL_EVIDENCE, configuration: {
        bindings: [{input_index: 0, role: 'primary', true_weight: 1, false_weight: 1,
          required_for_false: true}], true_threshold: 1, false_threshold: 1}},
      produces: 'occupancy.physical', where: room, stability: null,
    };
    case 'person': return {ha_person_id: '', household_role: 'resident', ha_user_id: null};
    case 'recipient': return {recipient_id: '', ha_person_id: null, endpoints: [], administrator: false};
    case 'guard_profile': return {guard_profile_id: '', subject: room, bindings: [
      {capability: {capability_id: 'occupancy', version: '1'},
        canonical_binding: {fact_type: 'occupancy', where: {scope: 'casa', room_id: null,
          zone_id: null, room_ids: null}}}]};
    case 'reaction':
      if (!descriptor) return null;
      return {
        reaction_id: '',
        reaction_descriptor_id: descriptor.reaction_descriptor_id,
        reaction_descriptor_version: descriptor.version,
        relation_profile: null,
        display_name: null,
        group_label: null,
        subject: room,
        canonical_descriptor_configuration: {
        trigger: {kind: 'state_transition', fact_type: 'occupancy', where: structuredClone(room),
          from_value: 'absent', to_value: 'present'},
        canonical_envelope: structuredClone(descriptor.permitted_direct_envelope),
        bundle: [{actuator_id: '', controlled_channel: 'on_off',
          action_intent: descriptor.legal_action_intents[0], parameters: {power: true}}],
        guard_profile_id: '', timing_path_id: null, maximum_delay_seconds: null,
        },
      };
    default: return null;
  }
}

// Identity fields are read-only only at the top of their own form; a reference to another
// object (for example a Reaction's `guard_profile_id`) stays editable.
const IDENTITY_FIELDS = Object.freeze(['reaction_id', 'guard_profile_id',
  'reaction_descriptor_id', 'reaction_descriptor_version']);

export function isReadonlyField(path, currentKind = null, editableFields = null) {
  if (Array.isArray(editableFields) && !editableFields.some(field =>
    path === field || path.startsWith(`${field}/`))) return true;
  const key = path.slice(path.lastIndexOf('/') + 1);
  if (currentKind && path === `/${key}` && IDENTITY_FIELDS.includes(key)) return true;
  return path === '/display_name' && currentKind === 'reaction';
}

// Stability delays are typed Windows on the wire (CA4-193); the form edits plain seconds.
export function wirePayload(kind, payload) {
  const stability = payload?.stability;
  if (kind !== 'fusion_rule' || stability?.kind !== 'stability') return payload;
  const result = structuredClone(payload);
  for (const key of ['to_true', 'to_false', 'unavailable_grace']) {
    if (typeof stability[key] === 'number') result.stability[key] = {seconds: stability[key]};
  }
  return result;
}

export function makeEdit(kind, objectId, payload) {
  return {owner_layer: ownerLayer(kind), object_kind: kind, object_id: objectId,
    operation: 'add', expected_fingerprint: null, payload: wirePayload(kind, payload)};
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
  if (ownerLayer(kind) === 'layer2' || kind === 'reaction' || kind === 'guard_profile' || kind === 'recipient') return unwrap(definition);
  const fields = definition?.$fields || definition;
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
    physical_evidence_vacancy: row.physical_evidence_vacancy,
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
    payload: operation === 'remove' ? null : wirePayload(current.object_kind, payload)};
}

export function reactionRenameEdit(current, name) {
  return {owner_layer: 'layer5', object_kind: 'reaction', object_id: current.object_id,
    operation: 'rename', expected_fingerprint: current.fingerprint,
    payload: {display_name: name === '' ? null : name,
      group_label: current.definition?.group_label ?? null}};
}

export function objectIdFor(kind, payload, requestedId = '') {
  return identityField[kind] ? payload[identityField[kind]]
    : kind === 'reaction' ? payload.reaction_id : kind === 'guard_profile' ? payload.guard_profile_id : requestedId;
}

export function setPayloadField(payload, path, raw) {
  const result = structuredClone(payload);
  if (path === '/hold_duration' && result.hold_duration === null) {
    result.hold_duration = raw === '' ? null : {seconds: Number(raw)};
    return result;
  }
  if (path === '/interpretation/default') {
    const current = result.interpretation.default;
    result.interpretation.default = raw === 'no_default' ? {kind: 'no_default'}
      : raw === 'boolean_default' ? false : raw === 'string_default' ? ''
        : typeof current === 'boolean' ? raw === true || raw === 'true' : raw;
    return result;
  }
  if (path === '/stability/kind' && result.stability === null) {
    result.stability = raw === 'window' ? {kind: 'window', seconds: 1}
      : {kind: 'stability', to_true: null, to_false: null, unavailable_grace: null};
    return result;
  }
  const parts = path.slice(1).split('/').map(part => part.replaceAll('~1', '/').replaceAll('~0', '~'));
  let parent = result;
  for (const part of parts.slice(0, -1)) parent = parent[part];
  const key = parts.at(-1);
  const previous = parent[key];
  if (key === 'kind') {
    const choices = {
      '/interpretation': {
        mapping_interpretation: {kind: 'mapping_interpretation', mapping: {on: true, off: false}, default: {kind: 'no_default'}},
        numeric_interpretation: {kind: 'numeric_interpretation'},
        bucket_interpretation: {kind: 'bucket_interpretation', buckets: [{label: '', upper_bound: null}]},
      },
      '/binding': {
        state_read_binding: {kind: 'state_read_binding', entity_id: '', source: 'state'},
        attribute_read_binding: {kind: 'attribute_read_binding', entity_id: '', attribute: '', source: 'attribute'},
      },
      '/strategy': {
        direct_strategy: {kind: 'direct_strategy'}, unanimity_strategy: {kind: 'unanimity_strategy', min_available: 1},
        weighted_quorum_strategy: {kind: 'weighted_quorum_strategy', weights: {}, threshold: 1, min_available_weight: 0},
        precedence_strategy: {kind: 'precedence_strategy'},
        formula_strategy: {kind: 'formula_strategy', formula_id: '', configuration: {}},
      },
      '/stability': {window: {kind: 'window', seconds: 1}, stability: {kind: 'stability', to_true: null, to_false: null, unavailable_grace: null}},
      '/interpretation/default': {no_default: {kind: 'no_default'}},
    };
    const pathToValue = path.slice(0, path.lastIndexOf('/'));
    if (choices[pathToValue]?.[raw]) {
      const container = pathToValue === '/interpretation/default' ? result.interpretation : result;
      if (pathToValue === '/interpretation/default') container.default = structuredClone(choices[pathToValue][raw]);
      else if (pathToValue === '/stability' && result.stability === null) result.stability = structuredClone(choices[pathToValue][raw]);
      else container[key === 'kind' ? pathToValue.split('/').at(-1) : key] = structuredClone(choices[pathToValue][raw]);
      return result;
    }
  }
  parent[key] = raw === '' && textNullableFields.includes(key) ? null
    : typeof previous === 'boolean' ? raw === 'true'
    : typeof previous === 'number' ? raw === '' ? null : Number(raw)
      : previous === null ? raw === '' ? null : numericNullableFields.includes(key) || path.startsWith('/strategy/configuration/weights/') ? Number(raw) : raw
        : raw;
  if (key === 'scope' && Object.hasOwn(parent, 'room_id')) {
    if (raw === 'casa') parent.room_id = null;
    else if (raw === 'room' && parent.room_id === null) parent.room_id = '';
  }
  if (parts[0] === 'subject' && result.canonical_descriptor_configuration?.trigger) {
    result.canonical_descriptor_configuration.trigger.where = structuredClone(result.subject);
  }
  if (path === '/canonical_descriptor_configuration/timing_path_id') {
    const config = result.canonical_descriptor_configuration;
    if (raw) {
      config.minimum_delay_seconds ??= null;
      config.seed_delay_seconds ??= null;
      config.trigger.from_value = 'present';
      config.trigger.to_value = 'absent';
    } else {
      config.timing_path_id = null;
      delete config.minimum_delay_seconds;
      delete config.seed_delay_seconds;
      config.maximum_delay_seconds = null;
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
export function topErrors(errors, payload, own, schemaFields = null) {
  const pointers = renderedPointers(payload);
  const schemaRoots = schemaFields && new Set(schemaFields.map(field => field.field_path.split('/')[1]));
  return errors.filter(error => foreignError(error, own) || error.field_path === null
    || !pointers.has(error.field_path)
    || (schemaRoots && !schemaRoots.has(error.field_path.split('/')[1])));
}
