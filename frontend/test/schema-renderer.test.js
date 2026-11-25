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

function handler(value, attribute) {
  return templates(value).flatMap(template => template.values.map((item, index) => ({
    item, before: template.strings[index],
  }))).find(entry => typeof entry.item === 'function' && entry.before.includes(`${attribute}=`))?.item;
}

function panelWith(payload) {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  panel._draft = {kind: 'sample', payload, requiredDecisions: []};
  panel._errors = [];
  panel._t = key => key;
  panel._renderErrors = () => [];
  panel._validateDraft = () => {};
  return panel;
}

test('schema renderer labels typed fields and groups advanced fields', () => {
  const panel = panelWith({name: '', enabled: false, floor: null, duration: {seconds: 30},
    mode: 'on', settings: {}});
  const rendered = panel._renderSchemaFields([
    {field_path: '/name', widget: 'text', default: null, required_decision: true},
    {field_path: '/enabled', widget: 'boolean', default: false},
    {field_path: '/floor', widget: 'number', default: null},
    {field_path: '/duration', widget: 'duration', default: {seconds: null}},
    {field_path: '/mode', widget: 'choice', choices: ['on'], default: 'on'},
    {field_path: '/settings', widget: 'map', default: {}, item_fields: [
      {field_path: '', widget: 'text', default: null},
    ]},
    {field_path: '/technical', widget: 'text', default: 'ready', advanced: true},
  ], panel._draft.payload);
  const markup = templates(rendered).map(template => template.strings.join('')).join(' ');
  assert.match(markup, /<input type=/);
  assert.match(markup, /<input type="number"/);
  assert.match(markup, /<select/);
  assert.match(markup, /<details/);
  assert.ok(templates(rendered).some(item => item.values.includes('field.name · required_field')));
  assert.ok(templates(rendered).some(item => item.values.includes('choice.mode.on')));
  panel._errors = [{field_path: '/technical'}];
  assert.ok(templates(panel._renderSchemaFields([
    {field_path: '/technical', widget: 'text', default: 'ready', advanced: true},
  ], panel._draft.payload)).some(item => item.values.includes(true)));
});

test('required decisions remain visible and mandatory when empty', () => {
  const panel = panelWith({admission: null});
  const rendered = panel._renderSchemaField({field_path: '/admission', widget: 'choice',
    choices: ['immediate'], default: null, required_decision: true}, panel._draft.payload, '');
  const select = templates(rendered).find(item => item.strings.join('').includes('<select'));
  assert.ok(select);
  assert.ok(select.values.includes(true));
  assert.ok(templates(rendered).some(item => item.values.includes('field.admission · required_field')));
});

test('variant selection replaces the value and suppresses matched members', () => {
  const field = {field_path: '/profile', widget: 'variant', default: null, variants: [
    {variant: 'null', match: {}, widget: 'text', item_fields: null, default: null},
    {variant: 'room', match: {kind: 'room'}, widget: 'object', item_fields: [
      {field_path: '/kind', widget: 'choice', choices: ['room'], default: 'room'},
      {field_path: '/room_id', widget: 'text', default: ''},
    ], default: {kind: 'room', room_id: ''}},
  ]};
  const panel = panelWith({profile: {kind: 'room', room_id: 'old', stale: true}});
  let rendered = panel._renderSchemaField(field, panel._draft.payload, '');
  handler(rendered, '@change')({target: {value: 'null'}});
  assert.equal(panel._draft.payload.profile, null);
  rendered = panel._renderSchemaField(field, panel._draft.payload, '');
  assert.doesNotMatch(templates(rendered).map(item => item.strings.join('')).join(' '), /<input/);
  handler(rendered, '@change')({target: {value: 'room'}});
  assert.deepEqual(panel._draft.payload.profile, {kind: 'room', room_id: ''});
});

test('new schema list items use item defaults and composite row choices', () => {
  const panel = panelWith({channels: []});
  const field = {field_path: '/channels', widget: 'list', default: [], item_fields: [
    {field_path: '', widget: 'choice', choices: ['ha_switch_v1'], choice_values: [
      { '/channel_kind': 'switch', '/adapter_id': 'ha_switch_v1' },
    ], default: null},
  ]};
  let rendered = panel._renderSchemaField(field, panel._draft.payload, '');
  handler(rendered, '@click')({});
  assert.deepEqual(panel._draft.payload.channels, [null]);
  rendered = panel._renderSchemaField(field, panel._draft.payload, '');
  handler(rendered, '@change')({target: {value: 'ha_switch_v1'}});
  assert.deepEqual(panel._draft.payload.channels, [{channel_kind: 'switch', adapter_id: 'ha_switch_v1'}]);
});
