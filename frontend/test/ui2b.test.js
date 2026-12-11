import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {bindGoalNeedChannel, formKinds} from '../src/forms.js';

globalThis.HTMLElement = class {};
globalThis.window = {location: {href: 'http://localhost/'}};
globalThis.customElements = {define: (_name, component) => { globalThis.HeimaPanel = component; }};
await import('../src/panel.js');

test('CA4-243/V1: form source has only HA controls; top tabs are the native exception', () => {
  const source = readFileSync(new URL('../src/panel.js', import.meta.url), 'utf8');
  assert.doesNotMatch(source, /<(?:input|select|details)\b/);
  const nativeButtons = [...source.matchAll(/<button\b/g)];
  assert.equal(nativeButtons.length, 1);
  assert.match(source, /<button\s+role="tab"/);
  for (const tag of ['ha-button', 'ha-input', 'ha-select', 'ha-checkbox',
    'ha-expansion-panel', 'ha-card']) assert.match(source, new RegExp(`<${tag}\\b`));
});

test('CA4-243/V1: checkbox and switch names come from their field labels', () => {
  const names = new Map();
  const toggle = (tag, text) => ({
    closest: () => ({childNodes: [{nodeType: 3, textContent: text}]}),
    getAttribute: () => null,
    hasAttribute: () => false,
    setAttribute: (key, value) => names.set(tag + key, value),
  });
  const checkbox = toggle('checkbox', 'Confirm location');
  const sw = toggle('switch', 'Enabled');
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  panel.shadowRoot = {querySelectorAll: selector =>
    selector === 'ha-checkbox, ha-switch' ? [checkbox, sw] : []};
  panel._syncHaControls();
  assert.equal(names.get('checkboxaria-label'), 'Confirm location');
  assert.equal(names.get('switcharia-label'), 'Enabled');
});

test('CA4-243/V1: HA select uses selected detail and forwards the new value', () => {
  const listeners = new Map();
  const select = {
    value: 'old',
    closest: () => ({childNodes: [{nodeType: 3, textContent: 'Location'}]}),
    getAttribute: () => null,
    hasAttribute: () => false,
    setAttribute: () => {},
    querySelectorAll: () => [{value: 'new', textContent: 'Kitchen'}],
    addEventListener: (name, callback) => listeners.set(name, callback),
    dispatchEvent: event => { listeners.get(event.type)?.({target: select}); },
  };
  let observed;
  listeners.set('change', event => { observed = event.target.value; });
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  panel.shadowRoot = {querySelectorAll: selector => selector === 'ha-select' ? [select] : []};
  panel._syncHaControls();
  assert.equal(select.label, 'Location');
  assert.deepEqual(select.options, [{value: 'new', label: 'Kitchen'}]);
  listeners.get('selected')({detail: {value: 'new'}});
  assert.equal(select.value, 'new');
  assert.equal(observed, 'new');
});

test('UI-2 finding 2: skipped first bundle member cannot shift a goal channel need', () => {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  const descriptor = {member_channel_pairs: {
    unknown_intent: [], light_state: [{channel_kind: 'light', actuation_adapter_id: 'ha_light'}]},
  legal_action_intents: ['light_state']};
  const bundle = [{action_intent: 'unknown_intent', actuator_id: ''},
    {action_intent: 'light_state', actuator_id: '', controlled_channel: ''}];
  const payload = {canonical_descriptor_configuration: {bundle}};
  panel._draft = {payload, descriptor};
  const need = {kind: 'channel', actuation_adapter_ids: ['ha_light']};
  assert.equal(panel._goalNeedMember(need), bundle[1]);
  const result = bindGoalNeedChannel(payload, descriptor, {actuator_id: 'kitchen_light',
    channels: [{channel_kind: 'light', actuation_adapter_id: 'ha_light', controlled_channel: 'power'}]});
  assert.equal(result.canonical_descriptor_configuration.bundle[0].actuator_id, '');
  assert.equal(result.canonical_descriptor_configuration.bundle[1].actuator_id, 'kitchen_light');
});

test('UI-2 finding 1: generated producer goal step is named for presence', () => {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  panel.hass = {locale: {language: 'en'}};
  assert.equal(panel._goalNeedLabel({kind: 'generated_producer'}), 'Presence sensor');
  panel.hass.locale.language = 'it';
  assert.equal(panel._goalNeedLabel({kind: 'generated_producer'}), 'Sensore di presenza');
});

test('UI-2 finding 3: guard profiles are listed in System only', () => {
  assert.ok(formKinds.system.includes('guard_profile'));
  assert.ok(!formKinds.automations.includes('guard_profile'));
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  panel.hass = {locale: {language: 'en'}};
  panel._items = {guard_profile: [{object_id: 'kitchen_guards', definition: {}}]};
  panel._edits = [];
  panel._suggestions = [];
  panel._descriptors = [];
  panel._address = {section: 'system', type: 'guard_profile'};
  const text = JSON.stringify(panel._renderAdmin('system'));
  assert.match(text, /kitchen_guards/);
  assert.match(text, /Add Guard profile/);
  assert.equal(panel._hasInspector('system', true), false);
  panel._selected = panel._items.guard_profile[0];
  assert.equal(panel._hasInspector('system', true), true);
});
