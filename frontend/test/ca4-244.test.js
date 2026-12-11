import test from 'node:test';
import assert from 'node:assert/strict';

globalThis.HTMLElement = class {};
globalThis.window = {location: {href: 'http://localhost/'}};
globalThis.customElements = {define: (_name, component) => { globalThis.HeimaPanel = component; }};
await import('../src/panel.js');
const {groupCreateEdits} = await import('../src/groups.js');

function markup(value) {
  if (Array.isArray(value)) return value.map(markup).join('');
  if (value?.strings && value?.values) return value.strings.map((part, index) =>
    part + markup(value.values[index])).join('');
  return value == null ? '' : String(value);
}

const pairs = [{channel_kind: 'light', actuation_adapter_id: 'ha_light_v1'},
  {channel_kind: 'light', actuation_adapter_id: 'ha_switch_v1'}];
const descriptor = {member_channel_pairs: {light_state: pairs}, legal_action_intents: ['light_state'],
  max_actuation_members: 8, single_member_timing_paths: ['room_vacancy_return_delay']};
const need = () => ({kind: 'channel', met: true, suggestion_keys: [],
  actuation_adapter_ids: ['ha_light_v1', 'ha_switch_v1']});
const light = (id, channels = ['on_off'], display_name = `Lamp ${id}`) => ({object_id: id,
  definition: {display_name, entity_id: `light.${id}`,
    where: {scope: 'room', room_id: 'studio'}, channels: channels.map(controlled_channel =>
      ({channel_kind: 'light', actuation_adapter_id: 'ha_light_v1', controlled_channel}))}});

function panel(actuators = [], members = 1) {
  const instance = Object.create(globalThis.HeimaPanel.prototype);
  instance.hass = {locale: {language: 'en'}, states: {}, callWS: async message =>
    message.type === 'heima/v3/goals/list'
      ? {goals: [], staged_reactions: [{reaction_id: 'studio_light', needs: instance._draftNeeds}]}
      : {errors: []}};
  instance._items = {room: [{object_id: 'studio', definition: {display_name: 'Studio'}}],
    actuator: actuators};
  instance._edits = [];
  instance._errors = [];
  instance._suggestions = [];
  instance._baseGeneration = 'base';
  instance._needSerial = 0;
  instance._validateSerial = 0;
  instance._goalStep = 0;
  instance._draftNeeds = Array.from({length: members}, need);
  instance._draft = {kind: 'reaction', id: '', goalLabel: 'Turn on lights', descriptor,
    templateChoice: null, requiredDecisions: [], memberNames: [], payload: {
      reaction_id: 'studio_light', display_name: null, group_label: null,
      subject: {scope: 'room', room_id: 'studio'},
      canonical_descriptor_configuration: {timing_path_id: null,
        bundle: Array.from({length: members}, () => ({action_intent: 'light_state',
          actuator_id: '', controlled_channel: '', parameters: {power: true}}))}}};
  instance._renderErrors = () => '';
  instance._renderReactionFields = () => 'FORM';
  return instance;
}

test('CA4-244/S1: one choice binds the draft and names Light and Actuator', async () => {
  const instance = panel([light('one')]);
  await instance._loadDraftNeed();
  assert.equal(instance._draft.payload.canonical_descriptor_configuration.bundle[0].actuator_id, 'one');
  assert.match(markup(instance._renderGoalNeedCards()), /Light: Lamp one.*Change/s);
});

test('CA4-244/S2: two Actuators require a chosen pair', () => {
  const instance = panel([light('one'), light('two')]);
  const view = markup(instance._renderGoalNeedCards());
  assert.match(view, /Lamp one.*Lamp two.*Use this Light/s);
  assert.equal(instance._draft.payload.canonical_descriptor_configuration.bundle[0].actuator_id, '');
  instance._bindGoalNeedChoice(instance._draftNeeds[0], instance._goalChannelChoices(instance._draftNeeds[0])[1]);
  assert.equal(instance._draft.payload.canonical_descriptor_configuration.bundle[0].actuator_id, 'two');
});

test('CA4-244/S3: two channels of one Actuator count as two choices', () => {
  const instance = panel([light('one', ['left', 'right'])]);
  assert.equal(instance._goalChannelChoices(instance._draftNeeds[0]).length, 2);
  assert.equal(instance._draft.payload.canonical_descriptor_configuration.bundle[0].actuator_id, '');
});

test('CA4-244/S4: an already set member is not automatically rebound', async () => {
  const instance = panel([light('one'), light('two')]);
  instance._draft.payload.canonical_descriptor_configuration.bundle[0] = {
    action_intent: 'light_state', actuator_id: 'two', controlled_channel: 'on_off'};
  await instance._loadDraftNeed();
  assert.equal(instance._draft.payload.canonical_descriptor_configuration.bundle[0].actuator_id, 'two');
  assert.match(markup(instance._renderGoalNeedCards()), /Light: Lamp two/);
});

test('CA4-244/S5: no choice keeps HA entity creation', () => {
  const instance = panel();
  instance._draftNeeds[0].met = false;
  assert.match(markup(instance._renderGoalNeedCards()), /Create from an HA entity/);
});

test('CA4-244/S6: pending add is a channel choice', () => {
  const instance = panel();
  instance._edits = [{object_kind: 'actuator', object_id: 'new', operation: 'add',
    payload: light('new').definition}];
  assert.equal(instance._goalChannelChoices(instance._draftNeeds[0])[0].actuator_id, 'new');
});

test('CA4-244/S7: progress includes a met need and Review', () => {
  const instance = panel([light('one')]);
  instance._draftNeeds.push({kind: 'generated_producer', met: false, suggestion_keys: []});
  assert.match(markup(instance._renderGoalNeedCards()), /Step 1 of 3/);
  instance._goalStep = 2;
  assert.match(markup(instance._renderGoalNeedCards()), /Step 3 of 3/);
});

test('CA4-244/S8: one bound member has no group choice', () => {
  const instance = panel([light('one')]);
  instance._draft.payload.canonical_descriptor_configuration.bundle[0].actuator_id = 'one';
  assert.equal(instance._groupChoice().show, false);
});

test('CA4-244/S9: two members default to separate editable group', () => {
  const instance = panel([light('one'), light('two')], 2);
  instance._draft.payload.canonical_descriptor_configuration.bundle[0].actuator_id = 'one';
  instance._draft.payload.canonical_descriptor_configuration.bundle[1].actuator_id = 'two';
  instance._syncGroupChoice();
  assert.deepEqual(instance._groupChoice(), {show: true, forced: false});
  assert.equal(instance._draft.groupCreate, true);
  assert.equal(instance._draft.groupBaseId, 'studio_light');
  assert.equal(instance._draft.payload.group_label, 'Turn on lights · Studio');
  const edits = groupCreateEdits(instance._draft.payload, instance._draft.groupBaseId,
    new Set(), id => id);
  assert.equal(edits.length, 2);
  assert.ok(edits.every(edit => edit.payload.group_label === 'Turn on lights · Studio' &&
    edit.payload.canonical_descriptor_configuration.bundle.length === 1));
  instance._goalStep = 2;
  assert.match(markup(instance._renderInspector()), /Together.*Each on its own/s);
});

test('CA4-244/S10: single-member timing path forces split and notice', () => {
  const instance = panel([light('one'), light('two')], 2);
  const config = instance._draft.payload.canonical_descriptor_configuration;
  config.bundle[0].actuator_id = 'one';
  config.bundle[1].actuator_id = 'two';
  config.timing_path_id = 'room_vacancy_return_delay';
  instance._syncGroupChoice();
  instance._goalStep = 2;
  const view = markup(instance._renderInspector());
  assert.match(view, /2 automations will be created, one per Light/);
  assert.doesNotMatch(view, /Together/);
});

test('CA4-244/S11: Actuator falls back to HA entity name', () => {
  const instance = panel([light('one', ['on_off'], null)]);
  instance.hass.states['light.one'] = {attributes: {friendly_name: 'Desk lamp'}};
  assert.equal(instance._goalChannelChoices(instance._draftNeeds[0])[0].label, 'Desk lamp');
});

test('CA4-244/S12: goal step choices distinguish channels and omit a single-channel suffix', () => {
  const instance = panel([light('two', ['left', 'right']), light('one')]);
  assert.deepEqual(instance._goalChannelChoices(instance._draftNeeds[0]).map(choice => choice.label),
    ['Lamp two · left', 'Lamp two · right', 'Lamp one']);
  assert.match(markup(instance._renderGoalNeedCards()), /Lamp two · left.*Lamp two · right/s);
});

test('CA4-244/S13: empty member asks which Light without a second field caption', () => {
  const instance = panel([light('one'), light('two')]);
  const view = markup(instance._renderGoalNeedCards());
  assert.match(view, /<h3>Which Light\?<\/h3>/);
  assert.match(view, /<ha-select \.label=Light/);
  assert.doesNotMatch(view, /<label>Light/);
  assert.match(view, /Step 1 of 2/);
});

test('CA4-244/S14: channel Done requires binding; met producer retains Done', () => {
  const instance = panel([light('one'), light('two')]);
  const firstStep = () => markup(instance._renderGoalNeedCards())
    .match(/<nav[^>]*>[\s\S]*?<\/nav>/)[0].match(/<ha-button[^>]*>[\s\S]*?<\/ha-button>/)[0];
  assert.doesNotMatch(firstStep(), /Done/);
  instance._validateDraft = () => {};
  instance._bindGoalNeedChoice(instance._draftNeeds[0],
    instance._goalChannelChoices(instance._draftNeeds[0])[0]);
  assert.match(firstStep(), /Done/);
  instance._draftNeeds = [{kind: 'generated_producer', met: true, suggestion_keys: []}];
  assert.match(firstStep(), /Done/);
});

test('CA4-244/S15: equal goal and descriptor labels draw one heading', () => {
  const instance = panel();
  instance._draft.descriptor = {...descriptor,
    label_key: 'reaction_descriptor.routine.actuation_bundle.label'};
  instance._draft.goalLabel = instance._t(instance._draft.descriptor.label_key);
  instance._goalStep = 1;
  let view = markup(instance._renderInspector());
  assert.match(view, /<h2>Turn on lights when someone enters · Studio<\/h2>/);
  assert.doesNotMatch(view, /<p>Turn on lights when someone enters<\/p>/);
  instance._draft.goalLabel = null;
  view = markup(instance._renderInspector());
  assert.match(view, /<p>Turn on lights when someone enters<\/p>/);
});

test('goal Review stays rendered while edited needs reload', async () => {
  for (const [path, value] of [['/display_name', 'New name'],
    ['/reaction_id', 'renamed_light']]) {
    const instance = panel();
    await instance._loadDraftNeed();
    instance._goalStep = instance._draftNeeds.length;
    assert.match(markup(instance._renderInspector()), /FORM/);
    let queries = 0;
    instance.hass.callWS = message => message.type === 'heima/v3/goals/list'
      ? (++queries, new Promise(() => {})) : Promise.resolve({errors: []});
    instance._setField(path, value);
    assert.equal(queries, 1);
    assert.match(markup(instance._renderInspector()), /FORM/, path);
  }
});

test('goal heading names the Room and full form waits for needs', () => {
  const instance = panel();
  instance._draftNeedsLoading = true;
  let view = markup(instance._renderInspector());
  assert.match(view, /Turn on lights · Studio/);
  assert.match(view, /Loading/);
  assert.doesNotMatch(view, /FORM/);
  instance._draftNeedsLoading = false;
  instance._goalStep = 1;
  view = markup(instance._renderInspector());
  assert.match(view, /FORM/);
});

test('effective names fall back to HA area, Sensor and Actuator entity', () => {
  const instance = panel();
  instance._items.room[0].definition = {ha_area_id: 'area_studio'};
  instance._haAreas = [{area_id: 'area_studio', name: 'Current Studio'}];
  instance.hass.states['binary_sensor.motion'] = {attributes: {friendly_name: 'Current Motion'}};
  instance.hass.states['light.one'] = {attributes: {friendly_name: 'Current Lamp'}};
  assert.equal(instance._roomName('studio'), 'Current Studio');
  assert.equal(instance._objectName('sensor', {binding: {entity_id: 'binary_sensor.motion'}}, 's'),
    'Current Motion');
  assert.equal(instance._objectName('actuator', {entity_id: 'light.one'}, 'a'), 'Current Lamp');
  instance._address = {section: 'devices'};
  instance._items.sensor = [{object_id: 's', definition: {binding: {entity_id: 'binary_sensor.motion'},
    where: {scope: 'room', room_id: 'studio'}}}];
  instance._items.actuator = [{object_id: 'a', definition: {entity_id: 'light.one',
    where: {scope: 'room', room_id: 'studio'}}}];
  instance._renderSuggestions = () => '';
  const view = markup(instance._renderAdmin('devices'));
  assert.match(view, /Current Studio.*Current Motion.*Current Lamp/s);
});
