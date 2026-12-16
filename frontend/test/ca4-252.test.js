import test from 'node:test';
import assert from 'node:assert/strict';

globalThis.HTMLElement = class {};
globalThis.window = {location: {href: 'http://localhost/'}};
globalThis.customElements = {define: (_name, component) => { globalThis.HeimaPanel = component; }};
await import('../src/panel.js');

function markup(value) {
  if (Array.isArray(value)) return value.map(markup).join('');
  if (value?.strings && value?.values) return value.strings.map((part, index) =>
    part + markup(value.values[index])).join('');
  return value == null ? '' : String(value);
}

function suggestion(id, source = 'discovery_entity') {
  const where = {scope: 'room', room_id: 'studio'};
  return {key: {source, source_id: id}, room_id: 'studio', object_kind: 'sensor',
    template_id: 'layer2.occupancy_evidence', suggested_location: where,
    required_decisions: [], definition: {sensor_id: `studio_${id}`,
      display_name: `Sensor ${id}`, fact_type: 'occupancy.evidence.motion.detected',
      where, binding: {entity_id: `binary_sensor.${id}`}}};
}

function panel(ids = ['motion', 'radar'], met = false) {
  const instance = Object.create(globalThis.HeimaPanel.prototype);
  instance.hass = {locale: {language: 'en'}, states: {}, callWS: async message =>
    message.type === 'heima/v3/goals/list'
      ? {goals: [], staged_reactions: [{reaction_id: 'studio_goal', needs: instance._draftNeeds}]}
      : {errors: []}};
  instance._items = {room: [{object_id: 'studio', definition: {display_name: 'Studio'}}],
    sensor: []};
  instance._edits = [];
  instance._errors = [];
  instance._changeGroups = [{id: 'goal-group', type: 'goal', editKeys: [], section: 'automations'}];
  instance._suggestions = ids.map(id => suggestion(id));
  instance._formSchemas = {sensor: {fields: [
    {field_path: '/physical_evidence_admission', choices: ['immediate', 'corroborating']},
    {field_path: '/physical_evidence_vacancy', choices: ['required', 'sufficient']},
  ]}};
  instance._baseGeneration = 'base';
  instance._validateSerial = 0;
  instance._needSerial = 0;
  instance._nestedStack = [];
  instance._goalStep = 1;
  instance._draftNeeds = [{kind: 'generated_producer', met,
    suggestion_keys: instance._suggestions.map(item => item.key)}];
  instance._draft = {kind: 'reaction', goalLabel: 'Presence goal', changeGroupId: 'goal-group',
    descriptor: {}, payload: {reaction_id: 'studio_goal', subject: {scope: 'room', room_id: 'studio'},
      canonical_descriptor_configuration: {bundle: []}}, needsAnswered: true};
  instance._revealDraft = () => {};
  instance._validateDraft = () => {};
  instance.requestUpdate = () => {};
  return instance;
}

test('CA4-252/S1: two checked suggestions stage in one nested Sensor batch', async () => {
  const instance = panel();
  instance._setGoalSensorChecked(0, instance._suggestions.map(item => instance._goalSensorKey(item)));
  assert.match(markup(instance._renderGoalNeedCards()), /Use selection \(2\)/);
  instance._startGoalSensorBatch(instance._suggestions);
  assert.equal(instance._draft.sensorBatch[0].rows.length, 2);
  assert.equal(instance._draft.sensorBatch[0].where.room_id, 'studio');
  assert.equal(instance._draft.sensorBatch[0].rows[0].payload.physical_evidence_admission, 'immediate');
  assert.match(markup(instance._renderSensorBatch()), /Add to the automation.*Back to the automation/s);
  assert.equal(instance._draft.changeGroupId, 'goal-group');
  instance._draft.sensorBatch[0].confirmed = true;
  for (const row of instance._draft.sensorBatch[0].rows) {
    row.payload.physical_evidence_admission = 'immediate';
  }
  await instance._stageSensorBatch();
  assert.equal(instance._edits.filter(edit => edit.object_kind === 'sensor').length, 2);
  assert.equal(instance._draft.kind, 'reaction');
  assert.equal(instance._goalStep, 2);
  assert.equal(instance._changeGroups.length, 1);
  assert.equal(instance._changeGroups[0].type, 'goal');
  assert.equal(instance._changeGroups[0].editKeys.length, 2);
  assert.equal(instance._draft.stagedEditKeys.length, 2);
});

test('CA4-252/S2: no check disables primary and keeps HA creation', () => {
  const view = markup(panel()._renderGoalNeedCards());
  assert.match(view, /class="primary"\s+\?disabled=true/);
  assert.match(view, /Create from an HA entity/);
});

test('CA4-252/S3: device sibling has its own action without checkbox', () => {
  const instance = panel(['motion']);
  instance._suggestions.push(suggestion('sibling', 'device_sibling'));
  instance._draftNeeds[0].suggestion_keys.push(instance._suggestions.at(-1).key);
  const view = markup(instance._renderGoalNeedCards());
  assert.match(view, /Sensor sibling.*Accept/s);
  assert.equal((view.match(/<ha-checkbox/g) || []).length, 1);
});

test('CA4-252/S4: met step names staged Sensors and offers remaining suggestions', () => {
  const instance = panel(['motion', 'radar', 'third'], true);
  instance._edits = ['motion', 'radar'].map(id => ({object_kind: 'sensor', object_id: `studio_${id}`,
    operation: 'add', payload: suggestion(id).definition}));
  const view = markup(instance._renderGoalNeedCards());
  assert.match(view, /Sensor motion.*Sensor radar.*Next.*Add another sensor/s);
  instance._showGoalSensorOffers(0);
  const adding = markup(instance._renderGoalNeedCards());
  assert.match(adding, /Sensor third.*Create from an HA entity/s);
  assert.doesNotMatch(adding, /<ha-checkbox[^>]*>[^<]*<\/ha-checkbox>\s*Sensor motion/);
});

test('CA4-252/S5: active Room evidence Sensor is named as met', () => {
  const instance = panel(['radar'], true);
  instance._items.sensor = [{object_id: 'existing', definition: {display_name: 'Existing motion',
    fact_type: 'occupancy.evidence.motion.detected', where: {scope: 'room', room_id: 'studio'}}}];
  assert.match(markup(instance._renderGoalNeedCards()), /Existing motion.*Add another sensor/s);
});

test('CA4-252/S6: backing out preserves checks and stages nothing', () => {
  const instance = panel();
  const keys = instance._suggestions.map(item => instance._goalSensorKey(item));
  instance._setGoalSensorChecked(0, keys);
  instance._startGoalSensorBatch(instance._suggestions);
  instance._cancelDraft();
  assert.equal(instance._draft.kind, 'reaction');
  assert.equal(instance._goalStep, 1);
  assert.deepEqual(instance._goalSensorChecked(0), keys);
  assert.deepEqual(instance._edits, []);
});
