import test from 'node:test';
import assert from 'node:assert/strict';
import {formKinds, newPayload, ownerLayer, makeEdit, objectIdFor, putEdit,
  changeSet, fieldErrors, topErrors, foreignError, renderedPointers, setPayloadField, commonGeneration,
  reactionRenameEdit, savedPayload, savedEdit, unwrap, formVariants, addAmbientDark,
  HYSTERESIS} from '../src/forms.js';
import en from '../locales/en.json' with {type: 'json'};
import it from '../locales/it.json' with {type: 'json'};

const descriptor = {
  reaction_descriptor_id: 'routine.actuation_bundle', version: '1',
  label_key: 'reaction_descriptor.routine.actuation_bundle.label',
  permitted_direct_envelope: {axes: [], supported_cells: [{axis_values: [], support: null,
    calibrated: null}]}, legal_action_intents: ['light_state'],
  delay_timer_paths: {room_vacancy_return_delay: ['elapsed_if_requalified']},
};

test('all approved lab kinds have complete form starters and correct owners', () => {
  const kinds = Object.values(formKinds).flat();
  assert.deepEqual(kinds, ['room', 'sensor', 'actuator', 'fusion_rule', 'person',
    'guard_profile', 'reaction']);
  for (const kind of kinds) {
    const payload = newPayload(kind, descriptor);
    assert.ok(payload && typeof payload === 'object', kind);
    assert.equal(ownerLayer(kind), ['guard_profile', 'reaction'].includes(kind) ? 'layer5' : 'layer2');
  }
  assert.equal(newPayload('reaction'), null);
  const checkLabels = value => {
    if (Array.isArray(value)) { value.forEach(checkLabels); return; }
    if (value === null || typeof value !== 'object') return;
    for (const [key, item] of Object.entries(value)) {
      assert.ok(en[`field.${key}`] && it[`field.${key}`], key);
      checkLabels(item);
    }
  };
  kinds.forEach(kind => checkLabels(newPayload(kind, descriptor)));
});

test('Reaction form uses the backend descriptor without sharing its envelope', () => {
  const payload = newPayload('reaction', descriptor);
  assert.equal(payload.display_name, null);
  assert.equal(setPayloadField(payload, '/display_name', 'Lab entry lights').display_name,
    'Lab entry lights');
  assert.equal(payload.reaction_descriptor_id, descriptor.reaction_descriptor_id);
  assert.ok(en[descriptor.label_key] && it[descriptor.label_key]);
  assert.equal(payload.reaction_descriptor_version, descriptor.version);
  assert.equal(payload.bundle[0].action_intent, descriptor.legal_action_intents[0]);
  assert.deepEqual(payload.canonical_envelope, descriptor.permitted_direct_envelope);
  payload.canonical_envelope.supported_cells[0].support = 1;
  assert.equal(descriptor.permitted_direct_envelope.supported_cells[0].support, null);
  payload.subject.room_id = 'living';
  assert.equal(payload.trigger.where.room_id, '');
  assert.equal(setPayloadField(payload, '/subject/room_id', 'kitchen').trigger.where.room_id,
    'kitchen');
});

test('session edit replaces the same object and sorts by owner, kind and id', () => {
  const room = newPayload('room');
  room.room_id = 'living';
  assert.equal(objectIdFor('room', room), 'living');
  assert.equal(objectIdFor('reaction', {}, 'lights'), 'lights');
  const first = makeEdit('room', 'living', room);
  const reaction = makeEdit('reaction', 'lights', newPayload('reaction', descriptor));
  const revised = makeEdit('room', 'living', {...room, display_name: 'Living room'});
  const edits = putEdit(putEdit(putEdit([], reaction), first), revised);
  assert.deepEqual(edits, [revised, reaction]);
  assert.deepEqual(changeSet(null, edits), {base_composed_generation_id: null, edits});
  assert.equal(revised.operation, 'add');
});

test('saved Reaction rename uses its exact definition fingerprint and only name metadata', () => {
  const current = {object_id: 'lab_entry_on', fingerprint: 'current-fingerprint',
    definition: {display_name: null, configuration_generation_id: 'generation-1'}};
  const edit = reactionRenameEdit(current, 'Lab entry lights');
  assert.deepEqual(edit, {owner_layer: 'layer5', object_kind: 'reaction',
    object_id: 'lab_entry_on', operation: 'rename',
    expected_fingerprint: 'current-fingerprint', payload: {display_name: 'Lab entry lights'}});
  assert.equal(edit.payload.configuration_generation_id, undefined);
  assert.deepEqual(reactionRenameEdit(current, '').payload, {display_name: null});
});

test('saved definitions fill replacement forms and keep empty values', () => {
  const wrap = fields => ({$type: 'staged', $fields: fields});
  const location = wrap({scope: 'casa', room_id: null, zone_id: null, room_ids: null});
  const room = {object_kind: 'room', object_id: 'lab', fingerprint: 'fp',
    definition: wrap({room_id: 'lab', ha_area_id: null, display_name: 'Lab',
      floor: 0, enclosure: 'interior'})};
  assert.deepEqual(savedPayload('room', room.definition), {
    room_id: 'lab', ha_area_id: null, display_name: 'Lab', floor: 0, enclosure: 'interior'});
  const sensor = wrap({sensor_input: wrap({read: wrap({sensor_id: 'motion',
    binding: wrap({entity_id: 'binary_sensor.motion', source: 'state'})}),
    interpretation: wrap({mapping: {$map: [['off', {$type: 'PreparedPayload', value: false}],
      ['on', {$type: 'PreparedPayload', value: true}]]},
    default: {$type: 'PreparedPayload', value: false}})}), where: location,
    fact_type: 'occupancy.evidence.motion.motion', physical_evidence_admission: 'immediate',
    correlation_group: 'pir', recovery_observation: 'observed'});
  assert.deepEqual(savedPayload('sensor', sensor), {sensor_id: 'motion',
    entity_id: 'binary_sensor.motion', where: {scope: 'casa', room_id: null},
    fact_type: 'occupancy.evidence.motion.motion', mapping: {off: false, on: true},
    default: false, physical_evidence_admission: 'immediate', correlation_group: 'pir',
    recovery_observation: 'observed'});
  assert.equal(savedPayload('sensor', sensor).binding, undefined);
  assert.equal(unwrap(sensor).sensor_input.read.binding.source, 'state');
  const actuator = wrap({actuator_id: 'light', entity_id: 'light.lab', where: location,
    hold_duration: wrap({seconds: 75}), channels: [wrap({controlled_channel: 'on_off',
      channel_kind: 'light', observable_state_contract_id: 'light_state_v1',
      actuation_adapter_id: 'ha_light_v1', hold_scope: 'channel'})]});
  assert.equal(savedPayload('actuator', actuator).hold_duration, 75);
  const fusion = wrap({fusion_id: 'house', inputs: [wrap({fact_type: 'motion',
    where: location, previous_cycle: false})], strategy: wrap({configuration: {$map: [
    ['bindings', [{$map: [['input_index', 0], ['role', 'primary']]}]],
    ['true_threshold', 1], ['false_threshold', 1]]}}), where: location,
    stability: wrap({to_true: null, to_false: wrap({seconds: 1}), unavailable_grace: null})});
  assert.deepEqual(savedPayload('fusion_rule', fusion).stability,
    {to_true: null, to_false: 1, unavailable_grace: null});
  assert.equal(savedPayload('fusion_rule', fusion).configuration.bindings[0].role, 'primary');
  assert.equal(savedPayload('fusion_rule', fusion).inputs[0].previous_cycle, undefined);
  assert.equal(unwrap(fusion).inputs[0].previous_cycle, false);
  assert.deepEqual(savedPayload('person', wrap({ha_person_id: 'p', household_role: 'resident',
    ha_user_id: null})), {ha_person_id: 'p', household_role: 'resident', ha_user_id: null});
  assert.deepEqual(savedEdit(room, 'remove'), {owner_layer: 'layer2', object_kind: 'room',
    object_id: 'lab', operation: 'remove', expected_fingerprint: 'fp', payload: null});
  assert.equal(savedEdit(room, 'replace', savedPayload('room', room.definition)).payload.floor, 0);
});

test('saved Layer-5 objects use only editable configuration', () => {
  const guard = {guard_profile_id: 'guard', definition: newPayload('guard_profile')};
  assert.deepEqual(savedPayload('guard_profile', guard), guard.definition);
  const config = newPayload('reaction', descriptor);
  config.display_name = 'Old';
  config.timing_path_id = 'room_vacancy_return_delay';
  config.minimum_delay_seconds = 60;
  config.seed_delay_seconds = 60;
  const saved = {reaction_id: 'reaction', configuration: config, display_name: 'New',
    configuration_generation_id: 'generation', compiled_bundle: []};
  const payload = savedPayload('reaction', saved);
  assert.deepEqual(payload, {...config, display_name: 'New'});
  assert.equal(payload.configuration_generation_id, undefined);
});

test('unwrapped saved definition retains fields omitted by the edit form', () => {
  const definition = {$fields: {
    binding: {$fields: {source: 'weather', entity_id: 'sensor.weather'}},
    inputs: [{$fields: {previous_cycle: false, value: null}}],
    empty: [], optional: null,
  }};
  assert.deepEqual(unwrap(definition), {
    binding: {source: 'weather', entity_id: 'sensor.weather'},
    inputs: [{previous_cycle: false, value: null}], empty: [], optional: null,
  });
});

test('object queries establish one change-set base, including first start', () => {
  assert.equal(commonGeneration([{composed_generation_id: null},
    {composed_generation_id: null}]), null);
  assert.equal(commonGeneration([{composed_generation_id: 'g1'},
    {composed_generation_id: 'g1'}]), 'g1');
  assert.throws(() => commonGeneration([{composed_generation_id: 'g1'},
    {composed_generation_id: 'g2'}]));
  assert.throws(() => commonGeneration([]));
});

test('typed staging errors attach only to their exact payload pointer', () => {
  const own = {kind: 'reaction', id: 'evening'};
  const errors = [
    {field_path: null, code: 'conflict'},
    {field_path: '/bundle/0/actuator_id', code: 'unknown_reference'},
  ].map(error => ({object_kind: 'reaction', object_id: 'evening', ...error}));
  assert.deepEqual(fieldErrors(errors, null, own), [errors[0]]);
  assert.deepEqual(fieldErrors(errors, '/bundle/0/actuator_id', own), [errors[1]]);
  assert.deepEqual(fieldErrors(errors, '/bundle', own), []);
});

test('Casa location is encoded with a null Room and remains reversible', () => {
  const sensor = newPayload('sensor');
  sensor.where.room_id = 'living';
  const casa = setPayloadField(sensor, '/where/scope', 'casa');
  assert.deepEqual(casa.where, {scope: 'casa', room_id: null});
  assert.equal(sensor.where.room_id, 'living');
  assert.deepEqual(setPayloadField(casa, '/where/scope', 'room').where,
    {scope: 'room', room_id: ''});
});

test('Actuator hold duration stays numeric after clearing and re-entering it', () => {
  const actuator = newPayload('actuator');
  const cleared = setPayloadField(actuator, '/hold_duration', '');
  assert.equal(cleared.hold_duration, null);
  const reentered = setPayloadField(cleared, '/hold_duration', '75');
  assert.equal(reentered.hold_duration, 75);
  assert.equal(typeof reentered.hold_duration, 'number');
});

test('delayed Reaction exposes its required fields only when a descriptor timing path is selected', () => {
  const reaction = newPayload('reaction', descriptor);
  const delayed = setPayloadField(reaction, '/timing_path_id', 'room_vacancy_return_delay');
  assert.deepEqual([delayed.minimum_delay_seconds, delayed.seed_delay_seconds], [null, null]);
  assert.deepEqual([delayed.trigger.from_value, delayed.trigger.to_value], ['present', 'absent']);
  const configured = setPayloadField(delayed, '/minimum_delay_seconds', '60');
  assert.equal(configured.minimum_delay_seconds, 60);
  assert.equal(reaction.minimum_delay_seconds, undefined);
  const immediate = setPayloadField(configured, '/timing_path_id', '');
  assert.equal(immediate.timing_path_id, null);
  assert.equal(immediate.minimum_delay_seconds, undefined);
  assert.equal(immediate.seed_delay_seconds, undefined);
});

test('errors without a rendered field go to the form top instead of being dropped', () => {
  const payload = newPayload('reaction', descriptor);
  const own = {kind: 'reaction', id: 'evening'};
  const errors = [
    {field_path: null, code: 'duplicate'},
    {field_path: '/bundle/0/actuator_id', code: 'unknown_reference'},
    {field_path: '/bundle/0', code: 'invalid_value'},
    {field_path: '/minimum_delay_seconds', code: 'required'},
    {field_path: '/canonical_envelope/axes', code: 'invalid_value'},
    {field_path: '/canonical_envelope', code: 'invalid_value'},
  ].map(error => ({object_kind: 'reaction', object_id: 'evening', ...error}));
  assert.deepEqual(topErrors(errors, payload, own), [errors[0], errors[3], errors[4]]);
});

test('an error of another object goes to the form top, never beside a field (Layer 8 §6.3)', () => {
  const own = {kind: 'sensor', id: 'lab_motion'};
  const fusion = {object_kind: 'fusion_rule', object_id: 'lab_room_physical',
    field_path: '/inputs/0/fact_type', code: 'unknown_reference', params: {reference_kind: 'state_producer'}};
  const sameIdOtherKind = {...fusion, object_kind: 'room', object_id: 'lab_motion', field_path: '/sensor_id'};
  const mine = {...fusion, object_kind: 'sensor', object_id: 'lab_motion', field_path: '/sensor_id'};
  const payload = {sensor_id: 'lab_motion', inputs: [{fact_type: 'x'}]};
  assert.equal(foreignError(fusion, own), true);
  assert.equal(foreignError(sameIdOtherKind, own), true);
  assert.equal(foreignError(mine, own), false);
  assert.deepEqual(fieldErrors([fusion, sameIdOtherKind, mine], '/sensor_id', own), [mine]);
  assert.deepEqual(fieldErrors([fusion], '/inputs/0/fact_type', own), []);
  assert.deepEqual(topErrors([fusion, sameIdOtherKind, mine], payload, own), [fusion, sameIdOtherKind]);
  assert.deepEqual(topErrors([fusion], {}, own), [fusion]);
});

test('rendered pointers cover nested objects and array items, not the opaque envelope', () => {
  const pointers = renderedPointers(newPayload('fusion_rule'));
  for (const path of ['/fusion_id', '/inputs', '/inputs/0', '/inputs/0/where/room_id',
    '/configuration/bindings/0/role', '/stability/to_false']) {
    assert.ok(pointers.has(path), path);
  }
  assert.ok(!renderedPointers(newPayload('reaction', descriptor)).has('/canonical_envelope/axes'));
  assert.ok(!pointers.has('/produces'));
});

test('CA4-192: lux Sensor, dark condition and ambient_dark binding forms', () => {
  for (const [kind, variants] of Object.entries(formVariants)) for (const variant of variants) {
    const payload = newPayload(kind, null, variant);
    assert.ok(en[`kind.${kind}.${variant}`] && it[`kind.${kind}.${variant}`]);
    const check = value => {
      if (Array.isArray(value)) { value.forEach(check); return; }
      if (value === null || typeof value !== 'object') return;
      for (const [key, item] of Object.entries(value)) {
        assert.ok(en[`field.${key}`] && it[`field.${key}`], key);
        check(item);
      }
    };
    check(payload);
  }
  assert.deepEqual(Object.keys(newPayload('sensor', null, 'numeric')).sort(),
    ['entity_id', 'fact_type', 'sensor_id', 'unit', 'where']);
  assert.equal(newPayload('fusion_rule', null, 'hysteresis').configuration.direction, 'below');
  const guard = newPayload('guard_profile');
  guard.subject.room_id = 'kitchen';
  const added = addAmbientDark(guard);
  assert.deepEqual(added.bindings.map(binding => binding.capability_id), ['ambient_dark', 'occupancy']);
  assert.deepEqual(added.bindings[0].where, {scope: 'room', room_id: 'kitchen'});
  assert.equal(guard.bindings.length, 1);
  assert.equal(addAmbientDark(added), added);
  assert.deepEqual(savedPayload('guard_profile', {definition: added}).bindings, added.bindings);
  const wrap = fields => ({$type: 'staged', $fields: fields});
  const room = wrap({scope: 'room', room_id: 'kitchen', zone_id: null, room_ids: null});
  const sensor = wrap({sensor_input: wrap({read: wrap({sensor_id: 'lux',
    binding: wrap({entity_id: 'sensor.lux', source: 'state'})}),
    unit_contract: wrap({source_unit: 'lx', canonical_unit: 'lx'})}), where: room,
    fact_type: 'room_signal.illuminance'});
  assert.deepEqual(savedPayload('sensor', sensor), {sensor_id: 'lux', entity_id: 'sensor.lux',
    where: {scope: 'room', room_id: 'kitchen'}, fact_type: 'room_signal.illuminance', unit: 'lx'});
  const fusion = wrap({fusion_id: 'dark', inputs: [wrap({fact_type: 'room_signal.illuminance',
    where: room, previous_cycle: false}), wrap({fact_type: 'room_signal.dark', where: room,
    previous_cycle: true})], strategy: wrap({formula_id: HYSTERESIS, configuration: {$map: [
    ['source_unit', 'lx'], ['direction', 'below'], ['entry_threshold', 20],
    ['exit_threshold', 40]]}}), produces: 'room_signal.dark', where: room, stability: null});
  assert.deepEqual(savedPayload('fusion_rule', fusion), {fusion_id: 'dark', formula_id: HYSTERESIS,
    input: {fact_type: 'room_signal.illuminance', where: {scope: 'room', room_id: 'kitchen'}},
    configuration: {source_unit: 'lx', direction: 'below', entry_threshold: 20, exit_threshold: 40},
    produces: 'room_signal.dark'});
});
