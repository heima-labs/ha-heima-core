import test from 'node:test';
import assert from 'node:assert/strict';
import {addressFor, parseAddress} from '../src/addresses.js';
import {formKinds, makeEdit, savedEdit, objectIdFor, ownerLayer, topErrors} from '../src/forms.js';

globalThis.HTMLElement = class {};
globalThis.window = {location: {href: 'http://localhost/heima/notifications'},
  history: {pushState: () => {}}};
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

test('Notifications section lists recipients and opens the generic form', () => {
  assert.deepEqual(formKinds.notifications, ['recipient']);
  const path = addressFor('notifications', 'recipient', 'family/a');
  assert.deepEqual(parseAddress(path), {section: 'notifications', type: 'recipient', id: 'family/a'});
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  panel._t = key => key;
  panel._address = {section: 'notifications'};
  panel._renderSuggestions = () => '';
  panel._items = {recipient: [{object_id: 'installer'}]};
  panel._descriptors = [];
  panel._loadingData = false;
  panel._baseGeneration = 'g1';
  panel._dataError = false;
  panel._formSchemas = {recipient: {object_kind: 'recipient', templates: [], fields: [
    {field_path: '/recipient_id', widget: 'text', required_decision: true},
    {field_path: '/ha_person_id', widget: 'ha_picker', default: null},
    {field_path: '/endpoints', widget: 'list', default: [], item_fields: []},
    {field_path: '/administrator', widget: 'boolean', default: false},
  ]}};
  panel._revealDraft = () => {};
  let opened;
  panel._navigate = (...args) => { opened = args; };
  const rendered = panel._renderAdmin('notifications');
  const callbacks = templates(rendered).flatMap(item => item.values.map((value, index) =>
    ({value, before: item.strings[index]}))).filter(item => typeof item.value === 'function' &&
      item.before.includes('@click='));
  callbacks[0].value();
  assert.deepEqual(opened, ['notifications', 'recipient', 'installer']);
  callbacks.at(-1).value();
  assert.equal(panel._draft.kind, 'recipient');
  assert.deepEqual(panel._draft.payload, {recipient_id: '', ha_person_id: null,
    endpoints: [], administrator: false});
});

test('recipient add and edit use Layer 6 and the complete payload', () => {
  const payload = {recipient_id: 'installer', ha_person_id: null, endpoints: [], administrator: true};
  assert.equal(objectIdFor('recipient', payload), 'installer');
  assert.equal(ownerLayer('recipient'), 'layer6');
  assert.deepEqual(makeEdit('recipient', 'installer', payload), {
    owner_layer: 'layer6', object_kind: 'recipient', object_id: 'installer',
    operation: 'add', expected_fingerprint: null, payload,
  });
  assert.deepEqual(savedEdit({object_kind: 'recipient', object_id: 'installer', fingerprint: 'old'},
    'replace', payload), {owner_layer: 'layer6', object_kind: 'recipient', object_id: 'installer',
    operation: 'replace', expected_fingerprint: 'old', payload});
});

test('CA4-242/D5: HA person selection stages only Recipient fields', async () => {
  const instance = Object.create(globalThis.HeimaPanel.prototype);
  instance._draft = {kind: 'recipient', id: '', payload: {recipient_id: 'e2e_resident',
    ha_person_id: null, endpoints: [{service: 'notify.e2e_sink', supports_actions: false}],
    administrator: true}, touchedPaths: []};
  instance._edits = [];
  instance._baseGeneration = 'g1';
  instance._validateSerial = 0;
  instance._loadDraftNeed = () => {};
  instance.hass = {callWS: async request => {
    if (request.type === 'person/list') return {storage: [{id: 'admin', user_id: 'user_admin'}]};
    assert.equal(request.type, 'heima/v3/change_set/validate_edit');
    return {errors: Object.keys(request.edit.payload).length === 4 ? [] : [{
      object_kind: 'recipient', object_id: 'e2e_resident', field_path: '/payload',
      code: 'required', params: {}}]};
  }};
  instance._setField = (path, value) => { instance._draft.payload[path.slice(1)] = value; };
  instance._validateDraft = () => {};
  await instance._setHAPickerField('/ha_person_id', 'admin', 'person');
  await instance._stageDraft();
  assert.deepEqual(Object.keys(instance._draft?.payload || instance._edits[0].payload).sort(),
    ['administrator', 'endpoints', 'ha_person_id', 'recipient_id']);
  assert.deepEqual(instance._errors, []);
});

test('CA4-242/D5: unmatched Recipient field error names the extra key', () => {
  const instance = Object.create(globalThis.HeimaPanel.prototype);
  instance._draft = {kind: 'recipient', id: 'installer', payload: {recipient_id: 'installer',
    ha_person_id: null, endpoints: [], administrator: true, ha_user_id: 'old'}};
  instance._errors = [{object_kind: 'recipient', object_id: 'installer',
    field_path: '/ha_user_id', code: 'invalid_value', params: {}}];
  instance._t = key => key;
  const schema = [{field_path: '/recipient_id'}, {field_path: '/ha_person_id'},
    {field_path: '/endpoints'}, {field_path: '/administrator'}];
  const errors = topErrors(instance._errors, instance._draft.payload, instance._errorOwner(), schema);
  assert.equal(errors.length, 1);
  assert.ok(templates(instance._renderError(errors[0], true)).some(item =>
    item.values.includes('field.ha_user_id')));
});
