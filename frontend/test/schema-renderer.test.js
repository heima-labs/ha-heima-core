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
  panel._items = {};
  panel._edits = [];
  return panel;
}

test('CA4-213/S7: map rows add and rename their free text keys', () => {
  const panel = panelWith({interpretation: {mapping: {}}});
  const field = {field_path: '/mapping', widget: 'map', item_fields: [
    {field_path: '', widget: 'variant', variants: [
      {variant: 'boolean', match: {}, widget: 'boolean', default: false},
      {variant: 'string', match: {}, widget: 'text', default: ''},
    ]},
  ]};
  panel._addMapItem('/interpretation/mapping', field.item_fields);
  assert.deepEqual(panel._draft.payload.interpretation.mapping, {'': null});
  panel._renameMapKey('/interpretation/mapping', '', 'on');
  assert.deepEqual(panel._draft.payload.interpretation.mapping, {on: null});
  const rendered = panel._renderSchemaField(field,
    panel._draft.payload.interpretation, '/interpretation');
  const variant = templates(rendered).find(item => item.strings.join('').includes('<select'));
  handler(variant, '@change')({target: {value: 'string'}});
  assert.deepEqual(panel._draft.payload.interpretation.mapping, {on: ''});
});

test('CA4-213/S8: fixed numeric bounds expose exactly two items', () => {
  const panel = panelWith({numeric_bounds: [1, 2]});
  const field = {field_path: '/numeric_bounds', widget: 'list', length: 2,
    item_fields: [{field_path: '', widget: 'number', default: null}]};
  const rendered = panel._renderSchemaField(field, panel._draft.payload, '');
  assert.equal(templates(rendered).filter(item => item.strings.join('').includes('type=')).length, 2);
  assert.doesNotMatch(templates(rendered).map(item => item.strings.join('')).join(''), /add_item/);
});

test('CA4-212/S7: a list item error opens that items Advanced section', () => {
  const panel = panelWith({items: [{technical: 'x'}]});
  panel._errors = [{field_path: '/items/0/technical'}];
  const rendered = panel._renderSchemaField({field_path: '/items', widget: 'list',
    item_fields: [{field_path: '/technical', widget: 'text', advanced: true}]},
  panel._draft.payload, '');
  assert.ok(templates(rendered).some(item => item.strings.join('').includes('<details') &&
    item.values.includes(true)));
});

test('CA4-214/S3: weights render editable key and value rows', () => {
  const panel = panelWith({weights: [{key: 'a', value: 1}]});
  const rendered = panel._renderSchemaField({field_path: '/weights', widget: 'list',
    item_fields: [{field_path: '/key', widget: 'text'},
      {field_path: '/value', widget: 'number'}]}, panel._draft.payload, '');
  const scalars = templates(rendered).filter(item => item.strings.join('').includes('<input type='));
  assert.ok(scalars.some(item => item.values.includes('number')));
  assert.ok(scalars.some(item => item.values.includes('text')));
});

test('CA4-198/S8-S9: HA pickers use schema filters and copy linked ids', async () => {
  const panel = panelWith({binding: {entity_id: ''}, device_id: null, ha_person_id: '', ha_user_id: null,
    ha_area_id: null, floor: null});
  panel._haPersons = [{id: 'person', name: 'Alex'}];
  panel._personPickerItems = () => panel._haPersons.map(person =>
    ({id: person.id, primary: person.name}));
  panel.hass = {callWS: async ({type}) => ({
    'config/entity_registry/list': [{entity_id: 'sensor.temp', device_id: 'dev'}],
    'person/list': {storage: [{id: 'person', user_id: 'user'}]},
    'config/area_registry/list': [{area_id: 'area', floor_id: 'floor'}],
    'config/floor_registry/list': [{floor_id: 'floor', level: 2}],
  })[type]};
  const entity = panel._renderSchemaField({field_path: '/entity_id', widget: 'ha_picker',
    picker: {registry: 'entity', domains: ['sensor'], device_classes: ['temperature']}},
  panel._draft.payload.binding, '/binding');
  assert.ok(templates(entity).some(item => item.values.some(value =>
    Array.isArray(value) && value.includes('temperature'))));
  await handler(entity, '@value-changed')({detail: {value: 'sensor.temp'}});
  assert.equal(panel._draft.payload.device_id, 'dev');
  await panel._setHAPickerField('/ha_person_id', 'person', 'person');
  assert.equal(panel._draft.payload.ha_user_id, 'user');
  const personPicker = panel._renderSchemaField({field_path: '/ha_person_id',
    widget: 'ha_picker', picker: {registry: 'person'}}, panel._draft.payload, '');
  assert.match(templates(personPicker).map(item => item.strings.join('')).join(''), /ha-generic-picker/);
  assert.deepEqual(panel._personPickerItems(), [{id: 'person', primary: 'Alex'}]);
  await panel._setHAPickerField('/ha_area_id', 'area', 'area');
  assert.equal(panel._draft.payload.floor, 2);
  await panel._setHAPickerField('/binding/entity_id', null, 'entity');
  assert.equal(panel._draft.payload.device_id, null);
  await panel._setHAPickerField('/ha_person_id', null, 'person');
  assert.equal(panel._draft.payload.ha_user_id, null);
});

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
