import test from 'node:test';
import assert from 'node:assert/strict';
import {formKinds, newPayload, ownerLayer, makeEdit, objectIdFor, putEdit,
  changeSet, fieldErrors, topErrors, renderedPointers, setPayloadField, commonGeneration,
  reactionRenameEdit} from '../src/forms.js';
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
  const errors = [
    {field_path: null, code: 'conflict'},
    {field_path: '/bundle/0/actuator_id', code: 'unknown_reference'},
  ];
  assert.deepEqual(fieldErrors(errors, null), [errors[0]]);
  assert.deepEqual(fieldErrors(errors, '/bundle/0/actuator_id'), [errors[1]]);
  assert.deepEqual(fieldErrors(errors, '/bundle'), []);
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
  const errors = [
    {field_path: null, code: 'duplicate'},
    {field_path: '/bundle/0/actuator_id', code: 'unknown_reference'},
    {field_path: '/bundle/0', code: 'invalid_value'},
    {field_path: '/minimum_delay_seconds', code: 'required'},
    {field_path: '/canonical_envelope/axes', code: 'invalid_value'},
    {field_path: '/canonical_envelope', code: 'invalid_value'},
  ];
  assert.deepEqual(topErrors(errors, payload), [errors[0], errors[3], errors[4]]);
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
