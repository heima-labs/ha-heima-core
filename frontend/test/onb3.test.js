import assert from 'node:assert/strict';
import test from 'node:test';
import {suggestionGroups} from '../src/suggestions.js';
import {parseAddress} from '../src/addresses.js';

globalThis.HTMLElement = class {};
globalThis.window = {location: {href: 'http://localhost/heima/automations'},
  history: {pushState: () => {}}};
globalThis.customElements = {define: (_name, component) => { globalThis.HeimaPanel = component; }};
await import('../src/panel.js');

function markup(value) {
  if (Array.isArray(value)) return value.map(markup).join('');
  if (value?.strings && value?.values) return value.strings.map((part, i) =>
    part + markup(value.values[i])).join('');
  return typeof value === 'string' || typeof value === 'number' ? String(value) : '';
}

function templateValues(value, prefix) {
  if (Array.isArray(value)) return value.flatMap(item => templateValues(item, prefix));
  if (!value?.strings || !value?.values) return [];
  return value.values.flatMap((item, i) => [
    ...(value.strings[i].includes(prefix) ? [item] : []), ...templateValues(item, prefix)]);
}

function panel(section = 'devices') {
  const instance = Object.create(globalThis.HeimaPanel.prototype);
  instance.hass = {locale: {language: 'en'}, callWS: async () => ({errors: []})};
  instance._session = {roles: ['administrator']};
  instance._address = {section};
  instance._items = {room: [{object_id: 'cucina', definition: {}}]};
  instance._edits = [];
  instance._suggestions = [];
  instance._suggestionSelection = [];
  instance._goalsByRoom = {};
  instance._draftNeeds = [];
  instance._formSchemas = {sensor: {fields: []}, actuator: {fields: []}};
  instance._baseGeneration = 'g';
  instance._needSerial = 0;
  instance._validateSerial = 0;
  instance._goalsSerial = 0;
  instance._revealDraft = () => {};
  instance.requestUpdate = () => {};
  return instance;
}

function suggestion(id, source = 'actuator_entity', roomId = 'cucina') {
  const sensor = source !== 'actuator_entity';
  return {key: {source, source_id: id}, object_kind: sensor ? 'sensor' : 'actuator',
    room_id: roomId, grouping_key: sensor ? null : 'cucina:ha_light_v1',
    template_id: sensor ? 'layer2.environmental.temperature' : 'layer2.channel.ha_light_v1',
    suggested_location: roomId ? {scope: 'room', room_id: roomId} : null,
    definition: sensor ? {sensor_id: id, fact_type: 'room_signal.temperature.example',
      where: {scope: 'casa'}, binding: {entity_id: id}}
      : {actuator_id: id, entity_id: id, where: {scope: 'room', room_id: roomId},
        channels: [{channel_kind: 'light', actuation_adapter_id: 'ha_light_v1'}]}};
}

test('CA4-229/S1: Room devices start closed with count five', () => {
  const instance = panel();
  instance._suggestions = Array.from({length: 5}, (_, i) => suggestion(`light.${i}`));
  const view = markup(instance._renderSuggestions('devices'));
  assert.match(view, /<ha-expansion-panel><summary>Other devices in this room \(5\)/);
  assert.equal((view.match(/class="suggestion"/g) || []).length, 5);
});

test('CA4-229/S1: pending goal needs open two cards and leave three closed', () => {
  const instance = panel();
  instance._suggestions = Array.from({length: 5}, (_, i) => suggestion(`light.${i}`));
  instance._edits = [{object_kind: 'reaction', operation: 'add', object_id: 'routine',
    payload: {subject: {scope: 'room', room_id: 'cucina'}}}];
  instance._goalsByRoom = {cucina: {staged_reactions: [{reaction_id: 'routine', needs: [{
    suggestion_keys: instance._suggestions.slice(0, 2).map(item => item.key)}]}]}};
  const view = markup(instance._renderSuggestions('devices'));
  assert.match(view, /Other devices in this room \(3\)/);
  assert.equal(view.indexOf('light.0') < view.indexOf('<ha-expansion-panel>'), true);
});

test('CA4-229/S9: empty goal list leaves temperature under other devices', () => {
  const instance = panel('automations');
  instance._goalsByRoom = {cucina: {goals: []}};
  assert.doesNotMatch(markup(instance._renderGoals()), /reaction_descriptor/);
  instance._suggestions = [suggestion('sensor.temperature', 'discovery_entity')];
  assert.match(markup(instance._renderSuggestions('devices')), /Other devices in this room \(1\)/);
});

test('CA4-229/S12: sibling has no checkbox and appears on registered device', () => {
  const item = {...suggestion('sensor.sibling', 'device_sibling'), device_id: 'device-1'};
  const groups = suggestionGroups([item], 'devices', new Set(['device-1']));
  assert.deepEqual(groups.map(group => group.key), ['room:cucina', 'device:device-1']);
  const instance = panel();
  instance._suggestions = [item];
  assert.doesNotMatch(markup(instance._renderSuggestions('devices')), /aria-label=Select suggestion/);
});

test('CA4-229/S13: Room Dismiss all targets only other cards inside details', async () => {
  const instance = panel();
  const [open, first, second] = ['light.open', 'light.one', 'light.two'].map(id => suggestion(id));
  instance._suggestions = [open, first, second];
  instance._edits = [{object_kind: 'reaction', operation: 'add', object_id: 'routine',
    payload: {subject: {scope: 'room', room_id: 'cucina'}}}];
  instance._goalsByRoom = {cucina: {staged_reactions: [{reaction_id: 'routine', needs: [{
    suggestion_keys: [open.key]}]}]}};
  const calls = [];
  instance.hass.callWS = async request => { calls.push(request); return {}; };
  let reloads = 0;
  instance._loadObjects = async () => { reloads += 1; };
  const view = instance._renderSuggestions('devices');
  assert.match(markup(view), /<ha-expansion-panel>[\s\S]*Dismiss all[\s\S]*<\/ha-expansion-panel>/);
  const [dismissAll] = templateValues(view, '@click=').filter(value =>
    typeof value === 'function' && value.toString().includes('_dismissAllSuggestions'));
  assert.ok(dismissAll);
  await dismissAll();
  assert.deepEqual(calls.map(call => call.key.source_id), ['light.one', 'light.two']);
  assert.equal(new Set(calls.map(call => call.operation_id)).size, 2);
  assert.equal(reloads, 1);
  const device = {...suggestion('sensor.sibling', 'device_sibling'), device_id: 'device-1'};
  assert.doesNotMatch(markup(instance._renderDeviceSuggestionGroup(
    {key: 'device:device-1', items: [device]})), /Dismiss all/);
});

test('CA4-229/S15: no-room sensor has no batch checkbox or open card', () => {
  const instance = panel();
  instance._suggestions = [suggestion('sensor.outdoor', 'discovery_entity', null),
    suggestion('sensor.other', 'discovery_entity', 'none')];
  const view = markup(instance._renderSuggestions('devices'));
  assert.match(view, /No room/);
  assert.deepEqual(suggestionGroups(instance._suggestions, 'devices').map(group => group.key),
    ['room:none', 'no-room']);
  assert.equal((view.match(/aria-label=Select suggestion/g) || []).length, 1);
});

test('CA4-245/S50: topology is next and offers its primary Opening form', async () => {
  const instance = panel('house');
  const objects = {room: [{object_id: 'cucina'}], opening: [], sensor: [], actuator: [],
    fusion_rule: [], person: [], reaction: []};
  instance.hass.callWS = async request => ({objects: objects[request.object_kind]});
  instance._setupActive = true;
  instance._navigate = section => { instance._address.section = section; };
  await instance._loadSetupProgress();
  assert.equal(instance._setupStep, 'topology');
  assert.equal(instance._address.section, 'house');
  instance._items.opening = [];
  instance._dataError = false;
  instance._setupActive = true;
  const view = markup(instance._renderAdmin('house'));
  assert.doesNotMatch(view, /Add Room/);
  const openingIndex = view.indexOf('Add Opening');
  const openingButton = view.slice(view.lastIndexOf('<ha-button', openingIndex),
    view.indexOf('</ha-button>', openingIndex));
  assert.match(openingButton, /class=primary/);
});

test('CA4-245/S51: Skip and Continue advance only for this visit', async () => {
  const instance = panel('automations');
  const objects = {room: [{object_id: 'cucina'}], opening: [{object_id: 'porta'}],
    sensor: [], actuator: [],
    fusion_rule: [], person: [], reaction: []};
  instance.hass.callWS = async request => ({objects: objects[request.object_kind]});
  instance._setupActive = true;
  instance._goalsSkipped = false;
  instance._navigate = section => { instance._address.section = section; };
  await instance._loadSetupProgress();
  assert.equal(instance._setupStep, 'goals');
  await instance._skipGoals();
  assert.equal(instance._setupStep, 'devices');
  assert.equal(instance._goalsSkipped, true);
  assert.equal(instance._address.section, 'devices');
  instance._goalsSkipped = false;
  await instance._loadSetupProgress();
  assert.equal(instance._setupStep, 'goals');
  instance._goalsSkipped = true;
  instance._setupActive = true;
  await instance._loadSetupProgress();
  assert.equal(instance._setupStep, 'devices');
  instance._address.section = 'devices';
  instance._items.sensor = [];
  instance._items.actuator = [];
  instance._items.fusion_rule = [];
  instance._loadingData = false;
  instance._dataError = false;
  const devicesView = markup(instance._renderAdmin('devices'));
  assert.match(devicesView, />Continue</);
  await instance._continueDevices();
  assert.equal(instance._setupStep, 'people');
  assert.equal(instance._devicesContinued, true);
  instance._devicesContinued = false;
  await instance._loadSetupProgress();
  assert.equal(instance._setupStep, 'devices');
  const withSensor = panel('automations');
  objects.sensor = [{object_id: 'temperature'}];
  withSensor.hass.callWS = async request => ({objects: objects[request.object_kind]});
  withSensor._goalsSkipped = false;
  withSensor._setupActive = true;
  withSensor._navigate = section => { withSensor._address.section = section; };
  await withSensor._loadSetupProgress();
  assert.equal(withSensor._setupStep, 'goals');
  await withSensor._skipGoals();
  assert.equal(withSensor._setupStep, 'people');
  assert.equal(withSensor._address.section, 'people');
});

test('CA4-245/S52-S53: applied devices advance to People and a Recipient is optional', async () => {
  const instance = panel('people');
  const objects = {room: [{object_id: 'cucina'}], opening: [{object_id: 'porta'}],
    reaction: [{object_id: 'reaction'}], sensor: [{object_id: 'temperature'}],
    actuator: [{object_id: 'light'}], fusion_rule: [], person: [], recipient: []};
  instance.hass.callWS = async request => ({objects: objects[request.object_kind]});
  instance._setupActive = true;
  instance._navigate = section => { instance._address.section = section; };
  await instance._loadSetupProgress();
  assert.equal(instance._setupStep, 'people');
  objects.person = [{object_id: 'person'}];
  await instance._loadSetupProgress();
  assert.equal(instance._setupStep, null);
  instance._items.person = [{object_id: 'person', definition: {}}];
  instance._items.recipient = [];
  instance._baseGeneration = 'g';
  instance._dataError = false;
  assert.doesNotMatch(markup(instance._renderAdmin('people')), /Add Recipient/);
});

test('CA4-245/S53: Recipient entry is limited to the active first-start People step', async () => {
  const loadPeople = async (setupActive, setupStep) => {
    const instance = panel('people');
    instance._setupActive = setupActive;
    instance._setupStep = setupStep;
    const calls = [];
    instance.hass.callWS = async request => {
      calls.push(request);
      if (request.type === 'heima/v3/objects/list') return {composed_generation_id: 'g', objects:
        request.object_kind === 'recipient'
          ? [{object_id: 'recipient-row', definition: {recipient_id: 'recipient-row'}}] : []};
      if (request.type === 'heima/v3/forms/schema') return {object_kind: request.object_kind, fields: []};
      if (request.type === 'heima/v3/suggestions/list')
        return {composed_generation_id: 'g', suggestions: []};
      if (request.type === 'person/list') return {storage: [], config: []};
      return [];
    };
    await instance._loadObjects();
    return {instance, calls};
  };

  const active = await loadPeople(true, 'people');
  assert.ok(active.calls.some(call => call.type === 'heima/v3/forms/schema' &&
    call.object_kind === 'recipient'));
  assert.match(markup(active.instance._renderAdmin('people')), /Add Recipient/);

  for (const [setupActive, setupStep] of [[false, 'people'], [true, 'goals']]) {
    const inactive = await loadPeople(setupActive, setupStep);
    assert.ok(!inactive.calls.some(call => call.type === 'heima/v3/forms/schema' &&
      call.object_kind === 'recipient'));
    inactive.instance._items.recipient = [{object_id: 'recipient-row',
      definition: {recipient_id: 'recipient-row'}}];
    const view = markup(inactive.instance._renderAdmin('people'));
    assert.doesNotMatch(view, /Add Recipient/);
    assert.doesNotMatch(view, /recipient-row/);
  }
});

test('CA4-245/S54: recreated panel derives topology from applied objects', async () => {
  const instance = panel('house');
  instance._edits = [{object_kind: 'opening', object_id: 'pending', operation: 'add', payload: {}}];
  instance.hass.callWS = async request => ({objects: request.object_kind === 'room'
    ? [{object_id: 'cucina'}] : []});
  await instance._loadSetupProgress();
  assert.equal(instance._setupStep, 'topology');
});

test('Opening effective names match en and it staging labels', () => {
  const instance = panel('house');
  instance._haAreas = [{area_id: 'kitchen', name: 'Kitchen'}, {area_id: 'cucina', name: 'Cucina'}];
  instance._items.room = [{object_id: 'room-en', definition: {display_name: 'The Kitchen'}},
    {object_id: 'room-it', definition: {ha_area_id: 'cucina'}}];
  const opening = (type, orientation, room_id, display_name) => ({type, orientation, room_id,
    display_name});
  assert.equal(instance._objectName('opening', opening('door', null, 'room-en'), 'id'),
    'Door · The Kitchen');
  assert.equal(instance._objectName('opening', opening('door', 'north', 'room-en'), 'id'),
    'North door · The Kitchen');
  instance.hass.locale.language = 'it';
  assert.equal(instance._objectName('opening', opening('door', null, 'room-it'), 'id'),
    'Porta · Cucina');
  assert.equal(instance._objectName('opening', opening('door_window', 'west', 'room-it'), 'id'),
    'Portafinestra ovest · Cucina');
  instance.hass.locale.language = 'en';
  instance._items.room = [{object_id: 'room-live', definition: {ha_area_id: 'kitchen'}}];
  assert.equal(instance._objectName('opening', opening('passage', 'east', 'room-live'), 'id'),
    'East passage · Kitchen');
});

test('CA4-229/S1: staged goal need shows disabled staged button', () => {
  const instance = panel('automations');
  const item = suggestion('light.one');
  instance._draft = {kind: 'reaction', goalLabel: 'Light in Kitchen',
    payload: {subject: {scope: 'room', room_id: 'cucina'}}};
  instance._draftNeeds = [{suggestion_keys: [item.key]}];
  instance._suggestions = [item];
  instance._edits = [{object_kind: 'actuator', object_id: item.definition.actuator_id,
    payload: item.definition}];
  const view = instance._renderGoalNeedCards();
  assert.ok(markup(view).includes(instance._t('suggestion_staged')));
  assert.deepEqual(templateValues(view, '?disabled='), [true]);
});

function resolvedRoomGoal(profileId = 'cucina_guards') {
  const subject = {scope: 'room', room_id: 'cucina', zone_id: null, room_ids: null};
  return {reaction_descriptor_id: 'routine.actuation_bundle', version: '1',
    preset_id: 'room_entry_light', required_guard_bindings: [], preset_guard_bindings: [],
    configuration: {reaction_id: 'cucina_routine_actuation_bundle',
      reaction_descriptor_id: 'routine.actuation_bundle', reaction_descriptor_version: '1',
      subject, canonical_descriptor_configuration: {
        trigger: {kind: 'state_transition', fact_type: 'occupancy', where: subject,
          from_value: 'absent', to_value: 'present'}, bundle: [],
        canonical_envelope: {}, guard_profile_id: profileId,
        timing_path_id: null, maximum_delay_seconds: null}}};
}

test('CA4-229/S1: goal choice sets Room subject before the second needs query', async () => {
  const instance = panel('automations');
  instance._descriptors = [{reaction_descriptor_id: 'routine.actuation_bundle', version: '1',
    label_key: 'reaction_descriptor.routine.actuation_bundle.label',
    permitted_direct_envelope: {}, legal_action_intents: ['light_state']}];
  const calls = [];
  instance.hass.callWS = async request => { calls.push(request); return {errors: [], goals: [],
    staged_reactions: []}; };
  instance._chooseGoal('cucina', resolvedRoomGoal());
  await new Promise(resolve => setImmediate(resolve));
  const location = {scope: 'room', room_id: 'cucina', zone_id: null, room_ids: null};
  assert.deepEqual(instance._draft.payload.subject, location);
  assert.deepEqual(instance._draft.payload.canonical_descriptor_configuration.trigger.where, location);
  assert.ok(calls.some(request => request.type === 'heima/v3/goals/list' && request.room_id === 'cucina'));
  assert.ok(!calls.some(request => request.type === 'heima/v3/goals/list' && !request.room_id));
});

for (const [scenario, profiles, expectedId, added] of [
  ['S5', [], 'cucina_guards', true],
  ['S6', ['custom'], 'custom', false],
  ['S7', ['cucina_guards', 'other'], 'cucina_guards_2', true],
]) test(`CA4-239/${scenario}: goal chooses or adds Room guard profile`, () => {
  const bindings = [{capability: {capability_id: 'occupancy', version: '1'},
    canonical_binding: {fact_type: 'occupancy', where: {scope: 'casa', room_id: null,
      zone_id: null, room_ids: null}}}];
  const instance = panel('automations');
  instance._descriptors = [{reaction_descriptor_id: 'routine.actuation_bundle', version: '1',
    permitted_direct_envelope: {}, legal_action_intents: ['light_state']}];
  instance._items.guard_profile = profiles.map(id => ({object_id: id,
    definition: {guard_profile_id: id, subject: {scope: 'room', room_id: 'cucina'}, bindings: []}}));
  instance._chooseGoal('cucina', {...resolvedRoomGoal(expectedId), required_guard_bindings: bindings});
  assert.equal(instance._draft.payload.canonical_descriptor_configuration.guard_profile_id, expectedId);
  const edits = instance._edits.filter(edit => edit.object_kind === 'guard_profile');
  assert.equal(edits.length, added ? 1 : 0);
  if (added) assert.deepEqual(edits[0].payload, {guard_profile_id: expectedId,
    subject: {scope: 'room', room_id: 'cucina', zone_id: null, room_ids: null}, bindings});
});

test('CA4-239/S6: pending add supplies the only Room guard profile', () => {
  const instance = panel('automations');
  instance._descriptors = [{reaction_descriptor_id: 'routine.actuation_bundle', version: '1',
    permitted_direct_envelope: {}, legal_action_intents: ['light_state']}];
  instance._edits = [{owner_layer: 'layer5', object_kind: 'guard_profile',
    object_id: 'pending', operation: 'add', payload: {guard_profile_id: 'pending',
      subject: {scope: 'room', room_id: 'cucina'}, bindings: []}}];
  instance._chooseGoal('cucina', resolvedRoomGoal('pending'));
  assert.equal(instance._draft.payload.canonical_descriptor_configuration.guard_profile_id, 'pending');
  assert.equal(instance._edits.length, 1);
});

test('CA4-229/S1: Sensor need card takes the Reaction Room', () => {
  const instance = panel('automations');
  const consumer = {kind: 'reaction', payload: {subject: {scope: 'room', room_id: 'cucina'}}};
  instance._draft = consumer;
  instance._chooseGoalNeedSuggestion(suggestion('sensor.temperature', 'discovery_entity'));
  assert.equal(instance._draft.payload.where.room_id, 'cucina');
  assert.equal(instance._deviceFlow.consumer, consumer);
  instance._finishDeviceFlow(instance._draft.payload);
  assert.deepEqual(instance._draft, consumer);
});

test('CA4-229/S1: Actuator need card fills the matching bundle member', () => {
  const instance = panel('automations');
  const consumer = {kind: 'reaction', payload: {subject: {scope: 'room', room_id: 'cucina'},
    canonical_descriptor_configuration: {bundle: [{action_intent: 'light_state',
      actuator_id: '', controlled_channel: ''}]}}, descriptor: {member_channel_pairs: {
      light_state: [{channel_kind: 'light', actuation_adapter_id: 'ha_light_v1'}]}}};
  instance._draft = consumer;
  instance._chooseGoalNeedSuggestion(suggestion('light.one'));
  instance._finishDeviceFlow({...instance._draft.payload, actuator_id: 'light.one',
    channels: [{controlled_channel: 'on_off', channel_kind: 'light',
      actuation_adapter_id: 'ha_light_v1'}]});
  assert.deepEqual(instance._draft.payload.canonical_descriptor_configuration.bundle[0],
    {action_intent: 'light_state', actuator_id: 'light.one', controlled_channel: 'on_off'});
});

test('CA4-229/S1: goal card chooses the first matching intent and adds a missing member', () => {
  const instance = panel('automations');
  const descriptor = {legal_action_intents: ['heat', 'shade'], member_channel_pairs: {
    heat: [{channel_kind: 'climate', actuation_adapter_id: 'ha_climate_v1'}],
    shade: [{channel_kind: 'cover', actuation_adapter_id: 'ha_cover_v1'}]}};
  const actuator = {actuator_id: 'cover.one', channels: [{controlled_channel: 'position',
    channel_kind: 'cover', actuation_adapter_id: 'ha_cover_v1'}]};
  const consumer = {kind: 'reaction', descriptor, payload: {subject: {scope: 'room', room_id: 'cucina'},
    canonical_descriptor_configuration: {bundle: [{action_intent: 'heat', actuator_id: 'heater',
      controlled_channel: 'temperature', parameters: {target: 20}}]}}};
  instance._draft = consumer;
  instance._chooseGoalNeedSuggestion(suggestion('cover.one'));
  instance._finishDeviceFlow(actuator);
  assert.deepEqual(instance._draft.payload.canonical_descriptor_configuration.bundle, [
    consumer.payload.canonical_descriptor_configuration.bundle[0],
    {action_intent: 'shade', actuator_id: 'cover.one', controlled_channel: 'position', parameters: {}},
  ]);
});

test('CA4-240/S2/S3/S4/S5/S7: health route and sentences use codes with fallback', () => {
  const instance = panel('system');
  instance._address = parseAddress('/heima/system/health');
  instance._health = {state: 'degraded', runtime_error_causes: [],
    degradation_codes: ['clock_discontinuity', 'future_code']};
  assert.deepEqual(instance._healthSentences(),
    ['The runtime clock has a discontinuity.', 'future_code']);
  const page = markup(instance._renderHealth());
  assert.match(page, /The runtime clock has a discontinuity/);
  assert.match(page, /future_code/);
  assert.equal(instance._address.type, 'health');
  instance._health = {state: 'error', runtime_error_causes: ['no_active_manifest'],
    degradation_codes: []};
  assert.match(markup(instance._renderHealth()), /No active configuration is available/);
});

test('CA4-240/S1: healthy page has no cause sentence', () => {
  const instance = panel('system');
  instance._health = {state: 'ok', runtime_error_causes: [], degradation_codes: []};
  assert.match(markup(instance._renderHealth()), /Healthy/);
  assert.deepEqual(instance._healthSentences(), []);
});

test('CA4-240/S2/S3/S4: administrator banner links to Health and names every cause', () => {
  const instance = panel('system');
  instance._reachable = true;
  instance._session = {roles: ['administrator'], composed_generation_id: 'g'};
  instance.hass.entities = {health: {platform: 'heima', translation_key: 'health',
    entity_id: 'sensor.heima_health'}};
  instance.hass.states = {'sensor.heima_health': {state: 'degraded'}};
  instance._health = {state: 'degraded', runtime_error_causes: [],
    degradation_codes: ['clock_discontinuity', 'probe_stale']};
  let view = markup(instance.render());
  assert.match(view, /href="\/heima\/system\/health"/);
  assert.match(view, /The runtime clock has a discontinuity/);
  assert.match(view, /The resource health probe is stale/);
  instance.hass.states['sensor.heima_health'].state = 'error';
  instance._health = {state: 'error', runtime_error_causes: ['no_active_manifest'],
    degradation_codes: []};
  view = markup(instance.render());
  assert.match(view, /No active configuration is available/);
});

test('CA4-240/S6: public error banner has no cause or Health link', () => {
  const instance = panel('system');
  instance._reachable = true;
  instance._session = {roles: ['resident'], composed_generation_id: 'g'};
  instance.hass.entities = {health: {platform: 'heima', translation_key: 'health',
    entity_id: 'sensor.heima_health'}};
  instance.hass.states = {'sensor.heima_health': {state: 'error'}};
  instance._health = {state: 'error', runtime_error_causes: ['no_active_manifest'],
    degradation_codes: []};
  const view = markup(instance.render());
  assert.match(view, /Heima has a problem and may not act as expected/);
  assert.doesNotMatch(view, /No active configuration is available/);
  assert.doesNotMatch(view, /href="\/heima\/system\/health"/);
});
