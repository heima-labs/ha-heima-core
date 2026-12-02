import test from 'node:test';
import assert from 'node:assert/strict';
import {addressFor, parseAddress} from '../src/addresses.js';
import {formKinds, makeEdit, savedEdit, objectIdFor, ownerLayer} from '../src/forms.js';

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
