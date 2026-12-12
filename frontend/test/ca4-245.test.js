import test from 'node:test';
import assert from 'node:assert/strict';
import {parseAddress} from '../src/addresses.js';
import en from '../locales/en.json' with {type: 'json'};
import it from '../locales/it.json' with {type: 'json'};

globalThis.HTMLElement = class {};
globalThis.window = {location: {href: 'http://localhost/heima/automations', pathname: '/heima/automations',
  search: ''}, history: {pushState: () => {}, replaceState: () => {}}};
globalThis.customElements = {define: (_name, component) => { globalThis.HeimaPanel = component; }};
await import('../src/panel.js');

function markup(value) {
  if (Array.isArray(value)) return value.map(markup).join('');
  if (value?.strings && value?.values) return value.strings.map((part, index) =>
    part + markup(value.values[index])).join('');
  return value == null ? '' : String(value);
}

function buttonAction(value, label) {
  if (!value?.values) return undefined;
  for (let index = 0; index < value.values.length; index += 1) {
    if (typeof value.values[index] === 'function' &&
        markup(value.values[index + 1]) === label) return value.values[index];
    const nested = buttonAction(value.values[index], label);
    if (nested) return nested;
  }
  return undefined;
}

function panel() {
  const instance = Object.create(globalThis.HeimaPanel.prototype);
  instance.hass = {locale: {language: 'en'}, states: {}};
  instance._address = {section: 'automations'};
  instance._session = {roles: ['administrator'], composed_generation_id: 'g1'};
  instance._reachable = true;
  instance._items = {room: [{object_id: 'kitchen', definition: {display_name: 'Kitchen'}}],
    reaction: [{object_id: 'r1', definition: {display_name: 'First reaction',
      group_label: 'Kitchen lights', subject: {scope: 'room', room_id: 'kitchen'}}},
    {object_id: 'r2', definition: {display_name: 'Second reaction',
      group_label: 'Kitchen lights', subject: {scope: 'room', room_id: 'kitchen'}}}]};
  instance._overview = {automations: [
    {reaction_id: 'r1', display_name: 'First reaction', group_label: 'Kitchen lights',
      group_key: 'kitchen lights', mode: 'trial'},
    {reaction_id: 'r2', display_name: 'Second reaction', group_label: 'Kitchen lights',
      group_key: 'kitchen lights', mode: 'trial'},
  ]};
  instance._edits = [];
  instance._errors = [];
  instance._formSchemas = {};
  instance._descriptors = [];
  instance._groupLabels = {};
  instance._suggestions = [];
  instance._goalsByRoom = {};
  instance._canOfferAction = () => false;
  return instance;
}

function goalDraftPanel() {
  const instance = panel();
  instance._address = parseAddress('/heima/automations/goal?room=kitchen&step=review');
  instance._draft = {kind: 'reaction', goalLabel: 'Turn on the light', payload: {
    reaction_id: 'new_reaction', subject: {scope: 'room', room_id: 'kitchen'},
    canonical_descriptor_configuration: {bundle: []}}};
  instance._draftNeeds = [];
  instance._baseGeneration = 'g1';
  instance._missingSuggestionDecision = () => null;
  instance._loadPanelReads = () => {};
  instance.requestUpdate = () => {};
  instance.hass.callWS = async () => ({errors: []});
  return instance;
}

test('CA4-245/S31: goal Review add to changes leaves the goal address', async () => {
  const instance = goalDraftPanel();
  let path;
  window.history.pushState = (_state, _title, value) => { path = value; };
  await instance._stageDraft();
  assert.equal(path, '/heima/automations');
  assert.equal(instance._draft, null);
  assert.equal(instance._address.section, 'automations');
  assert.equal(instance._address.type, undefined);
});

test('CA4-245/S31 first start: goal Review returns to the goals step', async () => {
  const instance = goalDraftPanel();
  instance._setupActive = true;
  instance._setupStep = 'automations';
  let navigated = false;
  window.history.pushState = () => { navigated = true; };
  await instance._stageDraft();
  assert.equal(navigated, false);
  assert.equal(instance._draft, null);
  assert.equal(instance._address.type, 'goal');
});

test('CA4-245/S15: resident goal and changes addresses show Overview', () => {
  const instance = panel();
  instance._session.roles = ['resident'];
  for (const address of ['/heima/automations/goal', '/heima/changes']) {
    instance._address = parseAddress(address);
    const view = markup(instance.render());
    assert.match(view, /<h2>Overview<\/h2>/);
    assert.doesNotMatch(view, /<h2>Changes<\/h2>/);
  }
});

test('CA4-245/S18: Actuator page has read-only settings and no details column', () => {
  const instance = panel();
  instance._address = {section: 'devices', type: 'actuator', id: 'opaque-id'};
  instance._selected = {object_kind: 'actuator', object_id: 'opaque-id',
    definition: {display_name: 'Kitchen lamp', where: {scope: 'room', room_id: 'kitchen'}},
    used_by: ['r1', 'r2']};
  instance._formSchemas.actuator = {fields: [{field_path: '/display_name', widget: 'text'},
    {field_path: '/where', widget: 'variant', variants: [{variant: 'room', widget: 'object',
      match: {scope: 'room'}, default: {scope: 'room', room_id: null},
      item_fields: [{field_path: '/room_id', widget: 'choice', reference: 'room',
        choices: ['kitchen']}]}]}]};
  const view = markup(instance.render());
  assert.match(view, /Kitchen.*Kitchen lamp/s);
  assert.match(view, /Change/);
  assert.match(view, /<h3>Settings<\/h3>/);
  assert.match(view, /Used by.*First reaction.*Second reaction/s);
  assert.match(view, /Removing this device can make these automations invalid/);
  assert.match(view, /readonly/);
  assert.match(view, /\?disabled=true/);
  assert.doesNotMatch(view, /<aside|<pre|opaque-id/);
});

test('CA4-245 object headings and Conditions removal use house words in both locales', () => {
  for (const [language, labels] of [['en', en], ['it', it]]) {
    const instance = panel();
    instance.hass.locale.language = language;
    instance._address = {section: 'automations', type: 'guard_profile', id: 'opaque-id'};
    instance._selected = {object_kind: 'guard_profile', object_id: 'opaque-id',
      definition: {display_name: 'Room conditions'}, used_by: []};
    instance._formSchemas.guard_profile = {fields: []};
    const view = markup(instance._renderObjectPage());
    assert.match(view, new RegExp(`<h3>${labels.settings}</h3>`));
    assert.match(view, new RegExp(labels.guard_profile_removal_consequence.replaceAll('.', '\\.')));
    assert.equal(labels['kind.guard_profile'], language === 'en' ? 'Conditions' : 'Condizioni');
    assert.doesNotMatch(view, /guard profile|profilo di guardia/i);
  }
});

test('CA4-245/S19: Actuator page names dependent Reactions and removal consequence', () => {
  const instance = panel();
  instance._address = {section: 'devices', type: 'actuator', id: 'opaque-id'};
  instance._selected = {object_kind: 'actuator', object_id: 'opaque-id',
    definition: {display_name: 'Kitchen lamp'}, used_by: ['r1', 'r2']};
  instance._formSchemas.actuator = {fields: []};
  const view = markup(instance._renderObjectPage());
  assert.match(view, /Used by.*First reaction.*Second reaction/s);
  assert.match(view, /Removing this device can make these automations invalid/);
});

test('CA4-245 object settings use names instead of engine IDs', () => {
  const instance = panel();
  instance._address = {section: 'automations', type: 'reaction', id: 'r1'};
  instance._items.actuator = [{object_id: 'internal_lamp',
    definition: {display_name: 'Kitchen lamp'}}];
  instance._selected = {object_kind: 'reaction', object_id: 'r1', definition: {
    display_name: 'First reaction', subject: {scope: 'room', room_id: 'kitchen'},
    canonical_descriptor_configuration: {bundle: [{actuator_id: 'internal_lamp',
      action_intent: 'light_state', controlled_channel: 'on_off'}]}}};
  const view = markup(instance._renderObjectPage());
  assert.match(view, /Kitchen lamp/);
  assert.doesNotMatch(view, /internal_lamp|<pre/);
});

test('CA4-245/S20: group entry opens a page without inline editing', () => {
  const instance = panel();
  const list = markup(instance._renderAutomations(['administrator']));
  assert.match(list, /Kitchen lights/);
  assert.doesNotMatch(list, /Rename group|Edit common/);
  const entry = {key: 'kitchen lights'};
  instance._openGroup(entry);
  assert.equal(instance._address.section, 'automations');
  assert.equal(instance._groupPageKey, 'kitchen lights');
  const page = markup(instance._renderGroupPage());
  assert.match(page, /First reaction.*Second reaction/s);
  assert.match(page, /Rename/);
});

test('CA4-245/S30: member link opens its group and reload returns to the list', () => {
  const instance = panel();
  const entry = {key: 'kitchen lights'};
  instance._selected = {object_kind: 'reaction', object_id: 'r1',
    definition: instance._items.reaction[0].definition};
  instance._formSchemas.reaction = {fields: []};
  const member = markup(instance._renderObjectPage());
  assert.match(member, /Group: Kitchen lights/);
  instance._address = {section: 'automations', type: 'reaction', id: 'r1'};
  instance._openGroup(entry);
  assert.deepEqual(instance._address, {section: 'automations'});
  assert.equal(instance._groupPageKey, 'kitchen lights');
  const reloaded = panel();
  reloaded._address = parseAddress('/heima/automations');
  assert.equal(reloaded._groupPageKey, undefined);
  assert.match(markup(reloaded._renderAutomations(['administrator'])), /Kitchen lights/);
  reloaded._session.roles = ['resident'];
  reloaded._groupPageKey = 'kitchen lights';
  const residentPage = markup(reloaded.render());
  assert.match(residentPage, /First reaction.*Second reaction/s);
  assert.doesNotMatch(residentPage, /Group name/);
});

test('CA4-245/S30: learner member page stages one group rename', async () => {
  const instance = panel();
  instance._address = {section: 'automations', type: 'reaction', id: 'r1'};
  instance._selected = {object_kind: 'reaction', object_id: 'r1', authored: false,
    fingerprint: 'saved', definition: instance._items.reaction[0].definition};
  instance._formSchemas.reaction = {fields: []};
  instance._renameName = 'First reaction';
  instance._renameGroup = 'New group';
  instance._baseGeneration = 'base';
  const requests = [];
  instance.hass.callWS = async request => { requests.push(request); return {errors: []}; };
  instance.requestUpdate = () => {};
  const view = instance._renderObjectPage();
  assert.match(markup(view), /Name.*Group label \(blank to leave\).*Keep rename in this session/s);
  const click = buttonAction(view, 'Keep rename in this session');
  assert.equal(typeof click, 'function');
  await click();
  assert.deepEqual(instance._edits.map(edit => [edit.object_id, edit.operation, edit.payload]), [
    ['r1', 'rename', {display_name: 'First reaction', group_label: 'New group'}]]);
  assert.equal(requests.length, 1);
});

test('CA4-245 goal draft step updates the page address', () => {
  const instance = panel();
  let path;
  window.history.replaceState = (_state, _title, value) => { path = value; };
  instance._goalStep = 0;
  instance._draftNeeds = [{kind: 'channel', actuation_adapter_ids: ['ha_light']}];
  instance._draft = {goalLabel: 'Light', descriptor: {legal_action_intents: ['light_state'],
    member_channel_pairs: {light_state: [{actuation_adapter_id: 'ha_light'}]}},
  payload: {subject: {scope: 'room', room_id: 'kitchen'},
    canonical_descriptor_configuration: {bundle: [{action_intent: 'light_state'}]}}};
  instance._setGoalAddress();
  assert.equal(path, '/heima/automations/goal?room=kitchen&step=light_state');
  instance._goalStep = 1;
  instance._setGoalAddress();
  assert.equal(path, '/heima/automations/goal?room=kitchen&step=review');
});
