import test from 'node:test';
import assert from 'node:assert/strict';

globalThis.HTMLElement = class {};
globalThis.window = {location: {href: 'http://localhost/'}};
globalThis.customElements = {define: (_name, component) => { globalThis.HeimaPanel = component; }};
await import('../src/panel.js');

function textOf(value) {
  if (Array.isArray(value)) return value.map(textOf).join(' ');
  if (value?.strings && value?.values) return value.values.map(textOf).join(' ');
  return typeof value === 'string' || typeof value === 'number' ? String(value) : '';
}

function card(source, definition, options = {}) {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  panel._items = {room: [
    {object_id: 'cucina', definition: {display_name: 'Cucina'}},
    {object_id: 'soggiorno', definition: {display_name: 'Soggiorno'}},
  ]};
  panel._edits = [];
  panel._suggestions = [{key: {source, source_id: options.sourceId || 'source'},
    object_kind: options.kind || 'zone', definition, operation: options.operation || 'add',
    required_decisions: options.decisions || [], template_id: options.templateId,
    suggested_location: options.location}];
  panel._showDismissed = false;
  panel._suggestionSelection = [];
  panel._haUsers = [{id: 'user1', name: 'Stefano HA'}];
  panel._haPersons = [];
  panel.hass = {locale: {language: 'en'}, states: {
    'light.cucina_led': {attributes: {friendly_name: 'LED cucina'}},
  }};
  return {panel, text: textOf(panel._renderSuggestions(options.section || 'house'))};
}

test('CA4-217/S1-S4: topology cards show names, members, floors, and decisions', () => {
  let result = card('floor', {display_name: null, room_ids: ['cucina', 'soggiorno']},
    {sourceId: '0', decisions: ['/display_name']}).text;
  assert.match(result, /Zone.*Zone on floor 0/);
  assert.match(result, /Cucina and Soggiorno/);
  assert.match(result, /Confirm Name/);
  result = card('ha_label', {display_name: 'Zona giorno', room_ids: ['cucina', 'soggiorno']}).text;
  assert.match(result, /Zona giorno.*Cucina and Soggiorno/);
  result = card('ha_area', {display_name: 'Studio', floor: 1},
    {kind: 'room', decisions: ['/enclosure']}).text;
  assert.match(result, /Studio.*Floor 1.*Confirm Enclosure/);
  result = card('ha_area', {display_name: 'Studio', floor: null},
    {kind: 'room', decisions: ['/floor', '/enclosure']}).text;
  assert.match(result, /Floor undecided.*Confirm Floor.*Confirm Enclosure/);
});

test('CA4-217/S5-S7: device cards show HA name, template and location', () => {
  let result = card('actuator_entity', {entity_id: 'light.cucina_led'},
    {kind: 'actuator', section: 'devices', templateId: 'layer2.channel.ha_light_v1',
      location: {scope: 'room', room_id: 'cucina'}}).text;
  assert.match(result, /LED cucina.*Home Assistant light.*Cucina/);
  result = card('discovery_entity', {binding: {entity_id: 'sensor.outdoor'}},
    {kind: 'sensor', section: 'devices', templateId: 'layer2.environmental.temperature',
      decisions: ['/where']}).text;
  assert.match(result, /sensor.outdoor.*Temperature sensor.*Confirm Location/);
  assert.doesNotMatch(result, /Confirm Sensor ID|Confirm Fact type/);
  assert.doesNotMatch(result, /Cucina/);
});

test('CA4-217/S8-S9: person card names linked user and accept opens draft', () => {
  const {panel, text} = card('person_user', {display_name: 'Stefano', ha_person_id: 'source',
    ha_user_id: 'user1'},
    {kind: 'person', section: 'people', operation: 'replace'});
  assert.match(text, /Stefano.*Stefano HA/);
  panel._formSchemas = {person: {}};
  panel._items.person = [{object_id: 'source', definition: {display_name: 'Stefano'}}];
  panel._startSuggestion(panel._suggestions[0]);
  assert.equal(panel._draft.payload.ha_user_id, 'user1');
  assert.equal(panel._draft.current.definition.display_name, 'Stefano');
});
