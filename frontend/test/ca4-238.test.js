import assert from 'node:assert/strict';
import test from 'node:test';

globalThis.HTMLElement = class {};
globalThis.window = {location: {href: 'http://localhost/heima/automations'}};
globalThis.customElements = {define: (_name, component) => { globalThis.HeimaPanel = component; }};
await import('../src/panel.js');

function templates(value) {
  if (Array.isArray(value)) return value.flatMap(templates);
  if (!value?.strings || !value?.values) return [];
  return [value, ...value.values.flatMap(templates)];
}

function markup(value) {
  if (Array.isArray(value)) return value.map(markup).join('');
  if (value?.strings && value?.values) return value.strings.map((part, i) =>
    part + markup(value.values[i])).join('');
  return typeof value === 'string' || typeof value === 'number' ? String(value) : '';
}

function panel(rooms) {
  const instance = Object.create(globalThis.HeimaPanel.prototype);
  instance.hass = {locale: {language: 'en'}, callWS: async () => ({goals: []})};
  instance._session = {roles: ['administrator']};
  instance._address = {section: 'automations'};
  instance._items = {room: rooms};
  instance._edits = [];
  instance._goalsByRoom = {};
  instance._goalsSerial = 0;
  instance._baseGeneration = 'g';
  instance._descriptors = [];
  instance._renderSuggestions = () => '';
  return instance;
}

const bedroom = {object_id: 'bedroom', definition: {display_name: 'Camera da letto'}};
const unnamed = {object_id: 'unnamed', definition: {display_name: null}};

test('CA4-238/S4: object list and goal Room use display name', () => {
  const instance = panel([bedroom]);
  instance._goalsByRoom = {bedroom: {goals: [{label_key: 'goal.light'}]}};
  assert.match(markup(instance._renderAdmin('house')), /Camera da letto/);
  assert.match(markup(instance._renderGoals()), /<h4>Camera da letto<\/h4>/);
  assert.doesNotMatch(markup(instance._renderGoals()), /Room bedroom/);
});

test('CA4-238/S5: unnamed object and goal Room use id', () => {
  const instance = panel([unnamed]);
  instance._goalsByRoom = {unnamed: {goals: [{label_key: 'goal.light'}]}};
  assert.match(markup(instance._renderAdmin('house')), /unnamed<\/ha-button>/);
  assert.match(markup(instance._renderGoals()), /<h4>unnamed<\/h4>/);
});

test('CA4-238/S6: only Rooms with offered goals have headings', () => {
  const instance = panel([bedroom, unnamed]);
  instance._goalsByRoom = {bedroom: {goals: [{label_key: 'goal.light'}]}, unnamed: {goals: []}};
  const view = markup(instance._renderGoals());
  assert.match(view, /<h4>Camera da letto<\/h4>/);
  assert.doesNotMatch(view, /<h4>unnamed<\/h4>/);
});

test('CA4-238/S7: no offered goals has one empty line', () => {
  const instance = panel([bedroom, unnamed]);
  instance._goalsByRoom = {bedroom: {goals: []}, unnamed: {goals: []}};
  const view = markup(instance._renderGoals());
  assert.match(view, /No goal is available yet: add a device to a room/);
  assert.doesNotMatch(view, /<h4>/);
});

test('CA4-238/S8: failed goals query shows error and retry reloads', async () => {
  const instance = panel([bedroom]);
  let calls = 0;
  instance.hass.callWS = async () => { calls += 1; if (calls === 1) throw Error('offline');
    return {goals: [{label_key: 'goal.light'}]}; };
  await instance._loadGoals();
  const view = instance._renderGoals();
  assert.match(markup(view), /Retry/);
  assert.doesNotMatch(markup(view), /No goal is available yet/);
  const retry = templates(view).flatMap(template => template.values.map((value, i) =>
    template.strings[i].includes('@click=') ? value : null)).find(value => typeof value === 'function');
  await retry();
  assert.equal(calls, 2);
  assert.match(markup(instance._renderGoals()), /<h4>Camera da letto<\/h4>/);
});

test('untranslated notify service choice shows its value', () => {
  const instance = panel([]);
  instance._draft = {kind: 'recipient', payload: {service: 'notify.mobile_app_phone'}};
  instance._renderErrors = () => '';
  const view = instance._renderSchemaScalar({widget: 'choice', choices: ['notify.mobile_app_phone']},
    'notify.mobile_app_phone', '/service', 'service', false, false);
  assert.match(markup(view), /notify.mobile_app_phone<\/option>/);
});
