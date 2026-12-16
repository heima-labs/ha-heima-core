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

function buttonClick(value, label) {
  if (Array.isArray(value)) return value.map(item => buttonClick(item, label)).find(Boolean);
  if (!value?.values) return null;
  const index = value.values.findIndex(item => item === label);
  if (index > 0 && typeof value.values[index - 1] === 'function') return value.values[index - 1];
  return value.values.map(item => buttonClick(item, label)).find(Boolean);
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
  instance._address = {section: 'automations', type: 'goal'};
  instance._descriptors = [];
  instance._goalsByRoom = {};
  instance._goalKeptEdits = [];
  instance._edits = [];
  instance._errors = [];
  instance._suggestions = [];
  instance._baseGeneration = 'base';
  instance._needSerial = 0;
  instance._validateSerial = 0;
  instance._goalStep = 1;
  instance._draftNeeds = Array.from({length: members}, need);
  instance._draft = {kind: 'reaction', id: '', goalLabel: 'Turn on lights', descriptor,
    templateChoice: null, requiredDecisions: [], memberNames: [], payload: {
      reaction_id: 'studio_light', display_name: null, group_label: null,
      subject: {scope: 'room', room_id: 'studio'},
      canonical_descriptor_configuration: {timing_path_id: null,
        bundle: Array.from({length: members}, () => ({action_intent: 'light_state',
          actuator_id: '', controlled_channel: '', parameters: {power: true}}))}}};
  instance._renderErrors = () => '';
  instance._renderField = () => '';
  instance._renderReactionFields = () => 'FORM';
  return instance;
}

test('CA4-244/S1: one choice binds the draft and names Light and Actuator', async () => {
  const instance = panel([light('one')]);
  await instance._loadDraftNeed();
  assert.equal(instance._draft.payload.canonical_descriptor_configuration.bundle[0].actuator_id, 'one');
  assert.equal(instance._goalStep, 2);
  instance._goalStep = 1;
  assert.match(markup(instance._renderGoalNeedCards()), /Light: Lamp one.*Change/s);
});

test('CA4-244/S2: two Actuators require a chosen pair', () => {
  const instance = panel([light('one'), light('two')]);
  const view = markup(instance._renderGoalNeedCards());
  assert.match(view, /Lamp one.*Lamp two.*Use this Light/s);
  assert.equal(instance._draft.payload.canonical_descriptor_configuration.bundle[0].actuator_id, '');
  instance._setGoalChecked(0, [instance._goalPairKey(instance._goalChannelChoices(instance._draftNeeds[0])[1])]);
  instance._bindGoalNeedChoices(instance._draftNeeds[0],
    [instance._goalChannelChoices(instance._draftNeeds[0])[1]]);
  assert.equal(instance._draft.payload.canonical_descriptor_configuration.bundle[0].actuator_id, 'two');
  assert.equal(instance._goalStep, 2);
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
  instance._goalStep = 1;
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
  instance._goalStep = 0;
  assert.match(markup(instance._renderGoalPage()), /Step 1 of 5/);
  instance._goalStep = 4;
  assert.match(markup(instance._renderGoalPage()), /Step 5 of 5/);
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
  instance._goalStep = 1;
  instance._goalChangeStep = 0;
  assert.match(markup(instance._renderGoalNeedCards()), /Each on its own.*Together/s);
});

test('CA4-244/S10: single-member timing path forces split and notice', () => {
  const instance = panel([light('one'), light('two')], 2);
  const config = instance._draft.payload.canonical_descriptor_configuration;
  config.bundle[0].actuator_id = 'one';
  config.bundle[1].actuator_id = 'two';
  config.timing_path_id = 'room_vacancy_return_delay';
  instance._syncGroupChoice();
  instance._goalStep = 1;
  instance._goalChangeStep = 0;
  const view = markup(instance._renderGoalNeedCards());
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
  assert.equal((view.match(/<ha-checkbox/g) || []).length, 2);
  assert.match(view, /<label><ha-checkbox[^]*?Lamp one<\/label>/);
  assert.doesNotMatch(view, /<ha-select/);
  assert.match(markup(instance._renderGoalPage()), /Step 2 of 4/);
});

test('CA4-244/S14: channel Done requires binding; met producer retains Done', () => {
  const instance = panel([light('one'), light('two')]);
  const firstStep = () => markup(instance._renderGoalPage())
    .match(/<nav aria-label=Goal steps>[\s\S]*?<\/nav>/)[0]
    .match(/<ha-button[^>]*>[\s\S]*?<\/ha-button>/g)[1];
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
  instance._goalStep = 2;
  let view = markup(instance._renderFormPage());
  assert.match(view, /<h2>Turn on lights when someone enters · Studio<\/h2>/);
  assert.doesNotMatch(view, /<p>Turn on lights when someone enters<\/p>/);
  instance._draft.goalLabel = null;
  view = markup(instance._renderFormPage());
  assert.match(view, /<p>Turn on lights when someone enters<\/p>/);
});

test('CA4-244/S16: checked Actuators form one intent step and advance to Conditions', () => {
  const instance = panel([light('one', ['on_off'], 'A'), light('two', ['on_off'], 'B')], 2);
  instance._validateDraft = () => {};
  const choices = instance._goalChannelChoices(instance._draftNeeds[0]);
  instance._setGoalChecked(0, choices.map(choice => instance._goalPairKey(choice)));
  assert.match(markup(instance._renderGoalNeedCards()), /Use selection \(2\)/);
  instance._bindGoalNeedChoices(instance._draftNeeds[0], choices);
  const bundle = instance._draft.payload.canonical_descriptor_configuration.bundle;
  assert.deepEqual(bundle.map(member => member.actuator_id), ['one', 'two']);
  assert.deepEqual(bundle.map(member => member.parameters), [{power: true}, {power: true}]);
  assert.equal(instance._goalStepNeeds().length, 1);
  assert.equal(instance._goalStep, 2);
  assert.match(markup(instance._renderGoalPage()), /Light\s+Done/);
  instance._goalStep = 1;
  assert.match(markup(instance._renderGoalNeedCards()), /Light: A and B/);
  assert.equal(instance._groupChoice().show, true);
});

test('CA4-244/S17: Change removes one member and cannot clear the step', () => {
  const instance = panel([light('one'), light('two')], 2);
  instance._validateDraft = () => {};
  const choices = instance._goalChannelChoices(instance._draftNeeds[0]);
  instance._bindGoalNeedChoices(instance._draftNeeds[0], choices);
  instance._goalStep = 1;
  instance._goalChangeStep = 0;
  instance._setGoalChecked(0, [instance._goalPairKey(choices[1])]);
  instance._bindGoalNeedChoices(instance._draftNeeds[0], [choices[1]]);
  assert.deepEqual(instance._draft.payload.canonical_descriptor_configuration.bundle
    .map(member => member.actuator_id), ['two']);
  assert.equal(instance._goalStep, 2);
  assert.equal(instance._groupChoice().show, false);
  instance._goalStep = 1;
  instance._goalChangeStep = 0;
  instance._setGoalChecked(0, []);
  assert.match(markup(instance._renderGoalNeedCards()), /class="primary" \?disabled=true/);
  instance._bindGoalNeedChoices(instance._draftNeeds[0], []);
  assert.equal(instance._draft.payload.canonical_descriptor_configuration.bundle[0].actuator_id, 'two');
});

test('CA4-244/S18: later steps and Review have Back without changing the draft', () => {
  const instance = panel([light('one'), light('two')]);
  instance._draftNeeds.push({kind: 'generated_producer', met: false, suggestion_keys: []});
  const original = structuredClone(instance._draft.payload);
  assert.match(markup(instance._renderGoalNeedCards()), />Back<\/ha-button>/);
  instance._goalStep = 2;
  let stepView = instance._renderGoalNeedCards();
  let view = markup(stepView);
  assert.match(view, />Back<\/ha-button>/);
  assert.equal((view.match(/class="primary"/g) || []).length, 1);
  buttonClick(stepView, 'Back')();
  assert.equal(instance._goalStep, 1);
  instance._goalStep = 4;
  stepView = instance._renderGoalReview();
  view = markup(stepView);
  assert.match(view, />Back<\/ha-button>/);
  assert.equal((view.match(/class="primary"/g) || []).length, 1);
  buttonClick(stepView, 'Back')();
  assert.equal(instance._goalStep, 3);
  assert.deepEqual(instance._draft.payload, original);
});

test('CA4-244/S19: full bundle disables extra pair choices', () => {
  const instance = panel([light('one'), light('two'), light('three')], 2);
  instance._draft.descriptor = {...descriptor, max_actuation_members: 2};
  const bundle = instance._draft.payload.canonical_descriptor_configuration.bundle;
  bundle[0].actuator_id = 'one';
  bundle[0].controlled_channel = 'on_off';
  bundle[1].actuator_id = 'two';
  bundle[1].controlled_channel = 'on_off';
  instance._goalChangeStep = 0;
  const view = markup(instance._renderGoalNeedCards());
  assert.match(view, /\.checked=false\s+\?disabled=true[^]*?Lamp three/);
});

test('CA4-244/S20: first answer skips auto-bound Light; later reload keeps Back position', async () => {
  const instance = panel([light('one')]);
  instance._draftNeeds.push({kind: 'generated_producer', met: false, suggestion_keys: []});
  await instance._loadDraftNeed();
  assert.equal(instance._goalStep, 2);
  assert.equal(instance._draft.payload.canonical_descriptor_configuration.bundle[0].actuator_id, 'one');
  instance._goalStep = 1;
  await instance._loadDraftNeed();
  assert.equal(instance._goalStep, 1);
  assert.match(markup(instance._renderGoalNeedCards()), /Light: Lamp one.*Change/s);
});

test('CA4-244/S21: nested Sensor name is inside closed Advanced', () => {
  const instance = panel();
  instance._draft = {kind: 'sensor', deviceFlow: true, payload: {display_name: null},
    requiredDecisions: [], schema: {fields: [{field_path: '/display_name', widget: 'text',
      advanced: true}]}};
  const view = markup(instance._renderSchemaFields(instance._draft.schema.fields, instance._draft.payload));
  assert.match(view, /<ha-expansion-panel[^]*?Name[^]*?<\/ha-expansion-panel>/);
  assert.ok(view.indexOf('Name') > view.indexOf('<ha-expansion-panel'));
});

test('CA4-244/S22: nested suggestion names the HA entity in title and summary', () => {
  const instance = panel();
  instance.hass.states['binary_sensor.motion_studio'] = {attributes: {friendly_name: 'Movimento studio'}};
  instance._deviceFlow = {consumer: instance._draft};
  instance._draft = {kind: 'sensor', deviceFlow: true, payload: {}, suggestion: {
    object_kind: 'sensor', key: {source: 'discovery_entity', source_id: 'binary_sensor.motion_studio'},
    definition: {binding: {entity_id: 'binary_sensor.motion_studio'}}}};
  const view = markup(instance._nestedHeading());
  assert.equal((view.match(/Movimento studio/g) || []).length, 2);
  assert.doesNotMatch(view, /binary_sensor\.motion_studio/);
});

test('CA4-244/S22: nested template prefill is not an accepted suggestion and renders', () => {
  const instance = panel();
  instance._deviceFlow = {consumer: instance._draft};
  // forms/template_prefill returns no key (object_websocket.get_template_prefill).
  instance._draft = {kind: 'sensor', deviceFlow: true, payload: {}, suggestion: {
    object_kind: 'sensor', template_id: 'layer2.environmental.illuminance',
    definition: {binding: {entity_id: 'sensor.studio_illuminance'}}}};
  const view = markup(instance._nestedHeading());
  assert.doesNotMatch(view, /studio_illuminance/);
});

test('CA4-244/S23: nested save advances; nested Back retains the step', () => {
  const instance = panel();
  instance._draftNeeds.push({kind: 'generated_producer', met: false, suggestion_keys: []});
  instance._goalStep = 2;
  instance._validateDraft = () => {};
  const consumer = instance._draft;
  instance._deviceFlow = {kind: 'sensor', consumer, goalStep: 2};
  instance._finishDeviceFlow({sensor_id: 'motion'});
  assert.equal(instance._goalStep, 3);
  instance._goalStep = 2;
  instance._deviceFlow = {kind: 'sensor', consumer, goalStep: 2};
  instance._draft = {kind: 'sensor', deviceFlow: true, payload: {sensor_id: 'motion'}};
  instance._cancelDeviceFlow();
  assert.equal(instance._goalStep, 2);
});

test('goal Review stays rendered while edited needs reload', async () => {
  for (const [path, value] of [['/display_name', 'New name'],
    ['/reaction_id', 'renamed_light']]) {
    const instance = panel();
    await instance._loadDraftNeed();
    instance._goalStep = instance._draftNeeds.length;
    assert.match(markup(instance._renderFormPage()), /FORM/);
    let queries = 0;
    instance.hass.callWS = message => message.type === 'heima/v3/goals/list'
      ? (++queries, new Promise(() => {})) : Promise.resolve({errors: []});
    instance._setField(path, value);
    assert.equal(queries, 1);
    assert.match(markup(instance._renderFormPage()), /FORM/, path);
  }
});

test('goal heading names the Room and full form waits for needs', () => {
  const instance = panel();
  instance._draftNeedsLoading = true;
  let view = markup(instance._renderFormPage());
  assert.match(view, /Turn on lights · Studio/);
  assert.match(view, /Loading/);
  assert.doesNotMatch(view, /FORM/);
  instance._draftNeedsLoading = false;
  instance._goalStep = 2;
  view = markup(instance._renderFormPage());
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
