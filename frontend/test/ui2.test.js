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

function panel() {
  const instance = Object.create(globalThis.HeimaPanel.prototype);
  instance.hass = {locale: {language: 'en'}};
  instance._address = {section: 'devices'};
  instance._items = {room: [{object_id: 'kitchen', definition: {room_id: 'kitchen',
    display_name: 'Kitchen'}}]};
  instance._edits = [];
  instance._errors = [];
  instance._suggestions = [];
  instance._conflicts = [];
  instance._baseGeneration = null;
  return instance;
}

test('CA4-243/S3: configured Kitchen light precedes suggestions and Add without empty kind cards', () => {
  const instance = panel();
  instance._items.actuator = [{object_id: 'light', definition: {display_name: 'Kitchen light',
    where: {scope: 'room', room_id: 'kitchen'}}}];
  instance._items.sensor = [{object_id: 'unplaced', definition: {display_name: 'Unplaced sensor'}}];
  instance._renderSuggestions = () => 'Suggestions marker';
  const view = markup(instance._renderAdmin('devices'));
  assert.ok(view.indexOf('Kitchen light') < view.indexOf('Suggestions marker'));
  assert.ok(view.indexOf('Suggestions marker') < view.indexOf('Add Sensor'));
  assert.match(view, /<h3>Kitchen<\/h3>/);
  assert.ok(view.indexOf('<h3>Kitchen</h3>') < view.indexOf('<h3>No room</h3>'));
  assert.doesNotMatch(view, /<h3>Fusion rule<\/h3>/);
});

test('CA4-243/V4: configured automation cards group by Room name', () => {
  const instance = panel();
  instance._address.section = 'automations';
  instance._overview = {automations: [{reaction_id: 'light', group_key: null}]};
  instance._items.reaction = [{object_id: 'light', definition: {
    subject: {scope: 'room', room_id: 'kitchen'}}}];
  instance._renderAutomationCard = () => 'Light card';
  const view = markup(instance._renderAutomations(['administrator']));
  assert.match(view, /<h4>Kitchen<\/h4>.*Light card/s);
  assert.doesNotMatch(view, /<h4>kitchen<\/h4>/);
});

test('CA4-245/S21: two edits show one link to the change set page', () => {
  const instance = panel();
  instance._edits = ['First sensor', 'Second sensor'].map(display_name =>
    ({owner_layer: 'layer2', object_kind: 'sensor', object_id: display_name,
      operation: 'add', payload: {display_name}}));
  const closed = markup(instance._renderChangesLink());
  assert.match(closed, /Review changes \(2\)/);
  assert.doesNotMatch(closed, /Preview|<li/);
  instance._changeGroups = [{id: 'batch', type: 'batch',
    editKeys: instance._edits.map(edit => `${edit.owner_layer}\0${edit.object_kind}\0${edit.object_id}`)}];
  instance._preview = {changes: [], impact: {entries: []}, errors: []};
  const page = markup(instance._renderChangeSetPage());
  assert.match(page, /First sensor/);
  assert.match(page, /Second sensor/);
  assert.doesNotMatch(page, /Preview changes/);
});

test('CA4-243/S7: no selection means no details column', () => {
  const instance = panel();
  assert.equal(instance._hasPage(true), false);
  instance._address.id = 'still-loading';
  assert.equal(instance._hasPage(true), true);
  instance._selected = {object_id: 'light'};
  assert.equal(instance._hasPage(true), true);
  instance._selected = null;
  assert.doesNotMatch(markup(instance.render()), /<aside/);
});

test('CA4-243/V3: pending, met and review goal steps', () => {
  const instance = panel();
  instance._draft = {kind: 'reaction', goalLabel: 'Light in Kitchen', payload: {
    subject: {scope: 'room', room_id: 'kitchen'}, canonical_descriptor_configuration: {
      bundle: [{action_intent: 'light_state', actuator_id: ''}]}},
  descriptor: {member_channel_pairs: {light_state: [{channel_kind: 'light',
    actuation_adapter_id: 'light'}]}}};
  instance._draftNeeds = [{kind: 'channel', met: false, suggestion_keys: [],
    actuation_adapter_ids: ['light']}];
  instance._goalStep = 1;
  assert.match(markup(instance._renderGoalNeedCards()), /Light.*Create from an HA entity/s);
  instance._deviceFlow = {goalNeed: true, need: instance._draftNeeds[0]};
  instance._renderDeviceOffers = () => 'Device choices';
  assert.match(markup(instance._renderGoalNeedCards()), /Device choices/);
  instance._deviceFlow = null;
  instance._items.actuator = [{object_id: 'lamp', definition: {display_name: 'Kitchen lamp',
    where: {scope: 'room', room_id: 'kitchen'}, channels: [{channel_kind: 'light',
      actuation_adapter_id: 'light', controlled_channel: 'on_off'}]}}];
  instance._draft.payload.canonical_descriptor_configuration.bundle[0].actuator_id = 'lamp';
  instance._draft.payload.canonical_descriptor_configuration.bundle[0].controlled_channel = 'on_off';
  instance._draftNeeds = [{kind: 'channel', met: true, suggestion_keys: [],
    actuation_adapter_ids: ['light']}];
  assert.match(markup(instance._renderGoalNeedCards()), /Light.*Done.*Next/s);
  instance._goalStep = 3;
  assert.doesNotMatch(markup(instance._renderGoalNeedCards()), /<div class="suggestions">/);
  assert.equal(instance._goalStepTokens()[instance._goalStep], 'review');
});

test('CA4-243/V5: a form has one filled primary button', () => {
  const instance = panel();
  instance._draft = {kind: 'recipient', id: '', payload: {recipient_id: 'r'},
    schema: {fields: []}, requiredDecisions: [], templateChoice: null};
  assert.equal((markup(instance._renderFormPage()).match(/class="primary"/g) || []).length, 1);
});

test('CA4-243/V5: a suggestion card has one filled primary button', () => {
  const instance = panel();
  instance._isSuggestionStaged = () => false;
  instance._suggestionTitle = () => 'Kitchen light';
  instance._suggestionSummary = () => 'Light';
  const view = markup(instance._renderDeviceSuggestionCard({key: {source: 'x', source_id: 'y'}}));
  assert.equal((view.match(/class="primary"/g) || []).length, 1);
  assert.match(view, /Dismiss/);
});

test('CA4-243/V2: form error names its field label instead of its JSON pointer', () => {
  const instance = panel();
  instance._draft = {kind: 'recipient', id: 'r', payload: {recipient_id: 'r'},
    schema: {fields: [{field_path: '/ha_person_id', label_key: 'field.ha_person_id'}]}};
  const view = markup(instance._renderError({object_kind: 'recipient', object_id: 'r',
    field_path: '/ha_person_id', code: 'required', params: {}}, true));
  assert.match(view, /HA person ID:/);
  assert.doesNotMatch(view, /\/ha_person_id/);
});
