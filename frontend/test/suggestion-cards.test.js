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

function templateValues(value, found = []) {
  if (Array.isArray(value)) value.forEach(item => templateValues(item, found));
  else if (value?.strings && value?.values) {
    found.push(...value.values);
    value.values.forEach(item => templateValues(item, found));
  }
  return found;
}

function templates(value, found = []) {
  if (Array.isArray(value)) value.forEach(item => templates(item, found));
  else if (value?.strings && value?.values) {
    found.push(value);
    value.values.forEach(item => templates(item, found));
  }
  return found;
}

function evidenceBatch() {
  const where = {scope: 'room', room_id: 'cucina'};
  const {panel} = card('discovery_entity', {}, {kind: 'sensor', section: 'devices'});
  const suggestions = ['one', 'two'].map(id => ({key: {source: 'discovery_entity', source_id: id},
    object_kind: 'sensor', template_id: 'layer2.occupancy_evidence', suggested_location: where,
    required_decisions: ['/where', '/fact_type', '/physical_evidence_admission'],
    definition: {sensor_id: `cucina_motion_${id}`, fact_type: 'occupancy.evidence.motion.placeholder',
      correlation_group: 'sensor:placeholder', where, binding: {entity_id: `binary_sensor.${id}`}}}));
  panel._formSchemas = {sensor: {fields: [
    {field_path: '/physical_evidence_admission', widget: 'choice', choices: ['immediate', 'corroborating']},
    {field_path: '/physical_evidence_vacancy', widget: 'choice', choices: ['required', 'sufficient']},
  ]}};
  panel._revealDraft = () => {};
  panel._baseGeneration = 'generation';
  panel._startSensorBatch(suggestions);
  return panel;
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

test('ONB-2b CA4-229/S11: Sensor batch prefills admission and confirms fact type per row', async () => {
  const where = {scope: 'room', room_id: 'cucina'};
  const {panel} = card('discovery_entity', {}, {kind: 'sensor', section: 'devices'});
  panel._suggestions = ['one', 'two'].map(id => ({key: {source: 'discovery_entity', source_id: id},
    object_kind: 'sensor', template_id: 'layer2.occupancy_evidence', suggested_location: where,
    required_decisions: ['/where', '/fact_type', '/physical_evidence_admission'],
    definition: {sensor_id: `cucina_motion_${id}`, fact_type: 'occupancy.evidence.motion.placeholder',
      correlation_group: 'sensor:placeholder', where, binding: {entity_id: `binary_sensor.${id}`}}}));
  panel._formSchemas = {sensor: {}};
  panel._revealDraft = () => {};
  panel._baseGeneration = 'generation';
  panel._startSensorBatch(panel._suggestions);
  const section = panel._draft.sensorBatch[0];
  assert.equal(section.rows.length, 2);
  assert.ok(section.rows.every(row => row.payload.physical_evidence_admission === 'immediate' &&
    row.payload.physical_evidence_vacancy === 'required'));
  section.confirmed = true;
  let calls = 0;
  panel.hass.callWS = async () => { calls += 1; return {errors: []}; };
  await panel._stageSensorBatch();
  assert.equal(calls, 0);
  assert.deepEqual(panel._errors.map(error => [error.object_id, error.field_path]), [
    ['cucina_motion', '/fact_type'], ['cucina_motion_2', '/fact_type'],
  ]);
  section.rows[0].confirmed = ['/fact_type'];
  await panel._stageSensorBatch();
  assert.equal(calls, 0);
  assert.deepEqual(panel._errors.map(error => [error.object_id, error.field_path]), [
    ['cucina_motion_2', '/fact_type'],
  ]);
  section.rows[1].confirmed = ['/fact_type'];
  section.rows[1].payload.physical_evidence_admission = 'corroborating';
  await panel._stageSensorBatch();
  assert.equal(calls, 2);
  assert.deepEqual(panel._edits.map(edit => edit.object_id), ['cucina_motion', 'cucina_motion_2']);
  assert.equal(panel._edits[0].payload.physical_evidence_admission, 'immediate');
  assert.equal(panel._edits[1].payload.physical_evidence_admission, 'corroborating');
});

test('ONB-2b CA4-229/S12: mixed Sensor batch has two sections and sibling has no checkbox', () => {
  const where = {scope: 'room', room_id: 'cucina'};
  const {panel} = card('discovery_entity', {}, {kind: 'sensor', section: 'devices'});
  panel._suggestions = [
    {key: {source: 'discovery_entity', source_id: 'temperature'}, object_kind: 'sensor',
      template_id: 'layer2.environmental.temperature', suggested_location: where, room_id: 'cucina',
      definition: {sensor_id: 'cucina_temperature', fact_type: 'room_signal.temperature.cucina_temperature', where}},
    {key: {source: 'discovery_entity', source_id: 'motion'}, object_kind: 'sensor',
      template_id: 'layer2.occupancy_evidence', suggested_location: where, room_id: 'cucina',
      definition: {sensor_id: 'cucina_motion', fact_type: 'occupancy.evidence.motion.cucina_motion', where}},
    {key: {source: 'device_sibling', source_id: 'sibling'}, object_kind: 'sensor',
      suggested_location: where, room_id: 'cucina', definition: {sensor_id: 'sibling', where}},
  ];
  panel._formSchemas = {sensor: {}};
  panel._revealDraft = () => {};
  const rendered = panel._renderSuggestions('devices');
  assert.equal(templateValues(rendered).filter(value => value === panel._t('select_suggestion')).length, 2);
  panel._startSensorBatch(panel._suggestions.slice(0, 2));
  assert.deepEqual(panel._draft.sensorBatch.map(section => section.kind), ['environmental', 'evidence']);
  assert.match(textOf(panel._renderSensorBatch()), /Environmental sensors/);
  assert.match(textOf(panel._renderSensorBatch()), /Occupancy evidence sensors/);
});

test('ONB-2b-fix CA4-229/S11: edited kind derives the row id and empty kind is required', async () => {
  const panel = evidenceBatch();
  const section = panel._draft.sensorBatch[0];
  section.confirmed = true;
  section.rows[0].confirmed = ['/fact_type'];
  section.rows.forEach(row => { row.payload.physical_evidence_admission = 'immediate'; });
  panel._setSensorBatchKind(0, 1, '');
  let calls = 0;
  panel.hass.callWS = async () => { calls += 1; return {errors: []}; };
  await panel._stageSensorBatch();
  assert.equal(calls, 0);
  assert.deepEqual(panel._errors.map(error => [error.object_id, error.field_path, error.code]),
    [['cucina_motion_2', '/fact_type', 'required']]);
  panel._setSensorBatchKind(0, 1, 'presence');
  await panel._stageSensorBatch();
  assert.deepEqual(panel._edits.map(edit => [edit.object_id, edit.payload.fact_type]), [
    ['cucina_motion', 'occupancy.evidence.motion.cucina_motion'],
    ['cucina_presence', 'occupancy.evidence.presence.cucina_presence'],
  ]);
});

test('ONB-2b-fix CA4-229/S11: row vacancy staging error sits at row two field', async () => {
  const panel = evidenceBatch();
  const section = panel._draft.sensorBatch[0];
  section.confirmed = true;
  section.rows.forEach(row => {
    row.confirmed = ['/fact_type'];
    row.payload.physical_evidence_admission = 'immediate';
  });
  panel.hass.callWS = async ({edit}) => ({errors: edit.object_id === 'cucina_motion_2'
    ? [{object_kind: 'sensor', object_id: edit.object_id,
      field_path: '/physical_evidence_vacancy', code: 'required', params: {}}] : []});
  await panel._stageSensorBatch();
  assert.equal(panel._edits.length, 0);
  const rows = templates(panel._renderSensorBatch()).filter(item => item.strings.join('').includes('sensor-batch-row'));
  assert.equal(rows.length, 2);
  const vacancyLabels = rows.map(row => templates(row).find(item =>
    item.strings.join('').includes('<label>') &&
    item.values.includes(panel._t('field.physical_evidence_vacancy'))));
  assert.doesNotMatch(textOf(vacancyLabels[0]), /This value is required/);
  assert.match(textOf(vacancyLabels[1]), /This value is required/);
  const errorSlot = vacancyLabels[1].values.findIndex(value =>
    textOf(value).includes('This value is required'));
  assert.match(vacancyLabels[1].strings[errorSlot], /<\/ha-select>$/);
  assert.match(vacancyLabels[1].strings[errorSlot + 1], /^<\/label>/);
  assert.equal(templates(rows[1]).filter(item => item.strings.join('').includes('field-error')).length, 1);
});

test('ONB-2b-fix CA4-229/S11: null-path staging error sits at row top', async () => {
  const panel = evidenceBatch();
  const section = panel._draft.sensorBatch[0];
  section.confirmed = true;
  section.rows.forEach(row => {
    row.confirmed = ['/fact_type'];
    row.payload.physical_evidence_admission = 'immediate';
  });
  panel.hass.callWS = async ({edit}) => ({errors: edit.object_id === 'cucina_motion_2'
    ? [{object_kind: 'sensor', object_id: edit.object_id, field_path: null,
      code: 'required', params: {}}] : []});
  await panel._stageSensorBatch();
  const rows = templates(panel._renderSensorBatch()).filter(item => item.strings.join('').includes('sensor-batch-row'));
  assert.equal(rows.length, 2);
  assert.doesNotMatch(textOf(rows[0]), /This value is required/);
  assert.match(textOf(rows[1]), /This value is required/);
});

test('ONB-2b-fix CA4-229/S11: changed section Room meets its decision', async () => {
  const panel = evidenceBatch();
  panel._setSensorBatchWhere(0, {scope: 'room', room_id: 'soggiorno'});
  panel._draft.sensorBatch[0].rows.forEach(row => {
    row.confirmed = ['/fact_type'];
    row.payload.physical_evidence_admission = 'immediate';
  });
  panel.hass.callWS = async () => ({errors: []});
  await panel._stageSensorBatch();
  assert.deepEqual(panel._edits.map(edit => edit.object_id), ['soggiorno_motion', 'soggiorno_motion_2']);
});

test('ONB-2b-fix CA4-229/S11: batch choices follow Sensor schema', () => {
  const panel = evidenceBatch();
  panel._formSchemas.sensor.fields[0].choices = ['corroborating'];
  panel._formSchemas.sensor.fields[1].choices = ['sufficient'];
  const values = templates(panel._renderSensorBatch()).filter(item =>
    item.strings.join('').includes('<option value=')).map(item => item.values[0]);
  assert.ok(values.includes('corroborating'));
  assert.ok(values.includes('sufficient'));
  assert.equal(values.includes('immediate'), false);
  assert.equal(values.includes('required'), false);
});
