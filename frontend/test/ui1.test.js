import test from 'node:test';
import assert from 'node:assert/strict';

globalThis.HTMLElement = class {};
globalThis.window = {location: {href: 'http://localhost/'}};
globalThis.customElements = {define: (_name, component) => { globalThis.HeimaPanel = component; }};
await import('../src/panel.js');

function templates(value, found = []) {
  if (Array.isArray(value)) value.forEach(item => templates(item, found));
  else if (value?.strings && value?.values) {
    found.push(value);
    value.values.forEach(item => templates(item, found));
  }
  return found;
}

function panel(kind, payload) {
  const instance = Object.create(globalThis.HeimaPanel.prototype);
  instance.hass = {locale: {language: 'en'}};
  instance._draft = {kind, id: '', payload, touchedPaths: [], saveAttempted: false};
  instance._errors = [];
  instance._items = {room: [{object_id: 'kitchen', definition: {display_name: 'Kitchen'}}]};
  instance._edits = [];
  return instance;
}

test('CA4-242/S7-S8: untouched Administrator error waits for save and reads required', () => {
  const instance = panel('recipient', {recipient_id: 'r', administrator: null});
  instance._errors = [{object_kind: 'recipient', object_id: 'r',
    field_path: '/administrator', code: 'invalid_type', params: {}}];
  assert.deepEqual(instance._visibleFieldErrors('/administrator'), []);
  instance._draft.saveAttempted = true;
  assert.equal(instance._visibleFieldErrors('/administrator')[0].code, 'required');
});

test('CA4-242/S1-S3: nested heading names the automation and Room', () => {
  const instance = panel('actuator', {actuator_id: 'light'});
  instance._draft.deviceFlow = true;
  instance._deviceFlow = {consumer: {kind: 'reaction', payload: {display_name: 'Welcome home',
    subject: {scope: 'room', room_id: 'kitchen'}}}};
  const heading = instance._nestedHeading();
  assert.ok(templates(heading).some(item => item.values.some(value =>
    String(value).includes('Welcome home') && String(value).includes('Kitchen'))));
  assert.equal(instance._nestedBackLabel(), 'Back to the automation');
  assert.equal(instance._nestedSaveLabel(), 'Add to the automation');
  instance._finishDeviceFlow({actuator_id: 'light', display_name: 'Kitchen light'});
  assert.equal(instance._addedToConsumer, 'Kitchen light added');
});

test('CA4-242/S4: standalone guard profile names itself and uses Add', () => {
  const instance = panel('sensor', {sensor_id: 'motion'});
  instance._producerFlow = {step: 'sensor', consumer: {kind: 'guard_profile',
    payload: {guard_profile_id: 'kitchen_guards',
      subject: {scope: 'room', room_id: 'kitchen'}}}};
  const heading = instance._nestedHeading();
  assert.ok(templates(heading).some(item => item.values.includes(
    'For guard profile «kitchen_guards» · Kitchen: add Sensor')));
  assert.equal(instance._nestedBackLabel(), 'Back to guard profile');
  assert.equal(instance._nestedSaveLabel(), 'Add');

  instance._producerFlow.consumer.payload.subject = {scope: 'casa'};
  assert.ok(templates(instance._nestedHeading()).some(item => item.values.includes(
    'For guard profile «kitchen_guards»: add Sensor')));
});

test('CA4-243/S1-S2: Reaction engine fields are in Advanced', () => {
  const instance = panel('reaction', {reaction_id: 'welcome', display_name: 'Welcome home',
    relation_profile: null, subject: {scope: 'room', room_id: 'kitchen'},
    canonical_descriptor_configuration: {trigger: {kind: 'state_transition'},
      bundle: [{actuator_id: 'light'}], guard_profile_id: 'guard'}});
  const rendered = instance._renderReactionFields();
  const values = templates(rendered);
  assert.ok(values.some(item => item.strings.join('').includes('<ha-expansion-panel')));
  assert.ok(values.some(item => item.values.includes('Room: Kitchen')));
  assert.ok(values.some(item => item.values.includes('Advanced')));
});

test('CA4-243/S4: HA person picker carries its field name', () => {
  const instance = panel('person', {ha_person_id: ''});
  instance._haPersons = [];
  instance._personPickerItems = () => [];
  const rendered = instance._renderSchemaScalar({widget: 'ha_picker',
    picker: {registry: 'person'}}, '', '/ha_person_id', 'ha_person_id', false, false,
  'HA person ID');
  assert.ok(templates(rendered).some(item => item.strings.join('').includes('<ha-generic-picker') &&
    item.values.includes('HA person ID')));
});
