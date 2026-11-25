import test from 'node:test';
import assert from 'node:assert/strict';
import {actuatorBatchEdits, requiredDecision, suggestionGroups,
  suggestionSection, suggestionPayload} from '../src/suggestions.js';
import {setPayloadField} from '../src/forms.js';
import {rebaseEdits} from '../src/change-set.js';

function actuator(sourceId, actuatorId, adapter, question = null) {
  return {key: {source: 'actuator_entity', source_id: sourceId}, object_kind: 'actuator',
    definition: {actuator_id: actuatorId, entity_id: sourceId, where: {room_id: 'living'},
      channels: [{channel_kind: 'light', actuation_adapter_id: adapter}], hold_duration: null},
    required_decisions: ['/where', ...(question ? ['/channels'] : [])], question,
    grouping_key: `living:${adapter}`, suggested_location: {room_id: 'living'}};
}

test('CA4-197/S11: bulk actuators keep each suggested id and share Room, row and hold once', () => {
  const suggestions = ['light.one', 'light.two', 'light.three'].map((entity, index) =>
    actuator(entity, `living_light${index ? `_${index + 1}` : ''}`, 'ha_light_v1'));
  const groups = suggestionGroups(suggestions, 'devices');
  assert.equal(groups.length, 1);
  const where = {scope: 'room', room_id: 'living', zone_id: null, room_ids: null};
  const hold = {seconds: 900};
  const edits = actuatorBatchEdits(suggestions, {where, hold_duration: hold,
    channels: suggestions[0].definition.channels});
  assert.deepEqual(edits.map(edit => edit.object_id),
    ['living_light', 'living_light_2', 'living_light_3']);
  assert.ok(edits.every(edit => edit.operation === 'add' && edit.payload.where.room_id === 'living' &&
    edit.payload.hold_duration.seconds === 900));
});

test('CA4-197/S12: distinct actuator rows stay in separate groups', () => {
  const light = actuator('light.ceiling', 'living_light', 'ha_light_v1');
  const switchItem = actuator('switch.lamp', 'living_light_2', 'ha_switch_v1', 'Does this switch control a light?');
  assert.equal(suggestionGroups([light, switchItem], 'devices').length, 2);
});

test('area Rooms form one selectable group, while Zones and People stay in their sections', () => {
  const rooms = ['kitchen', 'bedroom'].map(id => ({key: {source: 'ha_area', source_id: id},
    object_kind: 'room', definition: {room_id: id, floor: null, enclosure: null}}));
  const zone = {key: {source: 'ha_label', source_id: 'upstairs'}, object_kind: 'zone'};
  const person = {key: {source: 'person_user', source_id: 'p1'}, object_kind: 'person'};
  assert.deepEqual(suggestionGroups([...rooms, zone, person], 'house').map(group => group.key),
    ['rooms:areas', 'single:ha_label:upstairs']);
  assert.equal(suggestionGroups([person], 'people').length, 1);
  assert.equal(suggestionSection(person), 'people');
  assert.equal(suggestionSection(zone), 'house');
  const copy = suggestionPayload(rooms[0]);
  copy.floor = 2;
  assert.equal(rooms[0].definition.floor, null);
});

test('required source decisions mark both the field and its nested inputs', () => {
  assert.equal(requiredDecision(['/where', '/channels'], '/where/room_id'), true);
  assert.equal(requiredDecision(['/where', '/channels'], '/channels/0/channel_kind'), true);
  assert.equal(requiredDecision(['/where', '/channels'], '/hold_duration'), false);
});

test('a suggested hold duration enters the typed Window wire shape', () => {
  const payload = {hold_duration: null};
  assert.deepEqual(setPayloadField(payload, '/hold_duration', '900').hold_duration, {seconds: 900});
  assert.equal(setPayloadField(payload, '/hold_duration', '').hold_duration, null);
});

test('CA4-197/S16: a second admin sees a collision when rebase finds the accepted Actuator', () => {
  const [edit] = actuatorBatchEdits([actuator('light.one', 'living_light', 'ha_light_v1')],
    {where: {scope: 'room', room_id: 'living', zone_id: null, room_ids: null},
      hold_duration: null, channels: [{channel_kind: 'light', actuation_adapter_id: 'ha_light_v1'}]});
  const result = rebaseEdits([edit], {actuator: [{object_id: 'living_light', fingerprint: 'first-admin'}]});
  assert.equal(result.conflicts.length, 1);
  assert.equal(result.conflicts[0].edit.object_id, 'living_light');
});
