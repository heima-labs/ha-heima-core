import assert from 'node:assert/strict';
import test from 'node:test';
import {suggestionGroups} from '../src/suggestions.js';

globalThis.HTMLElement = class {};
globalThis.window = {location: {href: 'http://localhost/heima/automations'},
  history: {pushState: () => {}}};
globalThis.customElements = {define: (_name, component) => { globalThis.HeimaPanel = component; }};
await import('../src/panel.js');

function markup(value) {
  if (Array.isArray(value)) return value.map(markup).join('');
  if (value?.strings && value?.values) return value.strings.map((part, i) =>
    part + markup(value.values[i])).join('');
  return typeof value === 'string' || typeof value === 'number' ? String(value) : '';
}

function panel(section = 'devices') {
  const instance = Object.create(globalThis.HeimaPanel.prototype);
  instance.hass = {locale: {language: 'en'}, callWS: async () => ({errors: []})};
  instance._session = {roles: ['administrator']};
  instance._address = {section};
  instance._items = {room: [{object_id: 'cucina', definition: {}}]};
  instance._edits = [];
  instance._suggestions = [];
  instance._suggestionSelection = [];
  instance._goalsByRoom = {};
  instance._draftNeeds = [];
  instance._formSchemas = {sensor: {fields: []}, actuator: {fields: []}};
  instance._baseGeneration = 'g';
  instance._needSerial = 0;
  instance._validateSerial = 0;
  instance._goalsSerial = 0;
  instance._revealDraft = () => {};
  instance.requestUpdate = () => {};
  return instance;
}

function suggestion(id, source = 'actuator_entity', roomId = 'cucina') {
  const sensor = source !== 'actuator_entity';
  return {key: {source, source_id: id}, object_kind: sensor ? 'sensor' : 'actuator',
    room_id: roomId, grouping_key: sensor ? null : 'cucina:ha_light_v1',
    template_id: sensor ? 'layer2.environmental.temperature' : 'layer2.channel.ha_light_v1',
    suggested_location: roomId ? {scope: 'room', room_id: roomId} : null,
    definition: sensor ? {sensor_id: id, fact_type: 'room_signal.temperature.example',
      where: {scope: 'casa'}, binding: {entity_id: id}}
      : {actuator_id: id, entity_id: id, where: {scope: 'room', room_id: roomId},
        channels: [{channel_kind: 'light', actuation_adapter_id: 'ha_light_v1'}]}};
}

test('CA4-229/S1: Room devices start closed with count five', () => {
  const instance = panel();
  instance._suggestions = Array.from({length: 5}, (_, i) => suggestion(`light.${i}`));
  const view = markup(instance._renderSuggestions('devices'));
  assert.match(view, /<details><summary>Other devices in this room \(5\)/);
  assert.equal((view.match(/class="suggestion"/g) || []).length, 5);
});

test('CA4-229/S1: pending goal needs open two cards and leave three closed', () => {
  const instance = panel();
  instance._suggestions = Array.from({length: 5}, (_, i) => suggestion(`light.${i}`));
  instance._edits = [{object_kind: 'reaction', operation: 'add', object_id: 'routine',
    payload: {subject: {scope: 'room', room_id: 'cucina'}}}];
  instance._goalsByRoom = {cucina: {staged_reactions: [{reaction_id: 'routine', needs: [{
    suggestion_keys: instance._suggestions.slice(0, 2).map(item => item.key)}]}]}};
  const view = markup(instance._renderSuggestions('devices'));
  assert.match(view, /Other devices in this room \(3\)/);
  assert.equal(view.indexOf('light.0') < view.indexOf('<details>'), true);
});

test('CA4-229/S9: empty goal list leaves temperature under other devices', () => {
  const instance = panel('automations');
  instance._goalsByRoom = {cucina: {goals: []}};
  assert.doesNotMatch(markup(instance._renderGoals()), /reaction_descriptor/);
  instance._suggestions = [suggestion('sensor.temperature', 'discovery_entity')];
  assert.match(markup(instance._renderSuggestions('devices')), /Other devices in this room \(1\)/);
});

test('CA4-229/S12: sibling has no checkbox and appears on registered device', () => {
  const item = {...suggestion('sensor.sibling', 'device_sibling'), device_id: 'device-1'};
  const groups = suggestionGroups([item], 'devices', new Set(['device-1']));
  assert.deepEqual(groups.map(group => group.key), ['room:cucina', 'device:device-1']);
  const instance = panel();
  instance._suggestions = [item];
  assert.doesNotMatch(markup(instance._renderSuggestions('devices')), /aria-label=Select suggestion/);
});

test('CA4-229/S13: Dismiss all sends each key with a distinct operation id', async () => {
  const instance = panel();
  const calls = [];
  instance.hass.callWS = async request => { calls.push(request); return {}; };
  let reloads = 0;
  instance._loadObjects = async () => { reloads += 1; };
  await instance._dismissAllSuggestions([suggestion('light.one'), suggestion('light.two')]);
  assert.deepEqual(calls.map(call => call.key.source_id), ['light.one', 'light.two']);
  assert.equal(new Set(calls.map(call => call.operation_id)).size, 2);
  assert.equal(reloads, 1);
  instance._suggestions = [suggestion('light.new')];
  assert.match(markup(instance._renderSuggestions('devices')), /Other devices in this room \(1\)/);
});

test('CA4-229/S15: no-room sensor has no batch checkbox or open card', () => {
  const instance = panel();
  instance._suggestions = [suggestion('sensor.outdoor', 'discovery_entity', null),
    suggestion('sensor.other', 'discovery_entity', 'none')];
  const view = markup(instance._renderSuggestions('devices'));
  assert.match(view, /No room/);
  assert.deepEqual(suggestionGroups(instance._suggestions, 'devices').map(group => group.key),
    ['room:none', 'no-room']);
  assert.equal((view.match(/aria-label=Select suggestion/g) || []).length, 1);
});

test('CA4-229/S17: Skip is per panel visit', () => {
  const instance = panel('automations');
  instance._setupStep = 'automations';
  instance._setupActive = true;
  instance._skipGoals();
  assert.equal(instance._setupStep, 'devices');
  assert.equal(instance._goalsSkipped, true);
  const next = panel('automations');
  assert.equal(next._goalsSkipped, undefined);
});

test('CA4-229/S1: goal choice sets Room subject before the second needs query', async () => {
  const instance = panel('automations');
  instance._descriptors = [{reaction_descriptor_id: 'routine.actuation_bundle', version: '1',
    label_key: 'reaction_descriptor.routine.actuation_bundle.label',
    permitted_direct_envelope: {}, legal_action_intents: ['light_state']}];
  const calls = [];
  instance.hass.callWS = async request => { calls.push(request); return {errors: [], goals: [],
    staged_reactions: []}; };
  instance._chooseGoal('cucina', {reaction_descriptor_id: 'routine.actuation_bundle', version: '1'});
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(instance._draft.payload.subject, {scope: 'room', room_id: 'cucina'});
  assert.ok(calls.some(request => request.type === 'heima/v3/goals/list' && request.room_id === 'cucina'));
  assert.ok(!calls.some(request => request.type === 'heima/v3/goals/list' && !request.room_id));
});

test('CA4-229/S1: Sensor need card takes the Reaction Room', () => {
  const instance = panel('automations');
  const consumer = {kind: 'reaction', payload: {subject: {scope: 'room', room_id: 'cucina'}}};
  instance._draft = consumer;
  instance._chooseGoalNeedSuggestion(suggestion('sensor.temperature', 'discovery_entity'));
  assert.equal(instance._draft.payload.where.room_id, 'cucina');
  assert.equal(instance._deviceFlow.consumer, consumer);
  instance._finishDeviceFlow(instance._draft.payload);
  assert.deepEqual(instance._draft, consumer);
});

test('CA4-229/S1: Actuator need card returns without member binding', () => {
  const instance = panel('automations');
  const consumer = {kind: 'reaction', payload: {subject: {scope: 'room', room_id: 'cucina'},
    canonical_descriptor_configuration: {bundle: [{actuator_id: '', controlled_channel: ''}]}}};
  instance._draft = consumer;
  instance._chooseGoalNeedSuggestion(suggestion('light.one'));
  assert.equal(instance._deviceFlow.path, null);
  instance._finishDeviceFlow(instance._draft.payload);
  assert.deepEqual(instance._draft.payload, consumer.payload);
});
