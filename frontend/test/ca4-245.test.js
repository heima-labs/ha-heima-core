import test from 'node:test';
import assert from 'node:assert/strict';
import {parseAddress} from '../src/addresses.js';
import en from '../locales/en.json' with {type: 'json'};
import it from '../locales/it.json' with {type: 'json'};
import {changeEditKey, editsForGroup} from '../src/change-set.js';

globalThis.HTMLElement = class {};
globalThis.window = {location: {href: 'http://localhost/heima/automations', pathname: '/heima/automations',
  search: ''}, history: {pushState: () => {}, replaceState: () => {}}};
globalThis.customElements = {define: (_name, component) => { globalThis.HeimaPanel = component; }};
await import('../src/panel.js');

function resolvedGoal(profileId = 'kitchen_guards', reactionId = 'kitchen_routine_actuation_bundle') {
  const subject = {scope: 'room', room_id: 'kitchen', zone_id: null, room_ids: null};
  return {reaction_descriptor_id: 'routine.actuation_bundle', version: '1',
    preset_id: 'room_entry_light', label_key: 'goal.light', required_guard_bindings: [],
    preset_guard_bindings: [], configuration: {reaction_id: reactionId,
      reaction_descriptor_id: 'routine.actuation_bundle', reaction_descriptor_version: '1',
      subject, canonical_descriptor_configuration: {
        trigger: {kind: 'state_transition', fact_type: 'occupancy', where: subject,
          from_value: 'absent', to_value: 'present'}, bundle: [],
        canonical_envelope: {}, guard_profile_id: profileId,
        timing_path_id: null, maximum_delay_seconds: null}}};
}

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

const home = {scope: 'casa', room_id: null, zone_id: null, room_ids: null};
const occupancy = {capability: {capability_id: 'occupancy', version: '1'},
  canonical_binding: {fact_type: 'occupancy', where: home}};
const dark = {capability: {capability_id: 'ambient_dark', version: '1'},
  canonical_binding: {fact_type: null, where: {scope: 'room', room_id: 'kitchen'}}};

function conditionPanel() {
  const instance = goalDraftPanel();
  instance._goalStep = 0;
  instance._draft.id = 'new_reaction';
  instance._draft.stagedEditKeys = [];
  instance._draft.payload.canonical_descriptor_configuration.guard_profile_id = null;
  instance._formSchemas.guard_profile = {fields: [{field_path: '/bindings', item_fields: [
    {variants: [{variant: 'occupancy', default: occupancy, item_fields: []},
      {variant: 'ambient_dark', default: dark, item_fields: [{field_path: '/canonical_binding',
        widget: 'object', item_fields: [{field_path: '/fact_type', widget: 'choice',
          choices: ['room_signal.dark_kitchen'], choice_values: [{'/fact_type':
            'room_signal.dark_kitchen', '/where': {scope: 'room', room_id: 'kitchen'}}],
          requirement: {fact_type: null, value_contract: {kind: 'boolean'},
            location_kinds: ['room'], fusion: {strategy_id: 'numeric.hysteresis_condition.v1',
              parameters: {direction: 'below'}, input_slots: ['illuminance']}}},
        {field_path: '/where', widget: 'object', item_fields: [
          {field_path: '/scope', widget: 'text'}, {field_path: '/room_id', widget: 'text'}]}]}]}]}]}]};
  instance._draft.goalLabel = 'Light goal';
  return instance;
}

function validatingGoalPanel() {
  const instance = conditionPanel();
  instance._t = value => value;
  instance._descriptors = [{reaction_descriptor_id: 'routine.actuation_bundle', version: '1',
    label_key: 'goal.light'}];
  instance._startDraft = (_kind, descriptor, _variant, _load, payload) => { instance._draft = {
    kind: 'reaction', id: '', descriptor, touchedPaths: [], payload: payload || {
      reaction_id: '', canonical_descriptor_configuration: {trigger: {where: {room_id: ''}},
        bundle: []}}}; };
  instance._loadDraftNeed = () => {};
  instance._syncGroupChoice = () => {};
  instance._setGoalAddress = () => {};
  instance._validateSerial = 0;
  return instance;
}

test('CA4-245/S40: choosing a Room goal prefills a free Reaction id and validates Conditions', async () => {
  const instance = validatingGoalPanel();
  instance._items.reaction.push({object_id: 'kitchen_routine_actuation_bundle'});
  instance._edits.push({object_kind: 'reaction', object_id: 'kitchen_routine_actuation_bundle_2',
    operation: 'add', payload: {reaction_id: 'kitchen_routine_actuation_bundle_2'}});
  const calls = [];
  instance.hass.callWS = async request => { calls.push(request); return {errors: [],
    required_guard_capabilities: [], permitted_guard_capabilities: []}; };
  instance._selectGoalChoice({roomId: 'kitchen', place: {scope: 'room', room_id: 'kitchen'},
    goal: resolvedGoal('kitchen_guards', 'kitchen_routine_actuation_bundle_3')});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(instance._draft.payload.reaction_id, 'kitchen_routine_actuation_bundle_3');
  assert.ok(calls.some(request => request.type === 'heima/v3/change_set/validate_edit' &&
    request.edit.object_id === 'kitchen_routine_actuation_bundle_3'));
  assert.equal(instance._goalConditionsDone(), true);
});

test('CA4-259/S15: vacancy goal starts from the core resolved draft', () => {
  const instance = validatingGoalPanel();
  const goal = resolvedGoal();
  goal.preset_id = 'room_vacancy_off';
  const config = goal.configuration.canonical_descriptor_configuration;
  config.trigger = {...config.trigger, from_value: 'present', to_value: 'absent'};
  config.bundle = [{actuator_id: 'lamp', controlled_channel: 'on_off',
    action_intent: 'light_state', parameters: {power: false}}];
  let received;
  instance._startDraft = (_kind, _descriptor, _variant, _load, payload) => {
    received = payload;
    instance._draft = {kind: 'reaction', id: '', payload, touchedPaths: [], changeGroupId: 'goal'};
  };
  instance._setDraftPayload = (_path, payload) => { instance._draft.payload = payload; };
  instance._selectGoalChoice({roomId: 'kitchen', goal,
    place: {scope: 'room', room_id: 'kitchen'}});
  assert.deepEqual(received, goal.configuration);
  assert.equal(instance._draft.payload.canonical_descriptor_configuration.trigger.to_value, 'absent');
  assert.deepEqual(instance._draft.payload.canonical_descriptor_configuration.bundle[0].parameters,
    {power: false});
  assert.match(instance._draft.goalKey, /room_vacancy_off$/);
});

test('CA4-259/S15: goal start does not read the panel Reaction default', () => {
  const instance = panel();
  instance._descriptors = [{reaction_descriptor_id: 'routine.actuation_bundle', version: '1'}];
  instance._items.reaction = [];
  instance._newChangeGroup = () => 'goal';
  instance._revealDraft = () => {};
  instance._setDraftPayload = (_path, payload) => { instance._draft.payload = payload; };
  instance._recordChangeGroup = () => {};
  instance._setGoalAddress = () => {};
  instance._t = value => value;
  const goal = resolvedGoal();
  goal.configuration.canonical_descriptor_configuration.bundle = [
    {actuator_id: 'lamp', controlled_channel: 'on_off', action_intent: 'light_state',
      parameters: {power: false}}];
  instance._chooseGoal('kitchen', goal);
  assert.deepEqual(instance._draft.payload, goal.configuration);
});

test('CA4-259/S20: entry preset condition is checked with its resolved binding', async () => {
  const instance = validatingGoalPanel();
  const goal = resolvedGoal();
  const binding = {capability: {capability_id: 'ambient_dark', version: '1'},
    canonical_binding: {fact_type: 'room_signal.dark', where: {scope: 'room',
      room_id: 'kitchen', zone_id: null, room_ids: null}}};
  goal.preset_guard_bindings = [{capability: binding.capability, binding}];
  instance.hass.callWS = async () => ({errors: [], required_guard_capabilities: [],
    permitted_guard_capabilities: [{capability_id: 'ambient_dark', version: '1'}]});
  instance._selectGoalChoice({roomId: 'kitchen', goal,
    place: {scope: 'room', room_id: 'kitchen'}});
  await new Promise(resolve => setImmediate(resolve));
  assert.deepEqual(instance._draft.conditionsProfile.bindings, [binding]);
});

test('CA4-245/S40: starting an other automation prefills and validates its Reaction id', async () => {
  const instance = validatingGoalPanel();
  const place = {scope: 'casa', room_id: null, zone_id: null, room_ids: null};
  const calls = [];
  instance.hass.callWS = async request => { calls.push(request); return {errors: [],
    required_guard_capabilities: [], permitted_guard_capabilities: []}; };
  instance._selectGoalChoice({descriptor: instance._descriptors[0], place});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(instance._draft.payload.reaction_id, 'casa_routine_actuation_bundle');
  assert.ok(calls.some(request => request.type === 'heima/v3/change_set/validate_edit' &&
    request.edit.object_id === 'casa_routine_actuation_bundle'));
  assert.equal(instance._goalConditionsDone(), true);
});

test('CA4-245/S1/S17: New goal opens the full page with one Reaction entry', () => {
  const instance = panel();
  instance._descriptors = [{reaction_descriptor_id: 'light', version: '1',
    label_key: 'reaction_descriptor.routine.actuation_bundle.label'}];
  const list = markup(instance._renderAdmin('automations'));
  assert.match(list, /New goal/);
  assert.doesNotMatch(list, /Add Turn on lights when someone enters/);
  let path;
  window.history.pushState = (_state, _title, value) => { path = value; };
  instance._loadPanelReads = () => {};
  instance._newGoal();
  assert.equal(path, '/heima/automations/goal');
  const view = markup(instance._renderGoalPage());
  assert.match(view, /goal-layout.*Step 1 of 1.*Goal.*Choose a place/s);
  assert.match(view, /Exit/);
});

test('CA4-245/S13/S14: a goal address preselects only an active Room', () => {
  const instance = panel();
  instance._items.room.push({object_id: 'inactive', definition: {display_name: 'Old'},
    active: false});
  instance._address = parseAddress('/heima/automations/goal?room=kitchen&step=conditions');
  instance._restoreGoalPage();
  assert.equal(instance._goalPlace.room_id, 'kitchen');
  assert.equal(instance._goalStep, 0);
  instance._address = parseAddress('/heima/automations/goal?room=unknown&step=review');
  instance._restoreGoalPage();
  assert.equal(instance._goalPlace, null);
  assert.equal(instance._goalStep, 0);
  instance._address = parseAddress('/heima/automations/goal?room=inactive&step=review');
  instance._restoreGoalPage();
  assert.equal(instance._goalPlace, null);
});

test('CA4-245/S13/S14: a pending Room in the address preselects nothing', () => {
  const instance = panel();
  instance._items.room = [];
  instance._edits = [{object_kind: 'room', object_id: 'pending', operation: 'add',
    payload: {room_id: 'pending', display_name: 'Pending'}}];
  instance._address = parseAddress('/heima/automations/goal?room=pending');
  instance._restoreGoalPage();
  assert.equal(instance._goalPlace, null);
  instance._goalsByRoom.pending = {goals: [{label_key: 'goal.light'}]};
  const view = markup(instance._renderGoalStep());
  assert.match(view, /Pending/);
  assert.doesNotMatch(view, /aria-current=true/);
});

test('CA4-245/S12: New goal asks to reopen, discard or cancel an open draft', () => {
  const instance = goalDraftPanel();
  instance._openGoalDraft = instance._draft;
  instance._newGoal();
  assert.match(markup(instance._renderGoalPrompt()), /Reopen.*Discard.*Cancel/s);
  buttonAction(instance._renderGoalPrompt(), 'Cancel')();
  assert.equal(instance._openGoalDraft, instance._draft);
  instance._newGoal();
  buttonAction(instance._renderGoalPrompt(), 'Reopen')();
  assert.equal(instance._address.type, 'goal');
});

test('CA4-245/S24: Apply clears an open draft and names staged-device consequence', async () => {
  const instance = goalDraftPanel();
  instance._openGoalDraft = instance._draft;
  instance._edits = [{object_kind: 'sensor', object_id: 'motion', operation: 'add', payload: {}}];
  instance._preview = {impact: {entries: []}, impact_fingerprint: 'ok',
    errors: [], conflicts: []};
  instance._conflicts = [];
  instance._loadSession = async () => {};
  instance._loadObjects = async () => {};
  instance._loadSetupProgress = async () => {};
  instance._loadPanelReads = async () => {};
  assert.match(markup(instance._renderChangeSetPage()), /Applying discards the open goal draft/);
  await instance._applyChanges();
  assert.equal(instance._openGoalDraft, null);
  assert.equal(instance._draft, null);
  assert.equal(instance._edits.length, 0);
});

test('CA4-245/S11: Exit retains a staged Sensor and Reopen returns to step 3', () => {
  const instance = goalDraftPanel();
  instance._draftNeeds = [
    {kind: 'generated_producer', met: true, fact_ref: {fact_type: 'one'}},
    {kind: 'generated_producer', met: false, fact_ref: {fact_type: 'two'}},
  ];
  instance._edits = [{owner_layer: 'layer2', object_kind: 'sensor', object_id: 'motion',
    operation: 'add', payload: {sensor_id: 'motion'}}];
  instance._draft.stagedEditKeys = ['sensor\0motion'];
  instance._navigate('automations');
  assert.equal(instance._draft, null);
  assert.equal(instance._edits.length, 1);
  instance._newGoal();
  buttonAction(instance._renderGoalPrompt(), 'Reopen')();
  assert.equal(instance._goalStep, 2);
  assert.equal(instance._draft.goalLabel, 'Turn on the light');
});

test('CA4-245/S32: discard keeps only a staged Sensor another Reaction needs', async () => {
  const instance = goalDraftPanel();
  instance._openGoalDraft = {...instance._draft,
    stagedEditKeys: ['sensor\0motion', 'guard_profile\0kitchen_guards']};
  instance._edits = [
    {owner_layer: 'layer2', object_kind: 'sensor', object_id: 'motion',
      operation: 'add', payload: {sensor_id: 'motion', display_name: 'Motion'}},
    {owner_layer: 'layer5', object_kind: 'guard_profile', object_id: 'kitchen_guards',
      operation: 'add', payload: {guard_profile_id: 'kitchen_guards'}},
    {owner_layer: 'layer5', object_kind: 'reaction', object_id: 'other',
      operation: 'add', payload: {reaction_id: 'other', sensor_id: 'motion'}},
  ];
  instance.hass.callWS = async request => ({errors:
    request.edit?.object_id === 'other' && !request.change_set.edits.some(edit =>
      edit.object_kind === 'sensor' && edit.object_id === 'motion')
      ? [{code: 'unknown_reference', field_path: '/sensor_id', params: {}}] : []});
  instance._newGoal();
  await instance._confirmGoalPrompt();
  assert.deepEqual(instance._edits.map(edit => edit.object_id), ['motion', 'other']);
  assert.equal(instance._openGoalDraft, null);
  assert.match(markup(instance._renderGoalStep()), /Kept because another automation.*Motion/s);
});

test('CA4-245/S32: discard keeps a draft Sensor that a kept Fusion rule needs', async () => {
  const instance = goalDraftPanel();
  instance._openGoalDraft = {...instance._draft,
    stagedEditKeys: ['sensor\0motion', 'fusion\0motion_fusion']};
  instance._edits = [
    {owner_layer: 'layer2', object_kind: 'sensor', object_id: 'motion',
      operation: 'add', payload: {sensor_id: 'motion', display_name: 'Motion'}},
    {owner_layer: 'layer3', object_kind: 'fusion', object_id: 'motion_fusion',
      operation: 'add', payload: {fusion_id: 'motion_fusion', input: {sensor_id: 'motion'}}},
    {owner_layer: 'layer5', object_kind: 'reaction', object_id: 'outside',
      operation: 'add', payload: {reaction_id: 'outside', input: {fusion_id: 'motion_fusion'}}},
  ];
  instance.hass.callWS = async request => {
    const ids = new Set(request.change_set.edits.map(edit => `${edit.object_kind}\0${edit.object_id}`));
    const errors = [];
    if (request.edit?.object_id === 'motion_fusion' && !ids.has('sensor\0motion'))
      errors.push({code: 'unknown_reference', field_path: '/input/sensor_id', params: {}});
    if (request.edit?.object_id === 'outside' && !ids.has('fusion\0motion_fusion'))
      errors.push({code: 'unknown_reference', field_path: '/input/fusion_id', params: {}});
    return {errors};
  };
  instance._newGoal();
  await instance._confirmGoalPrompt();
  assert.deepEqual(instance._edits.map(edit => edit.object_id), ['motion', 'motion_fusion', 'outside']);
  assert.match(markup(instance._renderGoalStep()), /Kept because another automation.*Motion/s);
  assert.match(markup(instance._renderGoalStep()), /Kept because another automation.*motion_fusion/s);
});

test('CA4-245/S32: discard removes the new guard profile when the Room has two profiles', async () => {
  const instance = panel();
  const descriptor = {reaction_descriptor_id: 'light', version: '1'};
  instance._descriptors = [descriptor];
  instance._items.guard_profile = ['first', 'second'].map(id => ({object_id: id,
    definition: {guard_profile_id: id, subject: {scope: 'room', room_id: 'kitchen'}}}));
  instance._startDraft = () => { instance._draft = {payload: {
    reaction_id: 'new_reaction', canonical_descriptor_configuration: {}}}; };
  instance._setDraftPayload = (_path, payload) => { instance._draft.payload = payload; };
  instance._setGoalAddress = () => {};
  instance._t = value => value;
  instance._chooseGoal('kitchen', {...resolvedGoal('kitchen_guards'),
    reaction_descriptor_id: 'light'});
  const created = instance._edits.find(edit => edit.object_kind === 'guard_profile');
  assert.equal(created.object_id, 'kitchen_guards');
  assert.deepEqual(instance._draft.stagedEditKeys, ['guard_profile\0kitchen_guards']);
  instance._openGoalDraft = instance._draft;
  instance._baseGeneration = 'g1';
  instance.hass.callWS = async () => ({errors: []});
  instance._newGoal();
  await instance._confirmGoalPrompt();
  assert.deepEqual(instance._edits, []);
});

test('CA4-245/S33: changing place asks; cancel retains draft; same goal is unchanged', async () => {
  const instance = goalDraftPanel();
  instance._openGoalDraft = {...instance._draft,
    goalKey: ['kitchen', 'light', '1', ''].join('\0')};
  instance._goalPlace = {scope: 'room', room_id: 'kitchen'};
  const originalOpenDraft = instance._openGoalDraft;
  instance._selectGoalChoice({roomId: 'kitchen', goal: {reaction_descriptor_id: 'light', version: '1'}});
  assert.ok(instance._goalPrompt == null);
  const originalDraft = instance._draft;
  instance._selectGoalChoice({roomId: 'kitchen', goal: {reaction_descriptor_id: 'light', version: '2'}});
  assert.equal(instance._goalPrompt.kind, 'switch');
  assert.equal(instance._openGoalDraft, originalOpenDraft);
  assert.equal(instance._draft, originalDraft);
  instance._goalPrompt = null;
  instance._selectGoalPlace({scope: 'room', room_id: 'bathroom'});
  assert.equal(instance._goalPrompt.kind, 'switch');
  buttonAction(instance._renderGoalPrompt(), 'Cancel')();
  assert.equal(instance._goalPlace.room_id, 'kitchen');
  assert.equal(instance._openGoalDraft.goalKey, ['kitchen', 'light', '1', ''].join('\0'));
  instance._selectGoalPlace({scope: 'room', room_id: 'bathroom'});
  instance.hass.callWS = async () => ({errors: []});
  await instance._confirmGoalPrompt();
  assert.equal(instance._openGoalDraft, null);
  assert.equal(instance._goalPlace?.room_id, 'bathroom');
});

test('CA4-245/S16: Whole house has Other automations and no Room goals', () => {
  const instance = panel();
  instance._address = parseAddress('/heima/automations/goal');
  instance._goalPlace = {scope: 'casa', room_id: null, zone_id: null, room_ids: null};
  instance._descriptors = [{reaction_descriptor_id: 'weather', version: '1',
    label_key: 'reaction_descriptor.safety.weather_protection.label'}];
  instance._goalsByRoom = {kitchen: {goals: [{label_key: 'goal.light'}]}};
  const calls = [];
  instance.hass.callWS = async request => { calls.push(request); return {errors: [],
    required_guard_capabilities: [], permitted_guard_capabilities: []}; };
  instance._startDraft = (_kind, descriptor) => { instance._draft = {kind: 'reaction', descriptor,
    payload: {subject: instance._goalPlace, canonical_descriptor_configuration: {}}}; };
  instance._validateDraft = () => {};
  const view = markup(instance._renderGoalStep());
  assert.match(view, /Whole house.*Other automations/s);
  assert.doesNotMatch(view, /goal.light/);
  instance._selectGoalChoice({descriptor: instance._descriptors[0], place: instance._goalPlace});
  assert.equal(instance._draft.otherAutomation, true);
  assert.equal(instance._goalStep, 1);
  assert.deepEqual(instance._goalStepTokens(), ['goal', 'settings', 'conditions', 'review']);
  assert.equal(calls.some(request => request.type === 'heima/v3/goals/list'), false);
});

test('CA4-245/S16: an other automation has Settings and shows subject validator errors', async () => {
  const instance = panel();
  instance._address = parseAddress('/heima/automations/goal');
  instance._baseGeneration = 'g1';
  instance._goalPlace = {scope: 'casa', room_id: null, zone_id: null, room_ids: null};
  const descriptor = {reaction_descriptor_id: 'weather', version: '1',
    label_key: 'reaction_descriptor.routine.actuation_bundle.label',
    legal_action_intents: ['cover_position'], permitted_direct_envelope: {}};
  instance._descriptors = [descriptor];
  instance._needSerial = 0;
  instance._validateSerial = 0;
  instance._loadPanelReads = () => {};
  instance.requestUpdate = () => {};
  instance.hass.callWS = async () => ({errors: [{object_kind: 'reaction',
    object_id: 'weather_goal', field_path: '/subject', code: 'invalid_value', params: {}}]});
  instance._selectGoalChoice({descriptor, place: instance._goalPlace});
  assert.deepEqual(instance._goalStepTokens(), ['goal', 'settings', 'conditions', 'review']);
  instance._draft.payload.reaction_id = 'weather_goal';
  await instance._validateDraft();
  assert.match(markup(instance._renderReactionFields()), /Subject.*This value is invalid/s);
});

test('CA4-245: a Room other automation opens Settings without loading goals', async () => {
  const instance = validatingGoalPanel();
  instance._descriptors = [{reaction_descriptor_id: 'weather', version: '1',
    label_key: 'goal.weather', legal_action_intents: ['cover_position'],
    permitted_direct_envelope: {}}];
  instance._baseGeneration = 'g1';
  instance._needSerial = 0;
  instance._loadDraftNeed = HeimaPanel.prototype._loadDraftNeed.bind(instance);
  const calls = [];
  instance.hass.callWS = async request => { calls.push(request); return {errors: []}; };
  const place = {scope: 'room', room_id: 'kitchen'};

  instance._selectGoalChoice({descriptor: instance._descriptors[0], place});

  assert.equal(instance._goalStep, 1);
  assert.deepEqual(instance._goalStepTokens(), ['goal', 'settings', 'conditions', 'review']);
  assert.equal(calls.some(request => request.type === 'heima/v3/goals/list'), false);
});

test('CA4-245/S2: a Room goal names its needs and opens at once', () => {
  const instance = panel();
  instance._address = parseAddress('/heima/automations/goal?room=kitchen');
  instance._goalPlace = {scope: 'room', room_id: 'kitchen'};
  instance._descriptors = [{reaction_descriptor_id: 'light', version: '1',
    label_key: 'goal.light', member_channel_pairs: {light_state: [
      {channel_kind: 'light', actuation_adapter_id: 'ha_light'}]}}];
  const goal = {reaction_descriptor_id: 'light', version: '1', label_key: 'goal.light',
    needs: [{kind: 'channel', actuation_adapter_ids: ['ha_light']}], required_guard_bindings: []};
  instance._goalsByRoom = {kitchen: {goals: [goal]}};
  const view = instance._renderGoalStep();
  const rendered = markup(view);
  assert.match(rendered, /<span class="goal-needs">Needs: Light/);
  assert.doesNotMatch(rendered, /goal_start/);
  assert.equal(en.goal_needs_devices, 'Needs: {devices}');
  assert.equal(it.goal_needs_devices, 'Ti serve: {devices}');
  let chosen;
  instance._chooseGoal = (roomId, selected) => { chosen = {roomId, selected}; };
  instance._selectGoalChoice({roomId: 'kitchen', goal, place: instance._goalPlace});
  assert.deepEqual(chosen, {roomId: 'kitchen', selected: goal});
});

test('CA4-245: selecting a goal opens its draft without a second action', () => {
  const instance = validatingGoalPanel();
  instance._recordChangeGroup = () => {};
  instance._startDraft = (_kind, descriptor, _variant, _load, payload) => { instance._draft = {
    kind: 'reaction', id: '', descriptor, changeGroupId: 'goal', touchedPaths: [], payload}; };
  instance._descriptors[0].required_guard_bindings = [];
  instance._setDraftPayload = (_path, payload) => { instance._draft.payload = payload; };
  const goal = resolvedGoal();

  instance._selectGoalChoice({roomId: 'kitchen', goal,
    place: {scope: 'room', room_id: 'kitchen'}});

  assert.equal(instance._openGoalDraft, instance._draft);
  assert.equal(instance._draft.goal, goal);
  assert.ok(instance._goalStep > 0);
});

test('CA4-245: needs loading hides Conditions and Reaction form until the first reply', async () => {
  const instance = validatingGoalPanel();
  instance._recordChangeGroup = () => {};
  instance._baseGeneration = 'g1';
  instance._needSerial = 0;
  instance._draftNeeds = [];
  instance._draftNeedsLoading = false;
  instance._draftNeedBinding = null;
  instance._startDraft = (_kind, descriptor, _variant, _load, payload) => { instance._draft = {
    kind: 'reaction', id: '', descriptor, changeGroupId: 'goal', touchedPaths: [], payload}; };
  instance._setDraftPayload = (_path, payload) => {
    instance._draft.payload = payload;
    instance._loadDraftNeed();
  };
  instance._loadDraftNeed = HeimaPanel.prototype._loadDraftNeed.bind(instance);
  instance._goalStepLabel = token => token;
  instance._goalStepDone = () => false;
  instance._goalConditionsDone = () => false;
  instance._goalNeedLabel = () => 'Motion';
  instance._roomName = () => 'Kitchen';
  instance._renderGoalPrompt = () => '';
  instance._renderGoalConditions = () => '<section class="goal-conditions"></section>';
  instance._renderReactionFields = () => '<form class="reaction-form"></form>';
  instance._renderFormPage = () => '<form class="reaction-form"></form>';
  let answer;
  instance.hass.callWS = request => request.type === 'heima/v3/goals/list'
    ? new Promise(resolve => { answer = resolve; }) : Promise.resolve({errors: []});
  const goal = resolvedGoal();

  instance._selectGoalChoice({roomId: 'kitchen', goal,
    place: {scope: 'room', room_id: 'kitchen'}});

  const loading = markup(instance._renderGoalPage());
  assert.equal(instance._draftNeedsLoading, true);
  assert.doesNotMatch(loading, /goal-conditions|reaction-form/);
  assert.match(loading, /loading/);
  answer({errors: [], goals: [], staged_reactions: [{reaction_id: instance._draft.payload.reaction_id,
    needs: [{kind: 'fact_type', fact_ref: {fact_type: 'motion'}, met: true}]}]});
  await new Promise(resolve => setImmediate(resolve));

  const ready = markup(instance._renderGoalPage());
  assert.equal(instance._draftNeedsLoading, false);
  assert.match(ready, /goal-steps.*Motion/s);
});

test('CA4-245: place and open goal buttons expose selection accessibly', () => {
  const instance = panel();
  instance._t = value => value;
  instance._goalPlace = {scope: 'room', room_id: 'kitchen'};
  const selected = {reaction_descriptor_id: 'light', version: '1', label_key: 'Light'};
  const other = {reaction_descriptor_id: 'weather', version: '1', label_key: 'Weather'};
  instance._goalsByRoom.kitchen = {goals: [selected, other]};
  instance._openGoalDraft = {goalKey: ['kitchen', 'light', '1', ''].join('\0')};

  const view = markup(instance._renderGoalStep());

  assert.equal((view.match(/aria-current=true/g) || []).length, 2);
  assert.equal((view.match(/aria-current=false/g) || []).length, 2);
  assert.match(view, /<span>Light<\/span>/);
  assert.match(view, /<span>Weather<\/span>/);
  assert.match(view, /aria-current=false[\s\S]*?goal_whole_house/);
});

test('CA4-245/S3/S29: group choice is in the channel step and counter includes Conditions', () => {
  const instance = goalDraftPanel();
  instance._draft.descriptor = {legal_action_intents: ['light_state'], max_actuation_members: 8,
    member_channel_pairs: {light_state: [{channel_kind: 'light', actuation_adapter_id: 'ha_light'}]}};
  instance._draft.payload.canonical_descriptor_configuration.bundle = [
    {action_intent: 'light_state', actuator_id: 'a', controlled_channel: 'on_off'},
    {action_intent: 'light_state', actuator_id: 'b', controlled_channel: 'on_off'},
  ];
  instance._draftNeeds = [{kind: 'channel', met: true,
    actuation_adapter_ids: ['ha_light'], suggestion_keys: []}];
  instance._goalStep = 1;
  instance._goalChangeStep = 0;
  instance._goalCheckedPairs = {};
  instance._items.actuator = ['a', 'b'].map(id => ({object_id: id,
    definition: {display_name: id, where: {scope: 'room', room_id: 'kitchen'},
      channels: [{channel_kind: 'light', actuation_adapter_id: 'ha_light',
        controlled_channel: 'on_off'}]}}));
  instance._renderErrors = () => '';
  const view = markup(instance._renderGoalPage());
  assert.match(view, /Step 2 of 4/);
  assert.match(view, /Each on its own.*Together.*Use selection/s);
  instance._goalStep = 3;
  assert.doesNotMatch(markup(instance._renderGoalReview()), /Each on its own|Together/);
});

test('CA4-245/S10: Review has Change rows, visible names and a closed Advanced section', () => {
  const instance = goalDraftPanel();
  instance._draft.payload.display_name = 'Kitchen lights';
  instance._draft.payload.group_label = 'Evening lights';
  instance._draft.groupCreate = true;
  instance._draft.memberNames = ['Main light'];
  instance._draft.payload.canonical_descriptor_configuration.bundle = [
    {action_intent: 'light_state', controlled_channel: 'on_off'}];
  instance._draftNeeds = [];
  instance._goalStep = 2;
  instance._renderErrors = () => '';
  const view = markup(instance._renderGoalReview());
  assert.match(view, /Goal.*Change.*Conditions.*Change/s);
  assert.match(view, /Kitchen lights.*Evening lights.*Main light/s);
  assert.match(view, /<ha-expansion-panel><summary>Advanced/);
  assert.match(view, /trial \(notification only\).*before Apply/);
  assert.doesNotMatch(view, /controlled_channel/);
});

test('CA4-245 Conditions: required bindings are locked and done only when present', () => {
  const instance = goalDraftPanel();
  const binding = {capability: {capability_id: 'occupancy', version: '1'},
    canonical_binding: {fact_type: 'occupancy', where: {scope: 'casa'}}};
  instance._formSchemas.guard_profile = {fields: [{field_path: '/bindings', item_fields: [
    {variants: [{variant: 'occupancy', item_fields: [], default: binding}]}]}]};
  instance._draft.guardCapabilities = {required: [{capability: binding.capability,
    default_binding: binding}], permitted: [binding.capability]};
  instance._draft.payload.canonical_descriptor_configuration.guard_profile_id = 'kitchen_guards';
  instance._draft.conditionsProfile = {guard_profile_id: 'kitchen_guards', bindings: []};
  assert.equal(instance._goalConditionsDone(), false);
  assert.match(markup(instance._renderGoalConditions()), /Someone is home.*Required by the goal/s);
  instance._draft.conditionsProfile.bindings = [binding];
  assert.equal(instance._goalConditionsDone(), true);
});

test('CA4-245/S5/S6/S39: validation locks required bindings and leaves invalid members undone', () => {
  const instance = conditionPanel();
  instance._receiveGoalGuardCapabilities({errors: [],
    required_guard_capabilities: [{capability: occupancy.capability, default_binding: occupancy}],
    permitted_guard_capabilities: [occupancy.capability, dark.capability]});
  assert.equal(instance._draft.conditionsProfile.bindings[0].capability.capability_id, 'occupancy');
  assert.equal(instance._goalConditionsDone(), true);
  const view = markup(instance._renderGoalConditions());
  assert.match(view, /Someone is home.*Required by the goal/s);
  assert.match(view, /It is dark enough/);
  instance._toggleGoalCondition('ambient_dark', true);
  assert.equal(instance._goalConditionsDone(), false);
  assert.match(markup(instance._renderGoalConditions()), /Create from an HA entity/);
  instance._receiveGoalGuardCapabilities({errors: [{field_path: '/bundle/0'}]});
  assert.equal(instance._goalConditionsDone(), false);
  assert.doesNotMatch(markup(instance._renderGoalConditions()), /Required by the goal/);
});

test('CA4-245/S6 CA4-209/S4: dark condition needs its producer and hides engine fields', () => {
  const instance = conditionPanel();
  instance._draft.guardCapabilities = {required: [], permitted: [dark.capability]};
  instance._draft.conditionsProfile = {guard_profile_id: 'kitchen_guards', bindings: [dark]};
  instance._items.sensor = [{object_id: 'lux', definition: {display_name: 'Studio lux',
    fact_type: 'studio.lux', where: {scope: 'room', room_id: 'kitchen'},
    expected_device_class: 'illuminance'}}];
  let view = markup(instance._renderGoalConditions());
  assert.match(view, /Create from an HA entity/);
  assert.doesNotMatch(view, /room_signal\.dark_kitchen|studio\.lux|room_id|kitchen_guards/);
  assert.equal(instance._goalConditionsDone(), false);
  assert.match(view, /class="primary"[^>]*disabled[^>]*true/);
  instance._draft.descriptor = {optional_direct_axes: [{slot_id: 'quiet',
    legal_subject_scopes: ['room'], buckets: [{value: true, label_key: 'quiet'}],
    producer_requirement: {fact_type: 'quiet_hours.active'}}, {slot_id: 'privacy',
    legal_subject_scopes: ['room'], buckets: [{value: true, label_key: 'privacy'}],
    producer_requirement: {fact_type: 'privacy.active'}}]};
  assert.equal(instance._goalConditionsDone(), false);
  instance._draft.payload.canonical_descriptor_configuration.canonical_envelope = {
    axes: [{slot_id: 'quiet'}, {slot_id: 'privacy'}],
    supported_cells: [{axis_values: [{value: true}, {value: null}]}]};
  assert.equal(instance._goalConditionsDone(), false);
});

test('CA4-245/S6/S7 CA4-209/S4: pending matching Fusion is named, selected and linked', () => {
  const instance = conditionPanel();
  instance._draft.guardCapabilities = {required: [], permitted: [dark.capability]};
  instance._draft.conditionsProfile = {guard_profile_id: 'kitchen_guards', bindings: [dark]};
  const fusion = (id, name, room, strategy) => ({object_kind: 'fusion_rule', object_id: id,
    operation: 'add', payload: {display_name: name, produces: `${room}.dark`,
      where: {scope: 'room', room_id: room}, strategy: {kind: 'formula_strategy',
        formula_id: strategy, configuration: {direction: 'below', entry_threshold: 20,
          exit_threshold: 30}}}});
  instance._edits = [fusion('dark_ok', 'Kitchen dark', 'kitchen',
    'numeric.hysteresis_condition.v1'), fusion('wrong_strategy', 'Wrong strategy', 'kitchen',
    'other.strategy'), fusion('wrong_room', 'Other room', 'studio',
    'numeric.hysteresis_condition.v1')];
  const rendered = instance._renderGoalConditions();
  const view = markup(rendered);
  assert.match(view, /Kitchen dark/);
  assert.match(view, /Other room/);
  assert.doesNotMatch(view, /Wrong strategy|kitchen\.dark|studio\.dark/);
  assert.equal(instance._goalConditionsDone(), false);
  const select = (function find(value) {
    if (Array.isArray(value)) return value.map(find).find(Boolean);
    if (!value?.strings || !value?.values) return null;
    if (value.strings.join('').includes('<ha-select') &&
        value.values.some(item => typeof item === 'function')) return value;
    return value.values.map(find).find(Boolean);
  })(rendered);
  assert.ok(select);
  const change = select.values.find(item => typeof item === 'function');
  change({target: {value: 'fusion_rule:dark_ok'}});
  assert.deepEqual(instance._draft.conditionsProfile.bindings[0].canonical_binding,
    {fact_type: 'kitchen.dark', where: {scope: 'room', room_id: 'kitchen'}});
  assert.equal(instance._goalConditionsDone(), true);
  assert.match(markup(instance._renderGoalConditions()), /Threshold: 20 \/ 30.*Open/s);
});

test('FIX-GOAL-2-FIX: ambient dark offers legal-location Fusion from its casa default', () => {
  const instance = conditionPanel();
  instance._draft.guardCapabilities = {required: [], permitted: [dark.capability]};
  instance._draft.conditionsProfile = {guard_profile_id: 'kitchen_guards', bindings: []};
  const variant = instance._conditionVariants().find(item => item.variant === 'ambient_dark');
  variant.default = structuredClone(variant.default);
  variant.default.canonical_binding.where = structuredClone(home);
  variant.item_fields[0].item_fields[0].requirement.location_kinds = ['room', 'zone', 'casa'];
  const fusion = (id, name, room, strategy) => ({object_kind: 'fusion_rule', object_id: id,
    operation: 'add', payload: {display_name: name, produces: 'room_signal.dark_kitchen',
      where: room, strategy: {kind: 'formula_strategy', formula_id: strategy,
        configuration: {direction: 'below', entry_threshold: 20, exit_threshold: 30}}}});
  instance._edits = [fusion('kitchen_dark', 'Kitchen dark',
    {scope: 'room', room_id: 'kitchen'}, 'numeric.hysteresis_condition.v1'),
  fusion('wrong_strategy_casa', 'Wrong strategy at casa', home, 'other.strategy')];

  instance._toggleGoalCondition('ambient_dark', true);
  const rendered = instance._renderGoalConditions();
  const view = markup(rendered);
  assert.match(view, /Kitchen dark/);
  assert.doesNotMatch(view, /Wrong strategy at casa/);
  assert.equal(instance._draft.conditionsProfile.bindings[0].canonical_binding.where.scope, 'casa');
  assert.equal(instance._goalConditionsDone(), false);

  const select = (function find(value) {
    if (Array.isArray(value)) return value.map(find).find(Boolean);
    if (!value?.strings || !value?.values) return null;
    if (value.strings.join('').includes('<ha-select') &&
        value.values.some(item => typeof item === 'function')) return value;
    return value.values.map(find).find(Boolean);
  })(rendered);
  assert.ok(select);
  select.values.find(item => typeof item === 'function')({target: {value: 'fusion_rule:kitchen_dark'}});
  assert.deepEqual(instance._draft.conditionsProfile.bindings[0].canonical_binding,
    {fact_type: 'room_signal.dark_kitchen', where: {scope: 'room', room_id: 'kitchen'}});
  assert.equal(instance._goalConditionsDone(), true);
  assert.match(markup(instance._renderGoalConditions()), /class="primary"[^>]*disabled[^>]*false/);
});

test('FIX-GOAL-2-FIX: a checked binding needs both the producer fact and Location', () => {
  const instance = conditionPanel();
  const requirement = instance._conditionRequirement(dark);
  const binding = {canonical_binding: {fact_type: 'room_signal.dark_kitchen',
    where: {scope: 'room', room_id: 'kitchen'}}};
  const producer = (id, produces, where) => ({object_id: id, definition: {produces, where,
    strategy: {kind: 'formula_strategy', formula_id: 'numeric.hysteresis_condition.v1',
      configuration: {direction: 'below'}}}});

  // MC/DC: fact type changes the result while Location matches.
  instance._items.fusion_rule = [producer('wrong_fact', 'other.dark', binding.canonical_binding.where)];
  assert.equal(instance._conditionProducer(binding, requirement), null);
  instance._items.fusion_rule = [producer('matching_fact', 'room_signal.dark_kitchen',
    binding.canonical_binding.where)];
  assert.equal(instance._conditionProducer(binding, requirement).id, 'matching_fact');

  // MC/DC: Location changes the result while fact type matches.
  instance._items.fusion_rule = [producer('wrong_location', 'room_signal.dark_kitchen',
    {scope: 'room', room_id: 'studio'})];
  assert.equal(instance._conditionProducer(binding, requirement), null);
  instance._items.fusion_rule = [producer('matching_location', 'room_signal.dark_kitchen',
    binding.canonical_binding.where)];
  assert.equal(instance._conditionProducer(binding, requirement).id, 'matching_location');
});

test('CA4-245/S34/S35/S38: other automations get place profiles only after compatible validation', () => {
  const instance = conditionPanel();
  instance._draft.otherAutomation = true;
  instance._draft.payload.subject = home;
  instance._items.guard_profile = [{object_id: 'casa_guards', definition: {subject: home,
    bindings: [{capability: {capability_id: 'thermal_bounds', version: '1'}}]}}];
  assert.deepEqual(instance._goalStepTokens(), ['goal', 'settings', 'conditions', 'review']);
  assert.equal(instance._draft.payload.canonical_descriptor_configuration.guard_profile_id, null);
  instance._receiveGoalGuardCapabilities({errors: [], required_guard_capabilities: [],
    permitted_guard_capabilities: []});
  assert.equal(instance._draft.payload.canonical_descriptor_configuration.guard_profile_id,
    'casa_guards_2');
  assert.deepEqual(instance._draft.conditionsProfile.bindings, []);
  assert.equal(instance._goalConditionsDone(), true);
  const zone = conditionPanel();
  zone._draft.otherAutomation = true;
  zone._draft.payload.subject = {scope: 'zone', zone_id: 'piano_terra'};
  zone._receiveGoalGuardCapabilities({errors: [], required_guard_capabilities: [],
    permitted_guard_capabilities: []});
  assert.equal(zone._draft.conditionsProfile.guard_profile_id, 'piano_terra_guards');
});

test('CA4-245/S38: incompatible goal prefill is replaced and its unused add is discarded', () => {
  const instance = conditionPanel();
  instance._draft.payload.canonical_descriptor_configuration.guard_profile_id = 'kitchen_guards';
  instance._draft.stagedEditKeys = ['guard_profile\0kitchen_guards'];
  instance._edits = [{object_kind: 'guard_profile', object_id: 'kitchen_guards',
    operation: 'add', payload: {guard_profile_id: 'kitchen_guards',
      subject: {scope: 'room', room_id: 'kitchen'}, bindings: [{capability:
        {capability_id: 'thermal_bounds', version: '1'}}]}}];
  instance._receiveGoalGuardCapabilities({errors: [],
    required_guard_capabilities: [{capability: occupancy.capability, default_binding: occupancy}],
    permitted_guard_capabilities: [occupancy.capability]});
  assert.equal(instance._draft.conditionsProfile.guard_profile_id, 'kitchen_guards_2');
  assert.equal(instance._edits.some(edit => edit.object_id === 'kitchen_guards'), false);
  assert.equal(instance._edits.some(edit => edit.object_id === 'kitchen_guards_2'), true);
});

test('CA4-245/S36/S37: changing members retains old required bindings as optional', () => {
  const instance = conditionPanel();
  const thermal = {capability: {capability_id: 'thermal_bounds', version: '1'},
    default_binding: null};
  instance._formSchemas.guard_profile.fields[0].item_fields[0].variants.push({
    variant: 'thermal_bounds', default: {capability: thermal.capability,
      canonical_binding: {fact_type: null, where: home}}, item_fields: []});
  instance._receiveGoalGuardCapabilities({errors: [],
    required_guard_capabilities: [thermal], permitted_guard_capabilities: [thermal.capability]});
  assert.equal(instance._goalConditionsDone(), false);
  assert.match(markup(instance._renderGoalConditions()), /thermal_bounds.*Required by the goal/s);
  instance._receiveGoalGuardCapabilities({errors: [], required_guard_capabilities: [],
    permitted_guard_capabilities: [thermal.capability]});
  assert.equal(instance._draft.conditionsProfile.bindings.length, 1);
  assert.doesNotMatch(markup(instance._renderGoalConditions()), /Required by the goal/);
});

test('CA4-245/S6: choosing a Sensor opens Fusion and completes its binding on return', async () => {
  const instance = conditionPanel();
  instance._goalStep = 2;
  instance._draft.conditionsProfile = {guard_profile_id: 'kitchen_guards', bindings: [dark]};
  instance._draft.guardCapabilities = {required: [], permitted: [dark.capability]};
  instance._formSchemas.fusion_rule = {fields: []};
  instance.hass.callWS = async () => [];
  instance._startProducerFlow('/bindings/0/canonical_binding/fact_type',
    {fact_type: 'room_signal.dark_kitchen', location_kinds: ['room'],
      fusion: {strategy_id: 'numeric.hysteresis_condition.v1', parameters: {direction: 'below'}}});
  instance._startFusionProducer({fact_type: 'illuminance', where: {scope: 'room', room_id: 'kitchen'},
    unit: 'lx'});
  assert.deepEqual(instance._draft.payload.inputs, [
    {fact_type: 'illuminance', where: {scope: 'room', room_id: 'kitchen'}, previous_cycle: false},
    {fact_type: 'room_signal.dark_kitchen', where: {scope: 'room', room_id: 'kitchen'},
      previous_cycle: true}]);
  assert.deepEqual(instance._draft.payload.where, {scope: 'room', room_id: 'kitchen'});
  assert.equal(instance._draft.requiredDecisions.includes('/where'), false);
  const edited = structuredClone(instance._draft.payload);
  edited.produces = 'room_signal.darker_kitchen';
  instance._setDraftPayload('/produces', edited);
  assert.equal(instance._draft.payload.inputs[1].fact_type, 'room_signal.darker_kitchen');
  const moved = structuredClone(instance._draft.payload);
  moved.where = {scope: 'room', room_id: 'hall'};
  instance._setDraftPayload('/where', moved);
  assert.deepEqual(instance._draft.payload.inputs[1].where, moved.where);
  assert.equal(instance._draft.payload.strategy.configuration.entry_threshold, null);
  assert.equal(instance._draft.payload.strategy.configuration.exit_threshold, null);
  assert.ok(instance._draft.requiredDecisions.includes('/strategy/configuration/entry_threshold'));
  instance._finishProducerFlow({produces: 'room_signal.dark_kitchen',
    where: {scope: 'room', room_id: 'kitchen'}});
  instance._items.fusion_rule = [{object_id: 'kitchen_dark', definition: {
    produces: 'room_signal.dark_kitchen', where: {scope: 'room', room_id: 'kitchen'},
    strategy: {kind: 'formula_strategy', formula_id: 'numeric.hysteresis_condition.v1',
      configuration: {direction: 'below', entry_threshold: 20, exit_threshold: 30}}}}];
  assert.equal(instance._draft.conditionsProfile.bindings[0].canonical_binding.fact_type,
    'room_signal.dark_kitchen');
  assert.deepEqual(instance._draft.conditionsProfile.bindings[0].canonical_binding.where,
    {scope: 'room', room_id: 'kitchen'});
  assert.equal(instance._goalConditionsDone(), true);
  assert.equal(instance._goalStep, 2);
});

test('CA4-245/S7: chosen Fusion threshold is read only and links to its page', () => {
  const instance = conditionPanel();
  instance._draft.guardCapabilities = {required: [], permitted: [dark.capability]};
  instance._draft.conditionsProfile = {guard_profile_id: 'kitchen_guards', bindings: [{...dark,
    canonical_binding: {fact_type: 'room_signal.dark_kitchen',
      where: {scope: 'room', room_id: 'kitchen'}}}]};
  instance._items.fusion_rule = [{object_id: 'kitchen_dark', definition: {
    produces: 'room_signal.dark_kitchen', where: {scope: 'room', room_id: 'kitchen'},
    strategy: {kind: 'formula_strategy', formula_id: 'numeric.hysteresis_condition.v1',
      configuration: {direction: 'below', entry_threshold: 20, exit_threshold: 30}}}}];
  const view = markup(instance._renderGoalConditions());
  assert.match(view, /Threshold: 20 \/ 30.*Open/s);
});

test('CA4-245/S8/S28: shared profile change stages one replace and linked revalidations', async () => {
  const instance = conditionPanel();
  instance._items.guard_profile = [{object_kind: 'guard_profile', object_id: 'kitchen_guards',
    owner_layer: 'layer5', fingerprint: 'profile-fp', definition: {guard_profile_id: 'kitchen_guards',
      subject: {scope: 'room', room_id: 'kitchen'}, bindings: [occupancy]}}];
  instance._draft.payload.canonical_descriptor_configuration.guard_profile_id = 'kitchen_guards';
  instance._draft.guardCapabilities = {required: [{capability: occupancy.capability,
    default_binding: occupancy}], permitted: [occupancy.capability, dark.capability]};
  instance._draft.conditionsProfile = {guard_profile_id: 'kitchen_guards',
    subject: {scope: 'room', room_id: 'kitchen'}, bindings: [occupancy, {...dark,
      canonical_binding: {fact_type: 'room_signal.dark_kitchen', where: {scope: 'room', room_id: 'kitchen'}}}]};
  instance._items.fusion_rule = [{object_id: 'kitchen_dark', definition: {
    produces: 'room_signal.dark_kitchen', where: {scope: 'room', room_id: 'kitchen'},
    strategy: {kind: 'formula_strategy', formula_id: 'numeric.hysteresis_condition.v1',
      configuration: {direction: 'below'}}}}];
  instance._draft.guardUsers = ['r1', 'r2'];
  instance.hass.callWS = async request => request.type === 'heima/v3/objects/get'
    ? {composed_generation_id: 'g1', object: {object_kind: 'reaction', object_id: request.object_id,
      owner_layer: 'layer5', fingerprint: `${request.object_id}-fp`,
      definition: {reaction_id: request.object_id}}} : {errors: []};
  await instance._stageGoalConditions();
  assert.equal(instance._edits.filter(edit => edit.object_kind === 'guard_profile').length, 1);
  assert.equal(instance._edits.filter(edit => edit.object_kind === 'reaction').length, 2);
  assert.equal(instance._edits.every(edit => edit.operation === 'replace'), true);
  assert.deepEqual(new Set(instance._draft.stagedEditKeys), new Set([
    'guard_profile\0kitchen_guards', 'reaction\0r1', 'reaction\0r2']));
  assert.equal(instance._goalStep, 1);
});

test('CA4-245/S8: invalid shared-user revalidation reaches preview', async () => {
  const instance = conditionPanel();
  instance._items.guard_profile = [{object_kind: 'guard_profile', object_id: 'kitchen_guards',
    owner_layer: 'layer5', fingerprint: 'profile-fp', definition: {guard_profile_id: 'kitchen_guards',
      subject: {scope: 'room', room_id: 'kitchen'}, bindings: []}}];
  instance._draft.guardCapabilities = {required: [], permitted: [occupancy.capability]};
  instance._draft.conditionsProfile = {guard_profile_id: 'kitchen_guards',
    subject: {scope: 'room', room_id: 'kitchen'}, bindings: [occupancy]};
  instance._draft.guardUsers = ['r1'];
  assert.equal(instance._goalConditionsDone(), true);
  instance.hass.callWS = async request => request.type === 'heima/v3/objects/get'
    ? {composed_generation_id: 'g1', object: {object_kind: 'reaction', object_id: 'r1',
      owner_layer: 'layer5', fingerprint: 'r1-fp', definition: {reaction_id: 'r1'}}}
    : {errors: [{object_kind: 'reaction', object_id: 'r1', field_path: '/trigger',
      code: 'invalid_value', params: {}}]};
  await instance._stageGoalConditions();
  assert.equal(instance._edits.filter(edit => edit.object_kind === 'reaction').length, 1);
  assert.equal(instance._goalStep, 1);
});

test('CA4-245/S8: shared-profile users are named before a Conditions change', () => {
  const instance = conditionPanel();
  const profile = {guard_profile_id: 'kitchen_guards',
    subject: {scope: 'room', room_id: 'kitchen'}, bindings: []};
  instance._items.guard_profile = [{object_id: 'kitchen_guards', definition: profile}];
  instance._draft.guardCapabilities = {required: [], permitted: []};
  instance._draft.conditionsProfile = structuredClone(profile);
  instance._draft.guardUsers = ['r1'];
  assert.match(markup(instance._renderGoalConditions()), /First reaction.*trial/s);
});

test('CA4-245/S9: unchanged active profile adds no edit', async () => {
  const instance = conditionPanel();
  const profile = {guard_profile_id: 'kitchen_guards',
    subject: {scope: 'room', room_id: 'kitchen'}, bindings: [occupancy]};
  instance._items.guard_profile = [{object_id: 'kitchen_guards', definition: profile}];
  instance._draft.guardCapabilities = {required: [{capability: occupancy.capability,
    default_binding: occupancy}], permitted: [occupancy.capability]};
  instance._draft.conditionsProfile = structuredClone(profile);
  await instance._stageGoalConditions();
  assert.deepEqual(instance._edits, []);
  assert.equal(instance._goalStep, 1);
});

test('CA4-245 popstate: back to Automations and forward to goal keep the draft', () => {
  const instance = goalDraftPanel();
  instance._draftNeeds = [{kind: 'generated_producer', met: false,
    fact_ref: {fact_type: 'presence'}}];
  instance._openGoalDraft = instance._draft;
  window.location.href = 'http://localhost/heima/automations';
  instance._handlePopState();
  assert.equal(instance._draft, null);
  assert.equal(instance._openGoalDraft.goalLabel, 'Turn on the light');
  window.location.href = 'http://localhost/heima/automations/goal?room=kitchen&step=presence';
  instance._handlePopState();
  assert.equal(instance._draft.goalLabel, 'Turn on the light');
  assert.equal(instance._goalStep, 1);
});

test('CA4-245/S4/S27: a nested Fusion Back keeps its Sensor level', () => {
  const instance = goalDraftPanel();
  const root = instance._draft;
  const sensor = {kind: 'sensor', payload: {sensor_id: 'motion', display_name: 'Motion'}};
  instance._nestedStack = [{type: 'device', kind: 'sensor', consumer: root, goalStep: 1},
    {type: 'producer', step: 'fusion', consumer: root, parentDraft: sensor,
      headingConsumer: sensor}];
  instance._syncNestedFlows();
  instance._draft = {kind: 'fusion_rule', payload: {fusion_id: ''}};
  instance._validateDraft = () => {};
  assert.match(markup(instance._renderGoalPage()), /nested-step.*Sensor.*nested-step.*Fusion/s);
  instance._cancelProducerFlow();
  assert.equal(instance._nestedStack.length, 1);
  assert.equal(instance._draft, sensor);
  assert.equal(instance._deviceFlow.kind, 'sensor');
});

test('CA4-245/S32: nested edits remain owned by the goal through two stack levels', () => {
  const instance = goalDraftPanel();
  const root = instance._draft;
  instance._nestedStack = [{type: 'producer', step: 'input', consumer: root},
    {type: 'producer', step: 'fusion', consumer: root}];
  instance._syncNestedFlows();
  instance._draft = {kind: 'fusion_rule', payload: {fusion_id: 'f1'}};
  instance._rememberGoalEdit({object_kind: 'fusion_rule', object_id: 'f1'});
  assert.deepEqual(instance._nestedStack.map(level => level.consumer.stagedEditKeys),
    [['fusion_rule\0f1'], ['fusion_rule\0f1']]);
  assert.deepEqual(instance._openGoalDraft.stagedEditKeys, ['fusion_rule\0f1']);
});

test('CA4-245/S31: goal Review add to changes opens the change set page', async () => {
  const instance = goalDraftPanel();
  let path;
  window.history.pushState = (_state, _title, value) => { path = value; };
  await instance._stageDraft();
  assert.equal(path, '/heima/changes');
  assert.equal(instance._draft, null);
  assert.equal(instance._address.section, 'changes');
  assert.equal(instance._address.type, undefined);
});

test('NAV-4-FIX2: goal Review returns to Automations after Apply (CA4-245/S49)', async () => {
  const instance = goalDraftPanel();
  instance._previewChanges = () => {};
  instance._loadSession = async () => {};
  instance._loadObjects = async () => {};
  instance._loadSetupProgress = async () => {};
  instance._loadPanelReads = async () => {};
  instance._conflicts = [];
  instance._busyChange = false;
  instance.hass.callWS = async request => request.type === 'heima/v3/change_set/apply'
    ? {} : {errors: []};
  let path;
  window.history.pushState = (_state, _title, value) => { path = value; };
  await instance._stageDraft();
  assert.deepEqual(instance._changesReturnAddress, parseAddress('/heima/automations'));
  instance._preview = {impact: {entries: []}, errors: []};
  await instance._applyChanges();
  assert.equal(path, '/heima/automations');
});

test('NAV-4-FIX2: preview restages edits added while the request is pending', async () => {
  const instance = panel();
  instance._address = {section: 'changes'};
  instance._baseGeneration = 'g1';
  instance._items = {reaction: []};
  instance._edits = [{owner_layer: 'layer2', object_kind: 'room', object_id: 'r1',
    operation: 'add', payload: {room_id: 'r1'}}];
  instance._conflicts = [];
  instance._busyChange = false;
  instance._loadSession = async () => {};
  instance._loadObjects = async () => {};
  instance._loadSetupProgress = async () => {};
  instance._loadPanelReads = async () => {};
  instance.requestUpdate = () => {};
  const requests = [];
  let releaseFirst;
  instance.hass.callWS = request => {
    requests.push(request);
    if (request.type === 'heima/v3/change_set/preview') {
      if (requests.filter(item => item.type === request.type).length === 1)
        return new Promise(resolve => { releaseFirst = resolve; });
      return Promise.resolve({impact: {entries: [{consumer_id: 'r1'}]},
        impact_fingerprint: 'fingerprint-current',
        errors: [], changes: []});
    }
    if (request.type === 'heima/v3/objects/list')
      return Promise.resolve({composed_generation_id: 'g1', objects: []});
    if (request.type === 'heima/v3/change_set/apply') return Promise.resolve({});
    throw new Error(`Unexpected request: ${request.type}`);
  };

  const previewing = instance._previewChanges();
  await new Promise(resolve => setImmediate(resolve));
  instance._edits = [...instance._edits, {owner_layer: 'layer2', object_kind: 'room',
    object_id: 'r2', operation: 'add', payload: {room_id: 'r2'}}];
  releaseFirst({impact: {entries: [{consumer_id: 'r1'}]}, impact_fingerprint: 'fingerprint-stale',
    errors: [], changes: []});
  await previewing;
  await instance._applyChanges();

  assert.equal(requests.filter(item => item.type === 'heima/v3/change_set/preview').length, 2);
  const apply = requests.find(item => item.type === 'heima/v3/change_set/apply');
  assert.equal(apply.change_set.edits.length, 2);
  assert.equal(apply.impact_fingerprint, 'fingerprint-current');
});

test('NAV-4-FIX2: nested suggestions inherit their consumer group', () => {
  const instance = panel();
  const consumer = {kind: 'reaction', changeGroupId: 'goal-group'};
  instance._nestedStack = [{type: 'device', consumer}];
  instance._newChangeGroup = () => { throw new Error('must reuse consumer group'); };
  const suggestion = {operation: 'add', object_kind: 'sensor', definition: {sensor_id: 's1'},
    key: {source: 'discovery_entity', source_id: 's1'}};
  instance._startSuggestion(suggestion);
  assert.equal(instance._draft.changeGroupId, 'goal-group');
});

test('NAV-4-FIX2: staging a goal does not restore its open draft during navigation', async () => {
  const instance = goalDraftPanel();
  const consumer = instance._draft;
  instance._nestedStack = [{type: 'device', consumer}];
  instance._syncNestedFlows();
  await instance._stageDraft();
  assert.equal(instance._openGoalDraft, null);
});

test('NAV-4-FIX2: Person and unnamed Reaction rows use effective names only', () => {
  const instance = panel();
  instance._haPersons = [{id: 'person-1', name: 'Ada Lovelace'}];
  instance._descriptors = [{reaction_descriptor_id: 'lights',
    label_key: 'reaction_descriptor.routine.actuation_bundle.label'}];
  instance._items.room = [{object_id: 'kitchen', definition: {display_name: 'Kitchen'}}];
  const person = {object_kind: 'person', object_id: 'p1', operation: 'add',
    payload: {person_id: 'p1', ha_person_id: 'person-1'}};
  const reaction = {object_kind: 'reaction', object_id: 'r1', operation: 'replace',
    payload: {reaction_id: 'r1', display_name: null, reaction_descriptor_id: 'lights',
      subject: {scope: 'room', room_id: 'kitchen'}}};
  assert.equal(instance._effectiveEditName(person), 'Ada Lovelace');
  assert.match(instance._effectiveEditName(reaction), /Turn on lights.*Kitchen/);
  const condition = {object_kind: 'guard_profile', object_id: 'opaque-id', operation: 'add',
    payload: {}};
  assert.equal(instance._effectiveEditName(condition), '');
  instance._edits = [person, reaction, condition];
  instance._conflicts = [];
  instance._preview = {errors: [], impact: {entries: []}, changes: []};
  instance._changeGroups = [{id: 'rows', type: 'object',
    editKeys: instance._edits.map(changeEditKey)}];
  const view = markup(instance._renderChangeSetPage());
  assert.match(view, /New Person Ada Lovelace/);
  assert.match(view, /Change Reaction Turn on lights when someone enters · Kitchen/);
  assert.match(view, /New Conditions/);
  assert.doesNotMatch(view, /New Person Person|New Conditions Conditions|opaque-id/);
});

test('CA4-245/S26 first start: goal Review returns to the goals step', async () => {
  const instance = goalDraftPanel();
  instance._setupActive = true;
  instance._setupStep = 'goals';
  let navigated = false;
  window.history.pushState = () => { navigated = true; };
  await instance._stageDraft();
  assert.equal(navigated, false);
  assert.equal(instance._draft, null);
  assert.equal(instance._address.type, 'goal');
});

test('CA4-245/S31 grouped goal also opens changes after Add to changes', async () => {
  const instance = goalDraftPanel();
  instance._openGoalDraft = instance._draft;
  instance._draft.groupCreate = true;
  instance._draft.groupBaseId = 'lights';
  instance._draft.memberNames = ['A', 'B'];
  instance._draft.payload.group_label = 'Kitchen lights';
  instance._draft.payload.canonical_descriptor_configuration.bundle = [
    {action_intent: 'light_state', actuator_id: 'a', controlled_channel: 'on_off',
      parameters: {}},
    {action_intent: 'light_state', actuator_id: 'b', controlled_channel: 'on_off',
      parameters: {}},
  ];
  await instance._stageDraft();
  assert.equal(instance._openGoalDraft, null);
  assert.equal(instance._draft, null);
  assert.equal(instance._address.section, 'changes');
  assert.deepEqual(instance._changesReturnAddress, parseAddress('/heima/automations'));
  assert.equal(instance._edits.filter(edit => edit.object_kind === 'reaction').length, 2);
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
  instance._goalStep = 1;
  instance._draftNeeds = [{kind: 'channel', actuation_adapter_ids: ['ha_light']}];
  instance._draft = {goalLabel: 'Light', descriptor: {legal_action_intents: ['light_state'],
    member_channel_pairs: {light_state: [{actuation_adapter_id: 'ha_light'}]}},
  payload: {subject: {scope: 'room', room_id: 'kitchen'},
    canonical_descriptor_configuration: {bundle: [{action_intent: 'light_state'}]}}};
  instance._setGoalAddress();
  assert.equal(path, '/heima/automations/goal?room=kitchen&step=light_state');
  instance._goalStep = 2;
  instance._setGoalAddress();
  assert.equal(path, '/heima/automations/goal?room=kitchen&step=conditions');
  instance._goalStep = 3;
  instance._setGoalAddress();
  assert.equal(path, '/heima/automations/goal?room=kitchen&step=review');
});

test('CA4-245/S21: Review changes opens the administrator changes address and stages preview', () => {
  const instance = panel();
  instance._edits = [{owner_layer: 'layer2', object_kind: 'room', object_id: 'r1',
    operation: 'add', payload: {room_id: 'r1'}}];
  let path;
  let previewed = false;
  window.history.pushState = (_state, _title, value) => { path = value; };
  instance._previewChanges = () => { previewed = true; };
  instance._openChanges();
  assert.equal(path, '/heima/changes');
  assert.equal(instance._address.section, 'changes');
  assert.equal(previewed, true);
});

test('CA4-245/S22: a kept edit joins every group whose remaining edit needs it', async () => {
  const instance = panel();
  instance._address = {section: 'devices'};
  instance.requestUpdate = () => {};
  const sensor = {owner_layer: 'layer2', object_kind: 'sensor', object_id: 'motion',
    operation: 'add', payload: {sensor_id: 'motion', display_name: 'Hall motion'}};
  const reaction = {owner_layer: 'layer5', object_kind: 'reaction', object_id: 'r1',
    operation: 'add', payload: {reaction_id: 'r1', display_name: 'Hall light'}};
  const sensorKey = changeEditKey(sensor);
  const reactionKey = changeEditKey(reaction);
  instance._edits = [sensor, reaction];
  instance._changeGroups = [
    {id: 'goal-a', type: 'goal', editKeys: [sensorKey]},
    {id: 'goal-b', type: 'goal', draft: {goalLabel: 'Hall light'},
      editKeys: [reactionKey]},
  ];
  instance._previewChanges = async () => {};
  instance.hass.callWS = async request => {
    const hasSensor = request.change_set.edits.some(edit => edit.object_id === 'motion');
    return {errors: request.edit.object_id === 'r1' && !hasSensor ? [{code: 'unknown_reference'}] : []};
  };

  await instance._discardChangeGroup(instance._changeGroups[0]);

  assert.deepEqual(instance._edits, [sensor, reaction]);
  assert.deepEqual(instance._changeGroups[0].editKeys, [reactionKey, sensorKey]);
  const view = markup(instance._renderChangeSetPage());
  assert.match(view, /Hall motion/);
  assert.match(view, /Hall light/);
});

test('CA4-245/S48: Apply returns to the address that opened the change set', async () => {
  const instance = panel();
  instance._address = parseAddress('/heima/automations/goal?room=kitchen&step=review');
  instance._edits = [{owner_layer: 'layer2', object_kind: 'room', object_id: 'r1',
    operation: 'add', payload: {room_id: 'r1'}}];
  instance._changeGroups = [{id: 'room', type: 'object', editKeys: [changeEditKey(instance._edits[0])]}];
  instance._preview = {errors: [], impact: {entries: []}};
  instance._conflicts = [];
  instance._busyChange = false;
  instance._loadSession = async () => {};
  instance._loadObjects = async () => {};
  instance._loadSetupProgress = async () => {};
  let panelReads = 0;
  instance._loadPanelReads = async () => { panelReads += 1; };
  instance._previewChanges = () => {};
  instance.requestUpdate = () => {};
  const calls = [];
  instance.hass.callWS = async request => { calls.push(request); return {}; };
  let path;
  window.history.pushState = (_state, _title, value) => { path = value; };

  instance._openChanges();
  assert.deepEqual(instance._changesReturnAddress,
    parseAddress('/heima/automations/goal?room=kitchen&step=review'));
  await instance._applyChanges();

  assert.equal(calls.length, 1);
  assert.equal(panelReads, 1);
  assert.equal(path, '/heima/automations/goal?room=kitchen&step=review');
  assert.deepEqual(instance._address, parseAddress('/heima/automations/goal?room=kitchen&step=review'));
  assert.equal(instance._toast, instance._t('toast_done'));
});

test('CA4-245/S48: Apply from a direct change set address returns to Overview', async () => {
  const instance = panel();
  instance._address = parseAddress('/heima/changes');
  instance._edits = [{owner_layer: 'layer2', object_kind: 'room', object_id: 'r1',
    operation: 'add', payload: {room_id: 'r1'}}];
  instance._changeGroups = [{id: 'room', type: 'object', editKeys: [changeEditKey(instance._edits[0])]}];
  instance._preview = {errors: [], impact: {entries: []}};
  instance._conflicts = [];
  instance._busyChange = false;
  instance._loadSession = async () => {};
  instance._loadObjects = async () => {};
  instance._loadSetupProgress = async () => {};
  instance._loadPanelReads = async () => {};
  instance.requestUpdate = () => {};
  instance.hass.callWS = async () => ({});
  let path;
  window.history.pushState = (_state, _title, value) => { path = value; };

  await instance._applyChanges();

  assert.equal(path, '/heima/overview');
  assert.equal(instance._address.section, 'overview');
  assert.equal(instance._toast, instance._t('toast_done'));
});

test('CA4-245/S48: Review changes saves its opening panel address', () => {
  const instance = panel();
  instance._address = parseAddress('/heima/automations/goal?room=kitchen&step=review');
  instance._edits = [{owner_layer: 'layer2', object_kind: 'room', object_id: 'r1',
    operation: 'add', payload: {room_id: 'r1'}}];
  instance._previewChanges = () => {};

  instance._openChanges();

  assert.deepEqual(instance._changesReturnAddress,
    parseAddress('/heima/automations/goal?room=kitchen&step=review'));
});

test('CA4-245/S3: Reaction review rows use effective Actuator names', () => {
  const instance = panel();
  const reaction = {owner_layer: 'layer5', object_kind: 'reaction', object_id: 'r1',
    operation: 'replace', payload: {reaction_id: 'r1', display_name: 'Hall light',
      canonical_descriptor_configuration: {bundle: [{actuator_id: 'new-lamp'}]}}};
  const actuator = {owner_layer: 'layer2', object_kind: 'actuator', object_id: 'new-lamp',
    operation: 'add', payload: {actuator_id: 'new-lamp', display_name: 'New lamp'}};
  instance._items.actuator = [{object_id: 'old-lamp', definition: {display_name: 'Old lamp'}}];
  instance._edits = [reaction, actuator];
  instance._changeGroups = [{id: 'reaction', type: 'object',
    editKeys: [changeEditKey(reaction)]}];
  instance._preview = {changes: [{object_kind: 'reaction', object_id: 'r1',
    operation: 'replace', fields: [{field_path: '/canonical_descriptor_configuration/bundle/0/actuator_id',
      old: 'old-lamp', new: 'new-lamp'}]}], impact: {entries: []}, errors: []};

  const view = markup(instance._renderChangeSetPage());

  assert.match(view, /Old lamp/);
  assert.match(view, /New lamp/);
  assert.doesNotMatch(view, /old-lamp|new-lamp/);
});

test('CA4-245/S7: goal prompt and place state are declared reactive', () => {
  for (const name of ['_goalPrompt', '_goalPlace'])
    assert.equal(globalThis.HeimaPanel.properties[name]?.state, true, `${name} must be reactive`);
});

test('CA4-245/S4: Reopen restores the edited goal label saved at Review', async () => {
  const instance = goalDraftPanel();
  const oldDraft = {...instance._draft, goalLabel: 'Old name', changeGroupId: 'goal'};
  const editedDraft = {...instance._draft, goalLabel: 'Edited name', changeGroupId: 'goal'};
  const edit = {owner_layer: 'layer5', object_kind: 'reaction', object_id: 'new_reaction',
    operation: 'add', payload: editedDraft.payload};
  instance._openGoalDraft = oldDraft;
  instance._draft = editedDraft;
  instance._edits = [];
  instance._changeGroups = [{id: 'goal', type: 'goal', draft: oldDraft,
    editKeys: [changeEditKey(edit)]}];
  instance._rememberGoalEdit = () => {};
  instance._navigate = () => {};
  instance._goalStepTokens = () => ['goal', 'review'];
  instance._setGoalAddress = () => {};

  await instance._stageDraft();
  await instance._reopenChangeGroup(instance._changeGroups[0]);

  assert.equal(instance._openGoalDraft.goalLabel, 'Edited name');
});

test('CA4-245/S22: group membership is view state and shared edits appear in both groups', () => {
  const edit = {owner_layer: 'layer2', object_kind: 'sensor', object_id: 'motion'};
  const key = changeEditKey(edit);
  const groups = [{id: 'goal', editKeys: [key]}, {id: 'other-flow', editKeys: [key]}];
  assert.deepEqual(editsForGroup([edit], groups[0]), [edit]);
  assert.deepEqual(editsForGroup([edit], groups[1]), [edit]);
  assert.deepEqual(edit, {owner_layer: 'layer2', object_kind: 'sensor', object_id: 'motion'});
});

test('CA4-245/S23: changes use house names and localized field values', () => {
  const instance = panel();
  const edit = {owner_layer: 'layer2', object_kind: 'room', object_id: 'opaque-room',
    operation: 'replace', payload: {room_id: 'opaque-room', display_name: 'Kitchen'}};
  instance._edits = [edit];
  instance._changeGroups = [{id: 'object', type: 'object', editKeys: [changeEditKey(edit)],
    objectKind: 'room'}];
  instance._preview = {changes: [{object_kind: 'room', object_id: 'opaque-room',
    operation: 'replace', fields: [{field_path: '/display_name', old: 'Old kitchen',
      new: 'Kitchen'}]}], impact: {entries: []}, errors: []};
  const view = markup(instance._renderChangeSetPage());
  assert.match(view, /Change Room\s+Kitchen/);
  assert.match(view, /Name:\s+Old kitchen\s+→\s+Kitchen/);
  assert.doesNotMatch(view, /opaque-room|\{"/);
});

test('CA4-245/S28: discarding one group keeps its edit in another group', async () => {
  const instance = panel();
  instance._address = {section: 'devices'};
  instance.requestUpdate = () => {};
  const edit = {owner_layer: 'layer2', object_kind: 'sensor', object_id: 'motion',
    operation: 'add', payload: {sensor_id: 'motion'}};
  const key = changeEditKey(edit);
  instance._edits = [edit];
  instance._changeGroups = [{id: 'first', type: 'object', editKeys: [key]},
    {id: 'second', type: 'goal', editKeys: [key]}];
  await instance._discardChangeGroup(instance._changeGroups[0]);
  assert.deepEqual(instance._edits, [edit]);
  assert.deepEqual(instance._changeGroups.map(group => group.id), ['second']);
});

test('FIX-DISCARD: validation failure discards unshared edits and shows the notice', async () => {
  const instance = panel();
  instance._address = {section: 'changes'};
  instance._baseGeneration = 'g1';
  instance.requestUpdate = () => {};
  instance._previewChanges = async () => {};
  const unshared = {owner_layer: 'layer2', object_kind: 'sensor', object_id: 'private',
    operation: 'add', payload: {sensor_id: 'private'}};
  const shared = {owner_layer: 'layer2', object_kind: 'sensor', object_id: 'shared',
    operation: 'add', payload: {sensor_id: 'shared'}};
  const unsharedKey = changeEditKey(unshared);
  const sharedKey = changeEditKey(shared);
  const first = {id: 'first', type: 'object', editKeys: [unsharedKey, sharedKey]};
  instance._edits = [unshared, shared];
  instance._changeGroups = [first, {id: 'second', type: 'goal', editKeys: [sharedKey]}];
  instance.hass.callWS = async () => { throw new Error('unavailable'); };

  await instance._discardChangeGroup(first);

  assert.deepEqual(instance._edits, [shared]);
  assert.deepEqual(instance._changeGroups.map(group => group.id), ['second']);
  assert.equal(instance._validationUnavailable, true);
  assert.match(markup(instance._renderChangeSetPage()), new RegExp(en.validation_unavailable));
  instance._edits = [];
  assert.match(markup(instance._renderChangeSetPage()), new RegExp(en.validation_unavailable));
});

test('FIX-DISCARD: successful validation clears the unavailable notice', async () => {
  const instance = panel();
  instance._address = {section: 'devices'};
  instance._baseGeneration = 'g1';
  instance.requestUpdate = () => {};
  instance._validationUnavailable = true;
  const edit = {owner_layer: 'layer2', object_kind: 'sensor', object_id: 'private',
    operation: 'add', payload: {sensor_id: 'private'}};
  instance._edits = [edit];
  instance._changeGroups = [{id: 'first', type: 'object', editKeys: [changeEditKey(edit)]}];
  instance.hass.callWS = async () => ({errors: []});

  await instance._discardChangeGroup(instance._changeGroups[0]);

  assert.equal(instance._validationUnavailable, false);
});

test('CA4-245/S42: reopening an added goal asks before replacing another open goal', async () => {
  const instance = panel();
  const open = {...goalDraftPanel()._draft, changeGroupId: 'open'};
  const added = {...goalDraftPanel()._draft, changeGroupId: 'added'};
  const edit = {owner_layer: 'layer5', object_kind: 'reaction', object_id: 'added',
    operation: 'add', payload: {reaction_id: 'added', display_name: 'Added goal'}};
  instance._openGoalDraft = open;
  instance._draft = open;
  instance._changeGroups = [{id: 'added', type: 'goal', addedToChanges: true,
    draft: added, editKeys: [changeEditKey(edit)]}];
  instance._edits = [edit];
  instance._navigate = () => {};
  instance._setGoalAddress = () => {};
  instance._goalStepTokens = () => ['goal', 'review'];
  await instance._reopenChangeGroup(instance._changeGroups[0]);
  assert.equal(instance._openGoalDraft, open);
  assert.match(markup(instance._renderGoalPrompt()), /Reopen the current goal draft or discard it/);
  assert.match(markup(instance._renderChangeSetPage()), /Reopen the current goal draft or discard it/);
  instance._changeGroups.push({id: 'open', type: 'goal', editKeys: []});
  await instance._confirmGoalPrompt();
  assert.equal(instance._openGoalDraft.changeGroupId, 'added');
  assert.equal(instance._goalStep, 1);
});

test('CA4-245/S43: Adoptions form one group and discard drops its revalidations', async () => {
  const instance = panel();
  instance._address = {section: 'changes'};
  instance._baseGeneration = 'g1';
  instance._previewChanges = async () => {};
  instance.requestUpdate = () => {};
  const edit = {owner_layer: 'layer5', object_kind: 'reaction', object_id: 'r1',
    operation: 'replace', payload: {reaction_id: 'r1', display_name: 'First reaction'}};
  instance._edits = [edit];
  instance._changeGroups = [{id: 'adoptions', type: 'adoptions',
    editKeys: [changeEditKey(edit)]}];
  instance.hass.callWS = async () => ({errors: []});
  await instance._discardChangeGroup(instance._changeGroups[0]);
  assert.deepEqual(instance._edits, []);
});

test('CA4-245/S44: a multi-object suggestion group offers Reopen for each row', () => {
  const instance = panel();
  const edits = ['a', 'b'].map(id => ({owner_layer: 'layer2', object_kind: 'actuator',
    object_id: id, operation: 'add', payload: {actuator_id: id, display_name: id}}));
  instance._edits = edits;
  instance._changeGroups = [{id: 'batch', type: 'batch', section: 'devices',
    editKeys: edits.map(changeEditKey), rowEdits: edits.map(changeEditKey)}];
  instance._preview = {changes: [], impact: {entries: []}, errors: []};
  const view = markup(instance._renderChangeSetPage());
  assert.equal((view.match(/>Reopen<\/ha-button>/g) || []).length, 2);
  assert.match(view, />Discard<\/ha-button>/);
});

test('CA4-245/S45: Reaction group reopens its group page and remove reopens its object page', async () => {
  const instance = panel();
  instance._navigate = section => { instance._address = {section}; };
  instance._items.reaction = [{object_id: 'r1', object_kind: 'reaction',
    definition: {display_name: 'First reaction'}}];
  const group = {id: 'reaction-group', type: 'reaction_group', groupKey: 'kitchen lights',
    objectKind: 'reaction', objectId: 'r1', editKeys: []};
  await instance._reopenChangeGroup(group);
  assert.equal(instance._groupPageKey, 'kitchen lights');
  instance._edits = [{owner_layer: 'layer5', object_kind: 'reaction', object_id: 'r1',
    operation: 'remove', payload: {reaction_id: 'r1'}}];
  await instance._reopenChangeGroup({id: 'remove', type: 'remove', section: 'automations',
    objectKind: 'reaction', objectId: 'r1', editKeys: [changeEditKey(instance._edits[0])]});
  assert.equal(instance._draft, null);
  assert.equal(instance._selected.object_id, 'r1');
});

test('CA4-245/S47: rebase conflicts show leaf values and no JSON or ids', () => {
  const instance = panel();
  const edit = {owner_layer: 'layer2', object_kind: 'room', object_id: 'opaque-room',
    operation: 'replace', payload: {room_id: 'opaque-room', display_name: 'Kitchen'}};
  instance._edits = [edit];
  instance._changeGroups = [{id: 'object', type: 'object', editKeys: [changeEditKey(edit)]}];
  instance._conflicts = [{edit, current: {definition: {room_id: 'opaque-room',
    display_name: 'Pantry'}}}];
  instance._preview = {changes: [], impact: {entries: []}, errors: []};
  const view = markup(instance._renderChangeSetPage());
  assert.match(view, /Name: Current: Pantry\s*·\s*Edit: Kitchen/);
  assert.doesNotMatch(view, /opaque-room|\{"/);
  instance._formSchemas.guard_profile = {fields: [{field_path: '/room_ids', widget: 'list',
    item_fields: [{field_path: '', widget: 'choice', reference: 'room'}]}]};
  assert.equal(instance._changeFieldLabel('/room_ids/0'), 'Room IDs');
  assert.equal(instance._changeValue('guard_profile', '/room_ids', ['kitchen']), 'Kitchen');
});
