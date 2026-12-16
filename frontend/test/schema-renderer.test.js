import test from 'node:test';
import assert from 'node:assert/strict';
import {openingSecurityBinding} from '../src/forms.js';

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

function pickerFilter(rendered, property) {
  const picker = templates(rendered).find(item => item.strings.join('').includes('<ha-entity-picker'));
  const index = picker.strings.findIndex(part => part.includes(`.${property}=`));
  return picker.values[index];
}

function selectedOption(rendered, value) {
  return templates(rendered).some(item => {
    const option = item.strings.findIndex(part => part.includes('<option value='));
    const selected = item.strings.findIndex(part => part.includes('?selected='));
    return option >= 0 && selected >= 0 && item.values[option] === value &&
      item.values[selected] === true;
  });
}

function visibleLabelCount(rendered, label) {
  return templates(rendered).reduce((count, item) => count + item.values.filter((value, index) =>
    value === label && /<(?:legend|label)>$/.test(item.strings[index])).length, 0);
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
  panel._formSchemas = {};
  return panel;
}

test('CA4-246/S12: opening security follows pending alarm add and remove', () => {
  const definition = {fact_type: 'security.alarm_mode', where: {scope: 'casa', room_id: null}};
  const active = {sensor: [{object_id: 'alarm', definition}]};
  const add = [{object_kind: 'sensor', object_id: 'alarm', operation: 'add', payload: definition}];
  const remove = [{object_kind: 'sensor', object_id: 'alarm', operation: 'remove'}];
  assert.equal(openingSecurityBinding({}, []).alarm_mode, null);
  assert.deepEqual(openingSecurityBinding({}, add).alarm_mode,
    {fact_type: 'security.alarm_mode', where: {scope: 'casa', room_id: null, zone_id: null, room_ids: null}});
  assert.equal(openingSecurityBinding(active, remove).alarm_mode, null);
  const panel = panelWith({});
  panel._draft = {conditionsProfile: {bindings: []}, guardCapabilities: {required: []}};
  panel._items = active;
  panel._edits = remove;
  panel._conditionVariants = () => [{variant: 'opening_security', default: {
    capability: {capability_id: 'opening_security', version: '1'}, canonical_binding: {}}}];
  panel._setConditionProfile = profile => { panel._draft.conditionsProfile = profile; };
  panel._toggleGoalCondition('opening_security', true);
  assert.equal(panel._draft.conditionsProfile.bindings[0].canonical_binding.alarm_mode, null);
  panel._edits = add;
  const inserted = panel._variantDefault('/bindings/1', panel._conditionVariants()[0]);
  assert.equal(inserted.canonical_binding.alarm_mode.fact_type, 'security.alarm_mode');
});

test('CA4-239/S2: un-authored defaults edit stages as add', () => {
  const panel = panelWith({});
  panel._selected = {object_kind: 'actuator_defaults', object_id: 'actuator_defaults',
    definition: {hold_duration: {seconds: 1800}}, authored: false};
  panel._formSchemas.actuator_defaults = {object_kind: 'actuator_defaults', fields: []};
  panel._revealDraft = () => {};
  panel._editSelected();
  assert.equal(panel._draft.current, null);
  assert.deepEqual(panel._draft.payload, {hold_duration: {seconds: 1800}});
});

function diagnosticsPanel(callWS) {
  const panel = panelWith({});
  panel._diagnosticsWindow = '24h';
  panel._diagnosticsBusy = false;
  panel._diagnosticsError = false;
  panel.hass = {callWS};
  panel._showToast = () => {};
  return panel;
}

test('CA4-115: default download requests 24h diagnostics', async () => {
  const requests = [];
  const panel = diagnosticsPanel(request => {
    requests.push(request);
    return Promise.reject(new Error('offline'));
  });
  await handler(panel._renderDiagnosticsDownload(), '@click')();
  assert.deepEqual(requests, [{type: 'heima/v3/diagnostics', window: '24h'}]);
});

test('CA4-115: selected 7d window reaches diagnostics query', async () => {
  const requests = [];
  const panel = diagnosticsPanel(request => {
    requests.push(request);
    return Promise.reject(new Error('offline'));
  });
  handler(panel._renderDiagnosticsDownload(), '@change')({target: {value: '7d'}});
  await panel._downloadDiagnostics();
  assert.deepEqual(requests, [{type: 'heima/v3/diagnostics', window: '7d'}]);
});

test('CA4-115: download saves compact JSON with window and timestamp filename', async () => {
  const result = {schema: 'heima_diagnostics_v1', generated_at: '2026-12-08T10:20:30+00:00',
    health: {state: 'error'}};
  const panel = diagnosticsPanel(async () => result);
  let blob;
  let revoked;
  let saved;
  const create = URL.createObjectURL;
  const revoke = URL.revokeObjectURL;
  const documentBefore = globalThis.document;
  URL.createObjectURL = value => { blob = value; return 'blob:diagnostics'; };
  URL.revokeObjectURL = value => { revoked = value; };
  globalThis.document = {body: {appendChild: anchor => { saved = anchor; }},
    createElement: tag => {
      assert.equal(tag, 'a');
      return {click() { this.clicked = true; }, remove() { this.removed = true; }};
    }};
  try {
    await panel._downloadDiagnostics();
    assert.equal(await blob.text(), JSON.stringify(result));
    assert.equal(blob.type, 'application/json');
    assert.equal(saved.download, 'heima-diagnostics-24h-2026-12-08T10-20-30+00-00.json');
    assert.equal(saved.href, 'blob:diagnostics');
    assert.equal(saved.clicked, true);
    assert.equal(saved.removed, true);
    assert.equal(revoked, 'blob:diagnostics');
    assert.equal(panel._diagnosticsError, false);
  } finally {
    URL.createObjectURL = create;
    URL.revokeObjectURL = revoke;
    globalThis.document = documentBefore;
  }
});

test('CA4-115: rejected query shows alert and retry after busy clears', async () => {
  let reject;
  const panel = diagnosticsPanel(() => new Promise((_resolve, fail) => { reject = fail; }));
  const pending = panel._downloadDiagnostics();
  assert.equal(panel._diagnosticsBusy, true);
  assert.equal(templates(panel._renderDiagnosticsDownload()).some(item =>
    item.strings.join('').includes('?disabled=') && item.values.includes(true)), true);
  reject(new Error('offline'));
  await pending;
  assert.equal(panel._diagnosticsBusy, false);
  assert.equal(panel._diagnosticsError, true);
  const rendered = panel._renderDiagnosticsDownload();
  const alert = templates(rendered).find(item => item.strings.join('').includes('role="alert"'));
  assert.ok(alert.values.includes('diagnostics_error'));
  assert.ok(handler(alert, '@click'));
});

test('CA4-115: System download remains when Info fails', () => {
  const panel = diagnosticsPanel(() => {});
  panel._session = {roles: ['administrator'], composed_generation_id: 'generation'};
  panel._reachable = true;
  panel._address = {section: 'system'};
  panel._infoError = true;
  panel._renderChanges = () => '';
  panel._renderActionDialog = () => '';
  assert.ok(templates(panel.render()).some(item => item.values.includes('diagnostics_download')));
});

test('CA4-115: non-admin System has no download control', () => {
  const panel = diagnosticsPanel(() => {});
  panel._session = {roles: ['resident'], composed_generation_id: 'generation'};
  panel._reachable = true;
  panel._address = {section: 'system'};
  panel._renderAutomations = () => '';
  panel._renderActionDialog = () => '';
  assert.ok(!templates(panel.render()).some(item => item.values.includes('diagnostics_download')));
});

test('CA4-231/S2: Reaction member renders one paired channel choice', () => {
  const panel = panelWith({subject: {scope: 'room', room_id: 'cucina'},
    canonical_descriptor_configuration: {bundle: [{actuator_id: '', controlled_channel: '',
      action_intent: 'light_state'}]}});
  panel._draft.kind = 'reaction';
  panel._draft.descriptor = {member_channel_pairs: {light_state: [
    {channel_kind: 'light', actuation_adapter_id: 'ha_light_v1'}]}};
  panel._items.actuator = [{object_id: 'lamp', definition: {where: {scope: 'room', room_id: 'cucina'},
    display_name: 'Kitchen lamp', channels: [{channel_kind: 'light',
      actuation_adapter_id: 'ha_light_v1', controlled_channel: 'on_off'}]}}];
  const rendered = panel._renderField('actuator_id', '',
    '/canonical_descriptor_configuration/bundle/0/actuator_id');
  assert.ok(templates(rendered).some(item => item.values.includes('Kitchen lamp')));
  assert.ok(!templates(rendered).some(item => item.values.includes('on_off')));
  assert.equal(panel._renderField('controlled_channel', 'on_off',
    '/canonical_descriptor_configuration/bundle/0/controlled_channel'), '');
});

test('CA4-229/S3: trigger need shows Sensor creation only while unmet', () => {
  const panel = panelWith({subject: {scope: 'room', room_id: 'cucina'}});
  panel._draft.kind = 'reaction';
  panel._draftNeed = {kind: 'generated_producer', met: false};
  assert.ok(templates(panel._renderTriggerNeed()).some(item => item.values.includes('create_from_ha_entity')));
  panel._draftNeed.met = true;
  assert.ok(!templates(panel._renderTriggerNeed()).some(item => item.values.includes('create_from_ha_entity')));
});

test('CA4-229/S3: draft need query includes pending Reaction and ignores stale replies', async () => {
  const panel = panelWith({reaction_id: '', subject: {scope: 'room', room_id: 'cucina'},
    canonical_descriptor_configuration: {trigger: {fact_type: 'occupancy'}}});
  panel._draft.kind = 'reaction';
  panel._baseGeneration = 'generation';
  panel._needSerial = 0;
  const requests = [];
  panel.hass = {callWS: async request => {
    requests.push(request);
    return {goals: [], errors: [], staged_reactions: [{reaction_id: '', needs: [
      {kind: 'generated_producer', met: false}]}]};
  }};
  await panel._loadDraftNeed();
  assert.equal(requests[0].room_id, 'cucina');
  assert.equal(requests[0].change_set.edits[0].object_id, '');
  assert.equal(panel._draftNeed.met, false);
  let release;
  panel.hass.callWS = () => new Promise(resolve => { release = resolve; });
  const pending = panel._loadDraftNeed();
  panel._draft = null;
  release({goals: [], errors: [], staged_reactions: [{reaction_id: '', needs: [
    {kind: 'generated_producer', met: true}]}]});
  await pending;
  await panel._loadDraftNeed();
  assert.equal(panel._draftNeed, null);
});

test('ONB-2b held need stays bound when another Reaction draft opens', async () => {
  const panel = panelWith({reaction_id: 'a', subject: {scope: 'room', room_id: 'studio'}});
  panel._draft.kind = 'reaction';
  panel._baseGeneration = 'generation';
  panel._needSerial = 0;
  panel.hass = {callWS: async () => ({goals: [], errors: [], staged_reactions: [
    {reaction_id: 'a', needs: [{kind: 'generated_producer', met: false}]}]})};
  await panel._loadDraftNeed();
  panel._cancelDraft();
  panel._draft = {kind: 'reaction', payload: {reaction_id: 'b',
    subject: {scope: 'room', room_id: 'cucina'}}};
  assert.equal(panel._renderTriggerNeed(), '');
});

test('ONB-2b current need reply survives draft object replacement', async () => {
  const panel = panelWith({reaction_id: 'a', subject: {scope: 'room', room_id: 'studio'}});
  panel._draft.kind = 'reaction';
  panel._baseGeneration = 'generation';
  panel._needSerial = 0;
  let release;
  panel.hass = {callWS: () => new Promise(resolve => { release = resolve; })};
  const pending = panel._loadDraftNeed();
  panel._draft = {...panel._draft};
  release({goals: [], errors: [], staged_reactions: [{reaction_id: 'a', needs: [
    {kind: 'generated_producer', met: false}]}]});
  await pending;
  assert.equal(panel._draftNeed.met, false);
  panel._draft = {...panel._draft, payload: {...panel._draft.payload,
    subject: {scope: 'room', room_id: 'cucina'}}};
  assert.equal(panel._renderTriggerNeed(), '');
});

test('CA4-229/S4/S8: staged Actuator restores member with matching first channel', () => {
  const payload = {subject: {scope: 'room', room_id: 'cucina'},
    canonical_descriptor_configuration: {bundle: [{actuator_id: '', controlled_channel: 'on_off',
      action_intent: 'light_state'}]}};
  const panel = panelWith(payload);
  panel._draft.kind = 'actuator';
  panel._deviceFlow = {consumer: {kind: 'reaction', payload},
    kind: 'actuator', path: '/canonical_descriptor_configuration/bundle/0',
    pairs: [{channel_kind: 'light', actuation_adapter_id: 'ha_light_v1'}]};
  panel._finishDeviceFlow({actuator_id: 'new', channels: [{channel_kind: 'light',
    actuation_adapter_id: 'ha_light_v1', controlled_channel: 'power'}]});
  assert.deepEqual(panel._draft.payload.canonical_descriptor_configuration.bundle[0],
    {actuator_id: 'new', controlled_channel: 'power', action_intent: 'light_state'});
  panel._deviceFlow = {consumer: panel._draft, kind: 'actuator',
    path: '/canonical_descriptor_configuration/bundle/0', pairs: [
      {channel_kind: 'light', actuation_adapter_id: 'ha_light_v1'}]};
  panel._finishDeviceFlow({actuator_id: 'empty', channels: []});
  assert.equal(panel._draft.payload.canonical_descriptor_configuration.bundle[0].actuator_id, 'new');
});

test('CA4-229/S1: returned goal channel renders as the selected option', () => {
  const panel = panelWith({subject: {scope: 'room', room_id: 'cucina'},
    canonical_descriptor_configuration: {bundle: [{action_intent: 'light_state',
      actuator_id: 'kitchen_light', controlled_channel: 'on_off', parameters: {power: true}}]}});
  panel._draft.kind = 'reaction';
  panel._draft.descriptor = {member_channel_pairs: {light_state: [
    {channel_kind: 'light', actuation_adapter_id: 'ha_light_v1'}]}};
  panel._edits = [{object_kind: 'actuator', object_id: 'kitchen_light', operation: 'add',
    payload: {where: {scope: 'room', room_id: 'cucina'}, channels: [
      {controlled_channel: 'on_off', channel_kind: 'light',
        actuation_adapter_id: 'ha_light_v1'}]}}];
  assert.equal(selectedOption(panel._renderMemberChannel(
    '/canonical_descriptor_configuration/bundle/0/actuator_id'), '0'), true);
});

test('CA4-229/S1: a new goal permits its Reaction ID to be entered', () => {
  const panel = panelWith({reaction_id: ''});
  panel._draft.kind = 'reaction';
  const rendered = panel._renderField('reaction_id', '', '/reaction_id');
  assert.equal(templates(rendered).some(item => item.strings.join('').includes(' readonly>')), false);
  assert.equal(templates(rendered).some(item => item.strings.join('').includes('@input=')), true);
});

test('CA4-229/S3: staged evidence Sensor restores the Reaction draft', () => {
  const payload = {subject: {scope: 'room', room_id: 'cucina'},
    canonical_descriptor_configuration: {trigger: {fact_type: 'occupancy',
      where: {scope: 'room', room_id: 'cucina'}}}};
  const panel = panelWith(payload);
  let refreshed = false;
  panel._validateDraft = () => { refreshed = true; };
  panel._deviceFlow = {consumer: {kind: 'reaction', payload}, kind: 'sensor',
    path: '/canonical_descriptor_configuration/trigger'};
  panel._finishDeviceFlow({sensor_id: 'motion'});
  assert.deepEqual(panel._draft.payload, payload);
  assert.equal(refreshed, true);
});

test('CA4-229/S3: evidence template prefill uses the trigger Room', async () => {
  const consumer = {kind: 'reaction', payload: {subject: {scope: 'room', room_id: 'cucina'}}};
  const panel = panelWith({});
  panel._formSchemas.sensor = {object_kind: 'sensor', fields: [], templates: [
    {template_id: 'layer2.occupancy_evidence', picker: {domains: ['binary_sensor']}}]};
  panel._deviceFlow = {consumer, kind: 'sensor', path: '/canonical_descriptor_configuration/trigger'};
  panel._startDraft('sensor');
  panel._draft.deviceFlow = true;
  panel._deviceFlow = {consumer, kind: 'sensor', path: '/canonical_descriptor_configuration/trigger'};
  panel._chooseTemplate('layer2.occupancy_evidence');
  panel.hass = {callWS: async () => ({object_kind: 'sensor', template_id: 'layer2.occupancy_evidence',
    definition: {sensor_id: 'studio_motion', fact_type: 'occupancy.evidence.motion.studio_motion',
      where: {scope: 'room', room_id: 'studio'}}, required_decisions: ['/where']})};
  await panel._prefillTemplateEntity('binary_sensor.motion');
  assert.equal(panel._draft.payload.where.room_id, 'cucina');
  assert.equal(panel._draft.payload.sensor_id, 'cucina_motion');
  assert.deepEqual(panel._draft.requiredDecisions, []);
});

const devicePath = '/canonical_descriptor_configuration/bundle/0';
const devicePairs = [{channel_kind: 'light', actuation_adapter_id: 'ha_light_v1'}];
function devicePanel() {
  const panel = panelWith({reaction_id: 'reaction', display_name: 'Before',
    subject: {scope: 'room', room_id: 'cucina'},
    canonical_descriptor_configuration: {bundle: [{actuator_id: '', controlled_channel: '',
      action_intent: 'light_state'}]}});
  panel._draft.kind = 'reaction';
  panel._draft.descriptor = {member_channel_pairs: {light_state: devicePairs}};
  panel._formSchemas.actuator = {object_kind: 'actuator', fields: []};
  panel._baseGeneration = 'generation';
  panel._validateSerial = 0;
  panel._needSerial = 0;
  panel.requestUpdate = () => {};
  panel._revealDraft = () => {};
  panel.hass = {callWS: async request => request.type === 'config/entity_registry/list' ? []
    : {errors: []}};
  return panel;
}

test('ONB-2a-fix: device return keeps edits made after offers opened', async () => {
  const panel = devicePanel();
  await panel._startDeviceFlow(devicePath, 'actuator', devicePairs);
  panel._setDraftPayload('/display_name', {...panel._draft.payload, display_name: 'After'});
  panel._chooseDeviceSuggestion({object_kind: 'actuator',
    key: {source: 'actuator_entity', source_id: 'light.new'},
    definition: {actuator_id: 'new', channels: [{channel_kind: 'light',
      actuation_adapter_id: 'ha_light_v1', controlled_channel: 'power'}]}});
  panel._draft.confirmedDecisions = ['/hold_duration'];
  await panel._stageDraft();
  assert.equal(panel._draft.payload.display_name, 'After');
  assert.equal(panel._draft.payload.canonical_descriptor_configuration.bundle[0].actuator_id, 'new');
});

test('ONB-2a-fix: unrelated Actuator draft never returns to Reaction', async () => {
  const panel = devicePanel();
  panel._deviceFlow = {path: devicePath, kind: 'actuator', pairs: devicePairs, showAll: false};
  panel._finishDeviceFlow = () => { throw Error('unrelated device returned'); };
  panel._startDraft('actuator');
  panel._draft.payload = {actuator_id: 'other', channels: []};
  await panel._stageDraft();
  assert.equal(panel._draft, null);
  assert.equal(panel._deviceFlow, null);
});

test('ONB-2a-fix: navigation clears offers', () => {
  const panel = devicePanel();
  panel._deviceFlow = {path: devicePath, kind: 'actuator'};
  globalThis.window.history = {pushState: () => {}};
  panel._navigate('devices');
  assert.equal(panel._deviceFlow, null);
});

test('ONB-2a-fix: standalone Sensor prefill retains its Location', async () => {
  const panel = devicePanel();
  panel._formSchemas.sensor = {object_kind: 'sensor', fields: []};
  panel._deviceFlow = {consumer: panel._draft, kind: 'sensor', path: '/trigger'};
  panel._startDraft('sensor');
  panel._chooseTemplate('layer2.occupancy_evidence');
  panel.hass.callWS = async () => ({definition: {sensor_id: 'studio_motion',
    where: {scope: 'room', room_id: 'studio'}}, required_decisions: ['/where']});
  await panel._prefillTemplateEntity('binary_sensor.motion');
  assert.equal(panel._draft.payload.where.room_id, 'studio');
});

test('ONB-2a-fix: show all matches light and switch rows for a paired member', () => {
  const panel = devicePanel();
  panel._draft.descriptor.member_channel_pairs.light_state.push(
    {channel_kind: 'light', actuation_adapter_id: 'ha_switch_v1'});
  panel._formSchemas.actuator.templates = [
    {template_id: 'layer2.channel.ha_light_v1', picker: {domains: ['light']}},
    {template_id: 'layer2.channel.ha_switch_v1', question: 'switch.question',
      picker: {domains: ['switch']}},
  ];
  panel._deviceFlow = {path: devicePath, kind: 'actuator', showAll: true};
  panel._deviceEntities = [{entity_id: 'light.lamp'}, {entity_id: 'switch.relay'}];
  panel._suggestions = [];
  assert.equal(panel._deviceTemplateFor(panel._deviceEntities[0]).template_id,
    'layer2.channel.ha_light_v1');
  assert.equal(panel._deviceTemplateFor(panel._deviceEntities[1]).template_id,
    'layer2.channel.ha_switch_v1');
  assert.deepEqual(panel._deviceTemplates().map(item => item.template_id),
    ['layer2.channel.ha_switch_v1']);
  const rendered = panel._renderDeviceOffers();
  assert.ok(templates(rendered).some(item => item.values.includes('light.lamp')));
  assert.ok(templates(rendered).some(item => item.values.includes('switch.relay')));
});

test('ONB-2a-fix: Cancel closes offers draft and restores device consumer', () => {
  const panel = devicePanel();
  const consumer = panel._draft;
  panel._deviceFlow = {path: devicePath, kind: 'actuator', pairs: devicePairs, showAll: false};
  panel._validationUnavailable = true;
  panel._validateSerial = 7;
  panel._cancelDraft();
  assert.equal(panel._draft, null);
  assert.equal(panel._deviceFlow, null);
  assert.equal(panel._validationUnavailable, false);
  assert.equal(panel._validateSerial, 8);
  panel._deviceFlow = {consumer, path: devicePath, kind: 'actuator', pairs: devicePairs};
  panel._draft = {kind: 'actuator', deviceFlow: true, payload: {actuator_id: 'new'}};
  panel._cancelDraft();
  assert.equal(panel._draft, consumer);
  assert.equal(panel._deviceFlow, null);
});

test('ONB-2a-fix: draft need stays visible until current reply', async () => {
  const panel = devicePanel();
  const oldNeed = {kind: 'generated_producer', met: false};
  panel._draftNeed = oldNeed;
  panel._draftNeedBinding = {reaction_id: panel._draft.payload.reaction_id,
    room_id: panel._draft.payload.subject.room_id};
  let release;
  panel.hass.callWS = () => new Promise(resolve => { release = resolve; });
  const pending = panel._loadDraftNeed();
  assert.equal(panel._draftNeed, oldNeed);
  release({errors: [], goals: [], staged_reactions: []});
  await pending;
  assert.equal(panel._draftNeed, null);
  panel._draft = {kind: 'actuator', payload: {actuator_id: 'other'}};
  panel._draftNeed = oldNeed;
  await panel._loadDraftNeed();
  assert.equal(panel._draftNeed, null);
});

function stagedActuatorPanel() {
  const panel = panelWith({});
  panel._draft = null;
  panel._descriptors = [];
  panel._conflicts = [];
  panel._formSchemas = {room: {object_kind: 'room', fields: []}};
  panel._t = globalThis.HeimaPanel.prototype._t;
  panel.hass = {locale: {language: 'en'}, states: {}};
  panel.requestUpdate = () => {};
  const schema = {object_kind: 'actuator', fields: [{field_path: '/where', widget: 'variant',
    variants: [{variant: 'room', widget: 'object', match: {scope: 'room'},
      default: {scope: 'room', room_id: null}, item_fields: [
        {field_path: '/room_id', widget: 'choice', reference: 'room', choices: ['living']}]}]}]};
  const edit = {operation: 'add', object_kind: 'actuator', object_id: 'lamp',
    payload: {where: {scope: 'room', room_id: 'living'}}};
  panel._edits = [edit];
  return {panel, edit, schema};
}

test('staged Actuator edit again renders its schema Location select', async () => {
  const {panel, edit, schema} = stagedActuatorPanel();
  panel._formSchemas.actuator = schema;
  await panel._editStagedAdd(edit);
  assert.equal(panel._draft.schema, schema);
  panel._renderFields = () => { throw new Error('free-text fallback rendered'); };
  const rendered = panel._renderFormPage();
  const markup = templates(rendered).map(item => item.strings.join('')).join(' ');
  assert.match(markup, /<ha-select/);
  assert.ok(selectedOption(rendered, 'room'));
});

test('staged Actuator edit again loads missing schema and retains loaded kinds', async () => {
  const {panel, edit, schema} = stagedActuatorPanel();
  const roomSchema = panel._formSchemas.room;
  const calls = [];
  panel.hass.callWS = async request => { calls.push(request); return schema; };
  await panel._editStagedAdd(edit);
  assert.deepEqual(calls, [{type: 'heima/v3/forms/schema', object_kind: 'actuator'}]);
  assert.equal(panel._formSchemas.room, roomSchema);
  assert.equal(panel._formSchemas.actuator, schema);
  assert.equal(panel._draft.schema, schema);
});

test('staged Reaction edit again keeps null schema', async () => {
  const {panel} = stagedActuatorPanel();
  const edit = {operation: 'add', object_kind: 'reaction', object_id: 'lights',
    payload: {reaction_id: 'lights'}};
  panel._edits = [edit];
  const calls = [];
  panel.hass.callWS = async request => { calls.push(request); };
  await panel._editStagedAdd(edit);
  assert.equal(panel._draft.schema, null);
  assert.deepEqual(calls, []);
});

test('Room reference selection updates an Actuator Location', () => {
  const panel = panelWith({where: {scope: 'room', room_id: null}});
  panel._draft.kind = 'actuator';
  const field = {field_path: '/where', widget: 'variant', variants: [{variant: 'room',
    widget: 'object', match: {scope: 'room'}, default: {scope: 'room', room_id: null},
    item_fields: [{field_path: '/room_id', widget: 'choice', reference: 'room', choices: ['soggiorno']}]}]};
  const rendered = panel._renderSchemaField(field, panel._draft.payload, '');
  const roomSelect = templates(rendered).find(item => item.values.includes('field.room_id') &&
    item.strings.join('').includes('<ha-select'));
  assert.ok(roomSelect);
  handler(roomSelect, '@change')({target: {value: 'soggiorno'}});
  assert.equal(panel._draft.payload.where.room_id, 'soggiorno');
});

test('CA4-220/S3: group draft names member Actuators, including pending adds', () => {
  const panel = panelWith({entity_id: 'light.group'});
  panel._t = globalThis.HeimaPanel.prototype._t;
  panel._draft.kind = 'actuator';
  panel.hass = {states: {'light.group': {attributes: {entity_id: new Set(['light.one', 'light.two'])}}}};
  panel._items = {actuator: [{object_id: 'lamp_one', definition: {
    entity_id: 'light.one', display_name: 'Lamp one'}}]};
  panel._edits = [{operation: 'add', object_kind: 'actuator', object_id: 'lamp_two',
    payload: {entity_id: 'light.two', display_name: 'Lamp two'}}];
  const rendered = panel._renderFormPage();
  assert.ok(templates(rendered).some(item => item.values.some(value =>
    typeof value === 'string' && value.includes('Lamp one') && value.includes('Lamp two'))));
});

test('CA4-220: an empty member list is not a group', () => {
  const panel = panelWith({entity_id: 'light.group'});
  panel._draft.kind = 'actuator';
  panel.hass = {states: {'light.group': {attributes: {entity_id: []}}}};
  panel._items = {actuator: [{object_id: 'lamp_one', definition: {entity_id: 'light.one'}}]};
  panel._edits = [];
  assert.equal(panel._groupMembers('light.group'), null);
  assert.deepEqual(panel._actuatorGroupOverlaps(), []);
});

test('CA4-220/S4: member draft names its group Actuator', () => {
  const panel = panelWith({entity_id: 'light.one'});
  panel._t = globalThis.HeimaPanel.prototype._t;
  panel._draft.kind = 'actuator';
  panel.hass = {states: {'light.group': {attributes: {group_entities: ['light.one']}}}};
  panel._items = {actuator: [{object_id: 'room_lamps', definition: {
    entity_id: 'light.group', display_name: 'Room lamps'}}]};
  const rendered = panel._renderFormPage();
  assert.ok(templates(rendered).some(item => item.values.some(value =>
    typeof value === 'string' && value.includes('Room lamps'))));
});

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
  const variant = templates(rendered).find(item => item.strings.join('').includes('<ha-select'));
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
  panel._draft.saveAttempted = true;
  panel._errors = [{field_path: '/items/0/technical'}];
  const rendered = panel._renderSchemaField({field_path: '/items', widget: 'list',
    item_fields: [{field_path: '/technical', widget: 'text', advanced: true}]},
  panel._draft.payload, '');
  assert.ok(templates(rendered).some(item => item.strings.join('').includes('<ha-expansion-panel') &&
    item.values.includes(true)));
});

test('CA4-214/S3: weights render editable key and value rows', () => {
  const panel = panelWith({weights: [{key: 'a', value: 1}]});
  const rendered = panel._renderSchemaField({field_path: '/weights', widget: 'list',
    item_fields: [{field_path: '/key', widget: 'text'},
      {field_path: '/value', widget: 'number'}]}, panel._draft.payload, '');
  const scalars = templates(rendered).filter(item => item.strings.join('').includes('<ha-input type='));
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

test('empty HA entity filters admit all domains and device classes', () => {
  const panel = panelWith({entity_id: 'sensor.temp'});
  const field = {field_path: '/entity_id', widget: 'ha_picker',
    picker: {registry: 'entity', domains: [], device_classes: []}};
  const rendered = panel._renderSchemaField(field, panel._draft.payload, '');
  assert.equal(pickerFilter(rendered, 'includeDomains'), undefined);
  assert.equal(pickerFilter(rendered, 'includeDeviceClasses'), undefined);

  field.picker.domains = ['calendar'];
  const restricted = panel._renderSchemaField(field, panel._draft.payload, '');
  assert.deepEqual(pickerFilter(restricted, 'includeDomains'), ['calendar']);
  assert.equal(pickerFilter(restricted, 'includeDeviceClasses'), undefined);

  panel._draft.schema = {templates: [{template_id: 'calendar', picker: {
    domains: [], device_classes: []}}], fields: []};
  panel._draft.templateChoice = 'calendar';
  panel._draft.templateEntityId = 'calendar.home';
  const template = panel._renderFormPage();
  assert.equal(pickerFilter(template, 'includeDomains'), undefined);
  assert.equal(pickerFilter(template, 'includeDeviceClasses'), undefined);
});

test('prefilled dynamic choices mark their option selected', () => {
  const panel = panelWith({room_ids: ['living'], hold_scope: 'channel', room_id: 'study'});
  panel._edits = [{operation: 'add', object_kind: 'room', object_id: 'study',
    payload: {display_name: 'Study'}}];
  const zoneRoom = panel._renderSchemaField({field_path: '', widget: 'choice',
    choices: ['living', 'study'], reference: 'room'}, panel._draft.payload.room_ids[0], '/room_ids/0');
  assert.ok(selectedOption(zoneRoom, 'living'));
  const hold = panel._renderSchemaField({field_path: '/hold_scope', widget: 'choice',
    choices: ['channel', 'device']}, panel._draft.payload, '');
  assert.ok(selectedOption(hold, 'channel'));
  const pending = panel._renderSchemaField({field_path: '/room_id', widget: 'choice',
    choices: [], reference: 'room'}, panel._draft.payload, '');
  assert.ok(selectedOption(pending, 'study'));

  panel._draft.descriptor = {legal_action_intents: ['light_state'],
    delay_timer_paths: {room_vacancy_return_delay: []}};
  assert.ok(selectedOption(panel._renderField('action_intent', 'light_state', '/action_intent'),
    'light_state'));
  assert.ok(selectedOption(panel._renderField('timing_path_id', 'room_vacancy_return_delay',
    '/timing_path_id'), 'room_vacancy_return_delay'));
  panel._draft.schema = {fields: [], templates: [{template_id: 'test', picker: {}}]};
  panel._draft.templateChoice = 'test';
  assert.ok(selectedOption(panel._renderFormPage(), 'test'));
});

test('starting a suggestion brings the inspector and first control into view', async () => {
  const panel = panelWith({});
  const calls = [];
  const control = {focus: () => calls.push('focus')};
  const inspector = {scrollIntoView: options => calls.push(options),
    querySelector: () => control};
  panel.renderRoot = {querySelector: selector => selector === 'main .form-card' ? inspector : null};
  panel.isConnected = true;
  Object.defineProperty(panel, 'updateComplete', {value: Promise.resolve()});
  panel._formSchemas = {};
  panel._startSuggestion({object_kind: 'room', definition: {room_id: 'living'},
    required_decisions: []});
  await panel.updateComplete;
  assert.deepEqual(calls, [{block: 'start'}, 'focus']);
});

test('empty Room decisions need field values but no confirm checkboxes', async () => {
  const panel = panelWith({});
  panel._startSuggestion({object_kind: 'room', definition: {room_id: 'living', floor: null,
    enclosure: null}, required_decisions: ['/floor', '/enclosure']});
  assert.equal(templates(panel._renderFormPage()).filter(item =>
    item.strings.join('').includes('class="suggestion-decision"')).length, 0);
  await panel._stageDraft();
  assert.equal(panel._errors[0].field_path, '/floor');
  panel._setSchemaField('/floor', '2', {field_path: '/floor', widget: 'number'});
  assert.equal(panel._missingSuggestionDecision(), '/enclosure');
  panel._setSchemaField('/enclosure', 'interior', {field_path: '/enclosure', widget: 'choice'});
  assert.equal(panel._missingSuggestionDecision(), undefined);
});

test('CA4-241/S7: prefilled Room stays editable without confirmation', () => {
  const panel = panelWith({});
  const suggestion = {object_kind: 'sensor', definition: {sensor_id: 'motion',
    where: {scope: 'room', room_id: 'living'}}, required_decisions: []};
  panel._startSuggestion(suggestion);
  assert.equal(templates(panel._renderFormPage()).filter(item =>
    item.strings.join('').includes('class="suggestion-decision"')).length, 0);
  assert.equal(panel._missingSuggestionDecision(), undefined);
  panel._setSchemaField('/where/room_id', 'kitchen', {field_path: '/room_id', widget: 'choice'});
  assert.equal(panel._missingSuggestionDecision(), undefined);
});

test('null hold variant remains confirmable in single and batch actuator drafts', () => {
  const panel = panelWith({});
  panel._formSchemas = {actuator: {fields: [{field_path: '/hold_duration', widget: 'variant',
    variants: [{variant: 'null', match: {}, widget: 'text', default: null}]}]}};
  const suggestion = {object_kind: 'actuator', definition: {actuator_id: 'light',
    hold_duration: null}, required_decisions: ['/hold_duration']};
  panel._startSuggestion(suggestion);
  assert.equal(templates(panel._renderFormPage()).filter(item =>
    item.strings.join('').includes('class="suggestion-decision"')).length, 1);
  assert.equal(panel._missingSuggestionDecision(), '/hold_duration');
  panel._startSuggestionBatch([suggestion, {...suggestion, definition: {actuator_id: 'light_2',
    hold_duration: null}}]);
  assert.equal(templates(panel._renderFormPage()).filter(item =>
    item.strings.join('').includes('class="suggestion-decision"')).length, 1);
  panel._confirmSuggestionDecision('/hold_duration', true);
  assert.equal(panel._missingSuggestionDecision(), undefined);
  panel._confirmSuggestionDecision('/hold_duration', false);
  panel._replaceSchemaValue('/hold_duration', {seconds: 60});
  assert.equal(panel._missingSuggestionDecision(), undefined);
});

test('CA4-241/S7: template prefill Room needs no confirmation and stays editable', async () => {
  const panel = panelWith({});
  panel._formSchemas = {sensor: {object_kind: 'sensor', fields: [], templates: [{
    template_id: 'occupancy', picker: {domains: ['binary_sensor']}}]}};
  panel._startDraft('sensor');
  panel._chooseTemplate('occupancy');
  panel.hass = {callWS: async () => ({definition: {sensor_id: 'motion',
    where: {scope: 'room', room_id: 'living'}}, required_decisions: ['/where']})};
  await panel._prefillTemplateEntity('binary_sensor.motion');
  assert.equal(templates(panel._renderFormPage()).filter(item =>
    item.strings.join('').includes('class="suggestion-decision"')).length, 0);
  panel._setSchemaField('/where/room_id', 'kitchen', {field_path: '/room_id', widget: 'choice'});
  assert.equal(panel._missingSuggestionDecision(), undefined);
});

test('CA4-198/S1-S3: template choice filters entity and applies backend prefill', async () => {
  const panel = panelWith({});
  panel._formSchemas = {sensor: {object_kind: 'sensor', fields: [], templates: [{
    template_id: 'layer2.occupancy_evidence', picker: {domains: ['binary_sensor'],
      device_classes: ['motion', 'occupancy', 'presence']},
  }]}};
  panel._startDraft('sensor');
  assert.equal(panel._draft.templateChoice, '');
  panel._chooseTemplate('layer2.occupancy_evidence');
  const prefill = {object_kind: 'sensor', template_id: 'layer2.occupancy_evidence',
    definition: {sensor_id: 'living_motion', where: {scope: 'room', room_id: 'living'},
      fact_type: 'occupancy.evidence.motion.living_motion',
      correlation_group: 'sensor:living_motion'},
    required_decisions: ['/physical_evidence_admission'], question: null};
  panel.hass = {callWS: async request => {
    assert.deepEqual(request, {type: 'heima/v3/forms/template_prefill',
      template_id: 'layer2.occupancy_evidence', entity_id: 'binary_sensor.pir'});
    return prefill;
  }};
  const rendered = panel._renderFormPage();
  const picker = templates(rendered).find(item => item.strings.join('').includes('<ha-entity-picker'));
  assert.ok(picker.values.some(value => Array.isArray(value) && value.includes('motion')));
  await panel._prefillTemplateEntity('binary_sensor.pir');
  assert.deepEqual(panel._draft.payload, prefill.definition);
  assert.deepEqual(panel._draft.requiredDecisions, ['/physical_evidence_admission']);
  panel._chooseTemplate('');
  assert.equal(panel._draft.suggestion, null);
});

test('CA4-198/S7, CA4-215/S2: Actuator question and inapplicable reason stay by picker', async () => {
  const panel = panelWith({});
  panel._t = globalThis.HeimaPanel.prototype._t;
  panel._formSchemas = {actuator: {object_kind: 'actuator', fields: [], templates: [{
    template_id: 'layer2.channel.ha_switch_v1', picker: {domains: ['switch']},
  }]}};
  panel._startDraft('actuator');
  panel._chooseTemplate('layer2.channel.ha_switch_v1');
  panel.hass = {callWS: async () => ({object_kind: 'actuator',
    template_id: 'layer2.channel.ha_switch_v1',
    definition: {actuator_id: 'living_switch', channels: [{channel_kind: 'switch'}]},
    required_decisions: ['/where'], question: 'question.layer2.channel.ha_switch_v1'})};
  await panel._prefillTemplateEntity('switch.x');
  assert.equal(panel._draft.question, 'question.layer2.channel.ha_switch_v1');
  assert.deepEqual(panel._draft.requiredDecisions, ['/where']);
  panel.hass = {callWS: async () => { throw {code: 'template_not_applicable',
    message: 'template_not_applicable.rule_mismatch'}; }};
  await panel._prefillTemplateEntity('switch.y');
  assert.equal(panel._draft.suggestion, null);
  assert.equal(panel._draft.templateError, 'This entity does not match the template rule.');
  panel._renderErrors = path => path === '/entity_id' ? 'duplicate entity' : '';
  const rendered = panel._renderFormPage();
  assert.ok(templates(rendered).some(item => item.values.includes('This entity does not match the template rule.')));
  assert.ok(templates(rendered).some(item => item.values.includes('duplicate entity')));
  panel.hass = {locale: {language: 'it'}, callWS: async () => { throw {code: 'invalid_format',
    message: 'Unknown template id'}; }};
  await panel._prefillTemplateEntity('switch.z');
  assert.equal(panel._draft.templateError, 'Questa entità non corrisponde al modello.');
});

test('CA4-215/S9: location decision allocates around pending add ids', async () => {
  const panel = panelWith({});
  panel._formSchemas = {sensor: {object_kind: 'sensor', fields: [], templates: [{
    template_id: 'layer2.environmental.temperature', slot: 'temperature', picker: {domains: ['sensor']},
  }]}};
  panel._edits = [{object_kind: 'sensor', operation: 'add', object_id: 'cucina_temperature'}];
  panel._startDraft('sensor');
  panel._chooseTemplate('layer2.environmental.temperature');
  panel.hass = {callWS: async () => ({object_kind: 'sensor',
    template_id: 'layer2.environmental.temperature', definition: {sensor_id: null,
      fact_type: null, where: {scope: 'casa', room_id: null}},
    required_decisions: ['/where'], question: null})};
  await panel._prefillTemplateEntity('sensor.temp');
  panel._setField('/where/scope', 'room');
  panel._setField('/where/room_id', 'cucina');
  assert.equal(panel._draft.payload.sensor_id, 'cucina_temperature_2');
  assert.equal(panel._draft.payload.fact_type,
    'room_signal.temperature.cucina_temperature_2');
});

test('CA4-208: environmental schema location derives ids and keeps manual fact type', () => {
  const panel = panelWith({});
  panel._formSchemas = {sensor: {templates: [{template_id: 'layer2.environmental.temperature',
    slot: 'temperature'}], fields: [{field_path: '/where', widget: 'variant',
    variants: [{variant: 'room', default: {scope: 'room', room_id: null}},
      {variant: 'casa', default: {scope: 'casa', room_id: null}}]}]}};
  const suggestion = {object_kind: 'sensor', template_id: 'layer2.environmental.temperature',
    definition: {sensor_id: null, fact_type: null, where: null},
    required_decisions: ['/where']};
  panel._startSuggestion(suggestion);
  assert.deepEqual(panel._draft.requiredDecisions, ['/where']);
  assert.equal(panel._missingSuggestionDecision(), '/where');
  panel._replaceSchemaValue('/where', {scope: 'room', room_id: null});
  assert.equal(panel._draft.payload.sensor_id, null);
  panel._setSchemaField('/where/room_id', 'cucina', {field_path: '/room_id', widget: 'choice'});
  assert.equal(panel._draft.payload.sensor_id, 'cucina_temperature');
  assert.equal(panel._draft.payload.fact_type, 'room_signal.temperature.cucina_temperature');
  panel._setSchemaField('/fact_type', 'custom.temperature', {field_path: '/fact_type', widget: 'text'});
  panel._replaceSchemaValue('/where', {scope: 'casa', room_id: null});
  assert.equal(panel._draft.payload.sensor_id, 'outdoor_temperature');
  assert.equal(panel._draft.payload.fact_type, 'custom.temperature');

  panel._startSuggestion(suggestion);
  panel._edits = [{object_kind: 'sensor', operation: 'add', object_id: 'cucina_temperature'}];
  panel._replaceSchemaValue('/where', {scope: 'room', room_id: null});
  panel._setSchemaField('/where/room_id', 'cucina', {field_path: '/room_id', widget: 'choice'});
  assert.equal(panel._draft.payload.sensor_id, 'cucina_temperature_2');
  assert.equal(panel._draft.payload.fact_type, 'room_signal.temperature.cucina_temperature_2');

  panel._startSuggestion(suggestion);
  panel._replaceSchemaValue('/where', {scope: 'casa', room_id: null});
  assert.equal(panel._draft.payload.sensor_id, 'outdoor_temperature');
  assert.equal(panel._draft.payload.fact_type, 'external.temperature.outdoor_temperature');
});

test('CA4-221/S2: environmental Location labels casa as outdoor and derives its ids', () => {
  const panel = panelWith({sensor_id: 'corridoio_temperature',
    fact_type: 'room_signal.temperature.corridoio_temperature',
    where: {scope: 'room', room_id: 'corridoio'}});
  panel._t = globalThis.HeimaPanel.prototype._t;
  panel.hass = {locale: {language: 'en'}};
  panel._draft.kind = 'sensor';
  panel._draft.suggestion = {object_kind: 'sensor',
    template_id: 'layer2.environmental.temperature', definition: panel._draft.payload};
  panel._formSchemas = {sensor: {templates: [{template_id: 'layer2.environmental.temperature',
    slot: 'temperature'}]}};
  const field = {field_path: '/where', widget: 'variant', variants: [
    {variant: 'room', widget: 'object', default: {scope: 'room', room_id: null}},
    {variant: 'casa', widget: 'object', default: {scope: 'casa', room_id: null}},
  ]};
  const render = () => templates(panel._renderSchemaField(field, panel._draft.payload, ''));
  assert.ok(render().some(item => item.values.includes('Outdoor (whole house)')));
  assert.ok(render().some(item => item.values.includes(
    'An outdoor reading. An indoor reading belongs to its room.')));
  panel._replaceSchemaValue('/where', {scope: 'casa', room_id: null});
  assert.equal(panel._draft.payload.sensor_id, 'outdoor_temperature');
  assert.equal(panel._draft.payload.fact_type, 'external.temperature.outdoor_temperature');
});

test('CA4-221/S8: other Location forms keep the house label without outdoor help', () => {
  const panel = panelWith({where: {scope: 'casa'}});
  panel._t = globalThis.HeimaPanel.prototype._t;
  panel.hass = {locale: {language: 'en'}};
  const field = {field_path: '/where', widget: 'variant', variants: [
    {variant: 'casa', widget: 'object', default: {scope: 'casa'}},
  ]};
  for (const kind of ['room', 'sensor']) {
    panel._draft.kind = kind;
    panel._draft.suggestion = null;
    panel._draft.templateChoice = '';
    const values = templates(panel._renderSchemaField(field, panel._draft.payload, ''))
      .flatMap(item => item.values);
    assert.ok(values.includes('House'));
    assert.ok(!values.includes('Outdoor (whole house)'));
    assert.ok(!values.includes('An outdoor reading. An indoor reading belongs to its room.'));
  }
});

test('CA4-248/S9: attribute draft keeps the house Location label', () => {
  const panel = panelWith({where: {scope: 'casa'}});
  panel._t = globalThis.HeimaPanel.prototype._t;
  panel.hass = {locale: {language: 'en'}};
  panel._draft.kind = 'sensor';
  panel._draft.suggestion = {template_id: 'layer2.attribute.weather.wind_speed'};
  const field = {field_path: '/where', widget: 'variant', variants: [
    {variant: 'casa', widget: 'object', default: {scope: 'casa'}},
  ]};
  const values = templates(panel._renderSchemaField(field, panel._draft.payload, ''))
    .flatMap(item => item.values);
  assert.ok(values.includes('House'));
  assert.ok(!values.includes('Outdoor (whole house)'));
});

test('CA4-206/S5-S7: Info shows the loaded and served bundles with partial errors', () => {
  const panel = panelWith({});
  panel._t = globalThis.HeimaPanel.prototype._t;
  panel.hass = {locale: {language: 'en'}};
  panel._info = {core_version: '3.0.0-dev', build_fingerprint: 'f123',
    source_revision: null, panel_bundle_id: 'served-1', restart_required: true,
    active_generation: null, last_system_commit: null, persisted_schemas: {layer_generations_v1: 1},
    code_upgrade_versions: {formulas: {'numeric.sum.v1': '2'}},
    errors: {last_system_commit: 'history_unreadable'}};
  const rendered = templates(panel._renderInfo());
  const values = rendered.flatMap(item => item.values);
  assert.ok(values.includes('Build fingerprint'));
  assert.ok(values.includes('Persisted schema versions'));
  assert.ok(values.includes('System commit could not be read.'));
  assert.ok(values.some(value => Array.isArray(value)));
});

test('schema renderer labels typed fields and groups advanced fields', () => {
  const panel = panelWith({name: '', enabled: false, floor: null, duration: {seconds: 30},
    mode: 'on', settings: {}});
  panel._draft.saveAttempted = true;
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
  assert.match(markup, /<ha-input type=/);
  assert.match(markup, /<ha-input type="number"/);
  assert.match(markup, /<ha-select/);
  assert.match(markup, /<ha-expansion-panel/);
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
  const select = templates(rendered).find(item => item.strings.join('').includes('<ha-select'));
  assert.ok(select);
  assert.ok(select.values.includes(true));
  assert.ok(templates(rendered).some(item => item.values.includes('field.admission · required_field')));
});

test('prefilled required decisions stay outside Advanced', () => {
  const panel = panelWith({hold_duration: null});
  panel._draft.requiredDecisions = ['/hold_duration'];
  const rendered = panel._renderSchemaFields([{field_path: '/hold_duration', widget: 'variant',
    advanced: true, variants: [{variant: 'null', match: {}, widget: 'text', default: null}]}],
  panel._draft.payload);
  assert.equal(templates(rendered).filter(item => item.strings.join('').includes('<ha-expansion-panel')).length, 0);
  assert.ok(templates(rendered).some(item => item.values.includes('field.hold_duration · required_field')));
});

test('template-prefilled null optional fields render inside Advanced', () => {
  const panel = panelWith({physical_evidence_admission: null});
  panel._draft.suggestion = {kind: 'template'};
  panel._draft.decisionBaseline = {physical_evidence_admission: null};
  const rendered = panel._renderSchemaFields([{field_path: '/physical_evidence_admission',
    widget: 'choice', choices: ['admit'], default: null}], panel._draft.payload);
  const expansion = templates(rendered).find(item => item.strings.join('').includes('<ha-expansion-panel'));
  assert.ok(expansion);
  assert.ok(templates(expansion.values).some(item =>
    item.values.includes('field.physical_evidence_admission')));
});

test('template-prefilled null required decisions stay outside Advanced', () => {
  const panel = panelWith({physical_evidence_admission: null});
  panel._draft.suggestion = {kind: 'template'};
  panel._draft.decisionBaseline = {physical_evidence_admission: null};
  const rendered = panel._renderSchemaFields([{field_path: '/physical_evidence_admission',
    widget: 'choice', choices: ['admit'], default: null, required_decision: true}], panel._draft.payload);
  assert.equal(templates(rendered).filter(item => item.strings.join('').includes('<ha-expansion-panel')).length, 0);
  assert.ok(templates(rendered).some(item => item.values.includes('field.physical_evidence_admission')));
});

test('fields absent from the template baseline stay outside Advanced', () => {
  const panel = panelWith({physical_evidence_admission: null});
  panel._draft.suggestion = {kind: 'template'};
  panel._draft.decisionBaseline = {};
  const rendered = panel._renderSchemaFields([{field_path: '/physical_evidence_admission',
    widget: 'choice', choices: ['admit'], default: null}], panel._draft.payload);
  assert.equal(templates(rendered).filter(item => item.strings.join('').includes('<ha-expansion-panel')).length, 0);
  assert.ok(templates(rendered).some(item => item.values.includes('field.physical_evidence_admission')));
});

test('fields stay outside Advanced without a template suggestion', () => {
  const panel = panelWith({physical_evidence_admission: null});
  panel._draft.decisionBaseline = {physical_evidence_admission: null};
  const rendered = panel._renderSchemaFields([{field_path: '/physical_evidence_admission',
    widget: 'choice', choices: ['admit'], default: null}], panel._draft.payload);
  assert.equal(templates(rendered).filter(item => item.strings.join('').includes('<ha-expansion-panel')).length, 0);
  assert.ok(templates(rendered).some(item => item.values.includes('field.physical_evidence_admission')));
});

test('variant and map values show one visual label per field', () => {
  const panel = panelWith({binding: {kind: 'state_read_binding', entity_id: 'sensor.x'},
    mapping: {on: true}});
  const fields = [{field_path: '/binding', widget: 'variant', variants: [
    {variant: 'state_read_binding', match: {kind: 'state_read_binding'}, widget: 'object',
      item_fields: [{field_path: '/entity_id', widget: 'text'}]},
  ]}, {field_path: '/mapping', widget: 'map', item_fields: [
    {field_path: '', widget: 'variant', variants: [
      {variant: 'boolean', match: {}, widget: 'boolean', default: true},
      {variant: 'string', match: {}, widget: 'text', default: ''},
    ]},
  ]}];
  const rendered = panel._renderSchemaFields(fields, panel._draft.payload);
  assert.equal(visibleLabelCount(rendered, 'field.binding'), 1);
  assert.equal(visibleLabelCount(rendered, 'field.mapping'), 1);
  assert.equal(visibleLabelCount(rendered, 'field.entity_id'), 1);
  assert.ok(templates(rendered).some(item => item.strings.join('').includes('aria-label=')));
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
  assert.doesNotMatch(templates(rendered).map(item => item.strings.join('')).join(' '), /<ha-input/);
  handler(rendered, '@change')({target: {value: 'room'}});
  assert.deepEqual(panel._draft.payload.profile, {kind: 'room', room_id: ''});
});

test('CA4-209/S16: nested match hides the fixed capability member', () => {
  const field = {field_path: '/binding', widget: 'variant', variants: [{
    variant: 'ambient_dark', match: {'/capability/capability_id': 'ambient_dark'},
    widget: 'object', item_fields: [
      {field_path: '/capability', widget: 'object', item_fields: [
        {field_path: '/capability_id', widget: 'text'}]},
      {field_path: '/canonical_binding', widget: 'object', item_fields: [
        {field_path: '/fact_type', widget: 'text'}]},
    ], default: {capability: {capability_id: 'ambient_dark'}, canonical_binding: {fact_type: ''}},
  }]};
  const panel = panelWith({binding: {capability: {capability_id: 'ambient_dark'},
    canonical_binding: {fact_type: 'living.dark'}}});
  const rendered = panel._renderSchemaField(field, panel._draft.payload, '');
  const labels = templates(rendered).flatMap(item => item.values);
  assert.ok(!labels.includes('field.capability'));
  assert.ok(labels.includes('field.fact_type'));
});

function producerPanel() {
  const panel = panelWith({subject: {scope: 'room', room_id: 'kitchen'}, bindings: [
    {capability: {capability_id: 'ambient_dark'}, canonical_binding: {fact_type: '',
      where: {scope: 'room', room_id: 'kitchen'}}},
  ]});
  panel._draft.kind = 'guard_profile';
  panel._draft.id = 'kitchen_guard';
  panel._draft.schema = {fields: []};
  panel._baseGeneration = 'g1';
  panel._formSchemas = {sensor: {object_kind: 'sensor', fields: [], templates: [{
    template_id: 'layer2.environmental.illuminance',
    slot: 'illuminance',
    picker: {domains: ['sensor'], device_classes: ['illuminance']},
  }]}, fusion_rule: {object_kind: 'fusion_rule', fields: []}};
  panel._items = {sensor: [{object_id: 'kitchen_lux', definition: {fact_type: 'kitchen.lux',
    where: {scope: 'room', room_id: 'kitchen'}, unit: 'lx',
    expected_device_class: 'illuminance'}}]};
  panel._producerEntities = [];
  panel._validateSerial = 0;
  panel._validateDraft = () => {};
  panel.hass = {states: {'sensor.lux': {attributes: {device_class: 'illuminance'}}},
    callWS: async request => request.type === 'config/entity_registry/list'
      ? [{entity_id: 'sensor.lux', disabled_by: null, hidden_by: null,
        entity_category: null, device_class: 'illuminance'},
        {entity_id: 'sensor.hidden', hidden_by: 'user', device_class: 'illuminance'}]
      : request.type === 'heima/v3/forms/template_prefill'
        ? {definition: {sensor_id: 'kitchen_lux_new', fact_type: 'kitchen.new_lux',
          where: {scope: 'casa'}, unit: 'lx', expected_device_class: 'illuminance'},
          required_decisions: ['/where']}
        : {errors: []}};
  return panel;
}

const ambientRequirement = {fact_type: null, value_contract: {kind: 'boolean'},
  location_kinds: ['room', 'zone', 'casa'], fusion: {strategy_id: 'numeric.hysteresis_condition.v1',
    parameters: {direction: 'below'}, input_slots: ['illuminance']}};
const ambientPath = '/bindings/0/canonical_binding/fact_type';

test('CA4-246/S16: producer templates follow the requirement value contract', () => {
  const panel = producerPanel();
  panel._formSchemas.sensor.templates.push(
    {template_id: 'layer2.environmental.wind', slot: 'wind', picker: {domains: ['sensor'], device_classes: ['wind_speed']}},
    {template_id: 'layer2.boolean_state', picker: {domains: ['binary_sensor'], device_classes: []}},
  );
  panel._producerFlow = {step: 'input', requirement: {fact_type: null,
    value_contract: {kind: 'numeric'}, slot: 'wind', location_kinds: ['casa']}};
  assert.deepEqual(panel._producerTemplates().map(item => item.template_id),
    ['layer2.environmental.wind']);
  panel._producerFlow.requirement = {fact_type: 'environment.wind_hazard',
    value_contract: {kind: 'boolean'}, location_kinds: ['casa'],
    fusion: {strategy_id: 'numeric.hysteresis_condition.v1',
      parameters: {direction: 'above'}, input_slots: ['wind']}};
  assert.deepEqual(panel._producerTemplates().map(item => item.template_id),
    ['layer2.environmental.wind', 'layer2.boolean_state']);
  panel._producerFlow.requirement = ambientRequirement;
  assert.deepEqual(panel._producerTemplates().map(item => item.template_id),
    ['layer2.environmental.illuminance']);
  panel._producerFlow.requirement = {fact_type: 'quiet_hours.active',
    value_contract: {kind: 'boolean'}, location_kinds: ['casa'], fusion: null};
  assert.deepEqual(panel._producerTemplates().map(item => item.template_id),
    ['layer2.boolean_state']);
});

test('CA4-248/S1: wind offers weather attributes and precipitation offers no row', () => {
  const panel = producerPanel();
  panel._formSchemas.sensor.templates.push({template_id: 'layer2.attribute.weather.wind_speed',
    slot: 'wind', picker: {domains: ['weather'], device_classes: []}});
  panel._producerFlow = {step: 'input', requirement: {fact_type: null,
    value_contract: {kind: 'numeric'}, slot: 'wind', location_kinds: ['casa'], fusion: null},
    showAll: false};
  panel._producerEntities = [{entity_id: 'weather.home', disabled_by: null, hidden_by: null,
    entity_category: null}];
  assert.deepEqual(panel._producerTemplates().map(item => item.template_id),
    ['layer2.attribute.weather.wind_speed']);
  assert.deepEqual(panel._producerEntityChoices().map(item => item.entity_id), ['weather.home']);
  panel._producerFlow.requirement.slot = 'precipitation';
  assert.deepEqual(panel._producerTemplates(), []);
  assert.deepEqual(panel._producerEntityChoices(), []);
});

test('CA4-248/S3: existing weather attribute Sensor is a wind hazard input', () => {
  const panel = producerPanel();
  panel._formSchemas.sensor.templates.push({template_id: 'layer2.attribute.weather.wind_speed',
    slot: 'wind', picker: {domains: ['weather'], device_classes: []}});
  panel._producerFlow = {step: 'input', requirement: {fact_type: 'environment.wind_hazard',
    value_contract: {kind: 'boolean'}, location_kinds: ['casa'],
    fusion: {strategy_id: 'numeric.hysteresis_condition.v1', input_slots: ['wind']}}};
  panel._items.sensor = [{object_id: 'outdoor_wind', definition: {
    fact_type: 'external.wind.outdoor_wind', binding: {kind: 'attribute_read_binding',
      entity_id: 'weather.home', attribute: 'wind_speed'}, expected_device_class: null}}];
  assert.deepEqual(panel._producerInputs().map(item => item.id), ['outdoor_wind']);
});

test('CA4-246/S16: choosing a wind reading sets its canonical unit', () => {
  const panel = producerPanel();
  panel._draft.payload.bindings = [{capability: {capability_id: 'wind', version: '1'},
    canonical_binding: {kind: 'reading', fact_type: null, where: {scope: 'casa'},
      unit: null, limit: null}}];
  panel._items.sensor = [{object_id: 'roof_wind', definition: {fact_type: 'environment.roof_wind',
    where: {scope: 'casa'}, unit_contract: {canonical_unit: 'km/h'}}}];
  panel._setSchemaField('/bindings/0/canonical_binding/fact_type', 'environment.roof_wind',
    {field_path: '/fact_type', widget: 'choice'});
  assert.equal(panel._draft.payload.bindings[0].canonical_binding.unit, 'km/h');
  assert.equal(panel._draft.payload.bindings[0].canonical_binding.limit, null);
});

test('CA4-209/S1: quiet-hours producer uses boolean Sensor and selects its claim', async () => {
  const panel = producerPanel();
  const requirement = {fact_type: 'quiet_hours.active', value_contract: {kind: 'boolean'},
    location_kinds: ['casa'], fusion: null};
  panel._formSchemas.sensor.templates.push({template_id: 'layer2.boolean_state',
    picker: {domains: ['binary_sensor', 'input_boolean', 'schedule'], device_classes: []}});
  panel.hass.callWS = async request => request.type === 'config/entity_registry/list'
    ? ['schedule.casa', 'input_boolean.quiet', 'binary_sensor.quiet', 'sensor.lux']
      .map(entity_id => ({entity_id, disabled_by: null, hidden_by: null,
        entity_category: null}))
    : request.type === 'heima/v3/forms/template_prefill'
      ? {object_kind: 'sensor', template_id: 'layer2.boolean_state',
        definition: {sensor_id: null, fact_type: null, where: null,
          binding: {kind: 'state_read_binding', entity_id: request.entity_id, source: 'state'},
          interpretation: {kind: 'mapping_interpretation', mapping: {on: true, off: false},
            default: {kind: 'no_default'}}},
        required_decisions: ['/sensor_id', '/fact_type', '/where']}
      : {errors: []};
  panel._startProducerFlow(ambientPath, requirement);
  await Promise.resolve();
  assert.deepEqual(panel._producerEntityChoices().map(row => row.entity_id),
    ['schedule.casa', 'input_boolean.quiet', 'binary_sensor.quiet']);
  await panel._createProducerSensor('schedule.casa');
  assert.equal(panel._draft.templateChoice, 'layer2.boolean_state');
  assert.equal(panel._draft.payload.fact_type, 'quiet_hours.active');
  assert.equal(panel._draft.payload.where, null);
  assert.deepEqual(panel._draft.requiredDecisions, ['/sensor_id', '/where']);
  panel._draft.payload.sensor_id = 'quiet_hours';
  panel._draft.payload.where = {scope: 'casa', room_id: null, zone_id: null, room_ids: null};
  await panel._stageDraft();
  assert.equal(panel._edits[0].object_kind, 'sensor');
  assert.equal(panel._draft.kind, 'guard_profile');
  assert.equal(panel._draft.payload.bindings[0].canonical_binding.fact_type, 'quiet_hours.active');
  assert.deepEqual(panel._draft.payload.bindings[0].canonical_binding.where,
    {scope: 'casa', room_id: null, zone_id: null, room_ids: null});
});

function producerSuggestionField() {
  return {field_path: '/bindings', widget: 'list', item_fields: [{field_path: '',
    widget: 'variant', variants: [{variant: 'ambient_dark',
      match: {'/capability/capability_id': 'ambient_dark'}, widget: 'object',
      item_fields: [{field_path: '/canonical_binding', widget: 'object', item_fields: [
        {field_path: '/fact_type', widget: 'choice', reference: 'state_producer',
          requirement: ambientRequirement, choices: []},
      ]}], default: {}}]}]};
}

test('CA4-209/S12/S17/S18: staging error card follows producer creation and has no dismiss', async () => {
  const panel = producerPanel();
  panel._draft.touchedPaths = [ambientPath];
  panel._draft.payload.guard_profile_id = 'kitchen_guard';
  panel._draft.payload.bindings[0].canonical_binding.fact_type = 'kitchen.removed_dark';
  panel._edits = [{operation: 'remove', object_kind: 'fusion_rule', object_id: 'old_dark',
    expected_fingerprint: 'old-fingerprint'}];
  panel._items.guard_profile = [{object_id: 'kitchen_guard',
    definition: {display_name: 'Kitchen guard'}}];
  panel._t = key => key === 'variant.bindings.ambient_dark' ? 'Ambient darkness' : key;
  panel._validateDraft = globalThis.HeimaPanel.prototype._validateDraft;
  panel.hass.callWS = async request => {
    if (request.type === 'heima/v3/change_set/validate_edit') return {errors:
      request.edit.object_kind === 'guard_profile' && request.change_set.edits.some(edit =>
        edit.operation === 'remove' && edit.object_kind === 'fusion_rule' &&
        edit.object_id === 'old_dark') &&
        request.edit.payload.bindings[0].canonical_binding.fact_type === 'kitchen.removed_dark'
        ? [{object_kind: 'guard_profile', object_id: 'kitchen_guard',
          field_path: ambientPath, code: 'unknown_reference', params: {}}] : []};
    return request.type === 'config/entity_registry/list' ? [] : {errors: []};
  };
  await panel._validateDraft();
  const render = () => panel._renderSchemaField(producerSuggestionField(), panel._draft.payload, '');
  const card = templates(render()).find(item => item.strings.join('').includes('producer-requirement'));
  assert.ok(card);
  assert.ok(card.values.includes('Ambient darkness'));
  assert.ok(card.values.includes('Kitchen guard'));
  assert.doesNotMatch(card.strings.join(''), /dismiss|restore/i);
  const accept = handler(card, '@click');
  accept();
  await Promise.resolve();
  panel._cancelProducerFlow();
  await Promise.resolve();
  assert.ok(templates(render()).some(item => item.strings.join('').includes('producer-requirement')));
  accept();
  await Promise.resolve();
  panel._startFusionProducer({fact_type: 'kitchen.lux', where: {scope: 'room', room_id: 'kitchen'},
    unit: 'lx'});
  panel._draft.payload.fusion_id = 'kitchen_dark';
  panel._draft.payload.produces = 'kitchen.new_dark';
  panel._draft.payload.strategy.configuration.entry_threshold = 30;
  panel._draft.payload.strategy.configuration.exit_threshold = 40;
  await panel._stageDraft();
  await Promise.resolve();
  assert.deepEqual(panel._errors, []);
  assert.ok(!templates(render()).some(item => item.strings.join('').includes('producer-requirement')));
});

test('CA4-209/S2: an existing lux Sensor prefills the hysteresis Fusion', async () => {
  const panel = producerPanel();
  panel._startProducerFlow(ambientPath, ambientRequirement);
  await Promise.resolve();
  assert.deepEqual(panel._producerInputs().map(item => item.definition.fact_type), ['kitchen.lux']);
  panel._startFusionProducer({fact_type: 'kitchen.lux', where: {scope: 'room', room_id: 'kitchen'},
    unit: 'lx'});
  const {payload} = panel._draft;
  assert.equal(payload.strategy.formula_id, ambientRequirement.fusion.strategy_id);
  assert.deepEqual(payload.strategy.configuration, {direction: 'below', source_unit: 'lx',
    entry_threshold: null, exit_threshold: null});
  assert.deepEqual(payload.inputs, [{fact_type: 'kitchen.lux',
    where: {scope: 'room', room_id: 'kitchen'}, previous_cycle: false},
  {fact_type: 'room_signal.ambient_dark.kitchen_ambient_dark',
    where: {scope: 'room', room_id: 'kitchen'}, previous_cycle: true}]);
  assert.equal(payload.fusion_id, 'kitchen_ambient_dark');
  assert.equal(payload.produces, 'room_signal.ambient_dark.kitchen_ambient_dark');
  assert.deepEqual(payload.where, {scope: 'room', room_id: 'kitchen'});
  assert.deepEqual(panel._draft.requiredDecisions,
    ['/strategy/configuration/entry_threshold', '/strategy/configuration/exit_threshold']);
  const advanced = panel._renderSchemaFields([
    {field_path: '/fusion_id', advanced: true, widget: 'text'},
  ], payload);
  assert.ok(templates(advanced).some(item => item.strings.join('').includes('<ha-expansion-panel')));
  assert.ok(templates(advanced).some(item => item.values.includes(payload.fusion_id)));
  payload.fusion_id = 'kitchen_dark';
  panel._setDraftPayload('/produces', {...payload, produces: 'kitchen.dark'});
  assert.equal(payload.inputs[1].fact_type, 'kitchen.dark');
  payload.strategy.configuration.entry_threshold = 30;
  payload.strategy.configuration.exit_threshold = 40;
  await panel._stageDraft();
  assert.equal(panel._draft.kind, 'guard_profile');
  assert.equal(panel._draft.payload.bindings[0].canonical_binding.fact_type, 'kitchen.dark');
  assert.deepEqual(panel._draft.payload.bindings[0].canonical_binding.where, payload.where);
  assert.equal(panel._edits[0].object_kind, 'fusion_rule');
});

test('CA4-209/S3: entity template stages a Sensor before the Fusion', async () => {
  const panel = producerPanel();
  panel._items.sensor = [];
  panel._startProducerFlow(ambientPath, ambientRequirement);
  await Promise.resolve();
  assert.deepEqual(panel._producerInputs(), []);
  await panel._createProducerSensor('sensor.lux');
  assert.equal(panel._draft.templateChoice, 'layer2.environmental.illuminance');
  assert.equal(panel._draft.payload.binding?.entity_id, undefined);
  assert.deepEqual(panel._draft.payload.where, {scope: 'room', room_id: 'kitchen'});
  assert.deepEqual(panel._draft.requiredDecisions, []);
  await panel._stageDraft();
  assert.equal(panel._edits[0].object_kind, 'sensor');
  assert.equal(panel._draft.kind, 'fusion_rule');
  assert.equal(panel._draft.payload.inputs[0].fact_type, 'kitchen.new_lux');
});

test('CA4-209/S3 CA4-221/S7: producer Sensor keeps consumer Room and derives ids', async () => {
  const panel = producerPanel();
  panel._items.sensor = [{object_id: 'kitchen_illuminance', definition: {fact_type: 'x',
    where: {scope: 'room', room_id: 'kitchen'}, expected_device_class: 'motion'}}];
  const callWS = panel.hass.callWS;
  panel.hass.callWS = async request => request.type === 'heima/v3/forms/template_prefill'
    ? {object_kind: 'sensor', template_id: 'layer2.environmental.illuminance',
      definition: {sensor_id: 'corridor_illuminance',
        fact_type: 'room_signal.illuminance.corridor_illuminance',
        where: {scope: 'room', room_id: 'corridor'}, unit: 'lx',
        expected_device_class: 'illuminance'}, required_decisions: ['/where']}
    : callWS(request);
  panel._startProducerFlow(ambientPath, ambientRequirement);
  await Promise.resolve();
  await panel._createProducerSensor('sensor.lux');
  assert.deepEqual(panel._draft.payload.where, {scope: 'room', room_id: 'kitchen'});
  assert.equal(panel._draft.payload.sensor_id, 'kitchen_illuminance_2');
  assert.equal(panel._draft.payload.fact_type, 'room_signal.illuminance.kitchen_illuminance_2');
  assert.deepEqual(panel._draft.requiredDecisions, []);
});

test('CA4-209/S13: hidden entities appear only after show all', async () => {
  const panel = producerPanel();
  panel._startProducerFlow(ambientPath, ambientRequirement);
  await Promise.resolve();
  assert.deepEqual(panel._producerEntityChoices().map(row => row.entity_id), ['sensor.lux']);
  panel._producerFlow = {...panel._producerFlow, showAll: true};
  assert.deepEqual(panel._producerEntityChoices().map(row => row.entity_id),
    ['sensor.lux', 'sensor.hidden']);
});

test('CA4-209/S4: guard producer field shows a pending Fusion, not its Sensor', () => {
  const panel = producerPanel();
  panel._edits = [
    {operation: 'add', object_kind: 'sensor', payload: {fact_type: 'kitchen.lux',
      where: {scope: 'room', room_id: 'kitchen'}}},
    {operation: 'add', object_kind: 'fusion_rule', object_id: 'kitchen_dark', payload: {
      display_name: 'Kitchen dark', produces: 'kitchen.dark',
      where: {scope: 'room', room_id: 'kitchen'}, strategy: {kind: 'formula_strategy',
        formula_id: ambientRequirement.fusion.strategy_id, configuration: {direction: 'below'}}}},
  ];
  const rendered = panel._renderSchemaScalar({field_path: '/fact_type', widget: 'choice',
    reference: 'state_producer', choices: [], requirement: ambientRequirement}, '',
  ambientPath, 'fact_type', true, false);
  const options = templates(rendered).flatMap(item => item.values.filter((value, index) =>
    item.strings[index].includes('<option value=')));
  assert.ok(options.includes('fusion_rule:kitchen_dark'));
  assert.ok(!options.includes('kitchen.lux'));
});

test('ONB-2b CA4-230/S7: removed producer still offers HA creation', () => {
  const panel = producerPanel();
  panel._edits = [{operation: 'remove', object_kind: 'sensor', object_id: 'kitchen_lux'}];
  const rendered = panel._renderSchemaScalar({field_path: '/fact_type', widget: 'choice',
    reference: 'state_producer', choices: ['kitchen.lux'], requirement: ambientRequirement}, '',
  ambientPath, 'fact_type', true, false);
  assert.ok(templates(rendered).some(item => item.values.includes('create_from_ha_entity')));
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

test('CA4-209: producer inputs and entities cover every input slot', async () => {
  const panel = producerPanel();
  panel._formSchemas.sensor.templates.push({template_id: 'layer2.environmental.irradiance',
    slot: 'irradiance',
    picker: {domains: ['sensor'], device_classes: ['irradiance']}});
  panel._items.sensor.push({object_id: 'roof_irradiance', definition: {fact_type: 'roof.irradiance',
    where: {scope: 'casa'}, unit: 'W/m²', expected_device_class: 'irradiance'}});
  const requirement = {...ambientRequirement, fusion: {...ambientRequirement.fusion,
    input_slots: ['illuminance', 'irradiance']}};
  panel._startProducerFlow(ambientPath, requirement);
  panel._producerEntities = [
    {entity_id: 'sensor.lux', disabled_by: null, hidden_by: null, entity_category: null,
      device_class: 'illuminance'},
    {entity_id: 'sensor.sun', disabled_by: null, hidden_by: null, entity_category: null,
      device_class: 'irradiance'},
    {entity_id: 'sensor.power', disabled_by: null, hidden_by: null, entity_category: null,
      device_class: 'power'},
  ];
  assert.deepEqual(panel._producerInputs().map(item => item.id), ['kitchen_lux', 'roof_irradiance']);
  assert.deepEqual(panel._producerEntityChoices().map(row => row.entity_id), ['sensor.lux', 'sensor.sun']);
  assert.equal(panel._producerTemplateFor(panel._producerEntities[1]).template_id,
    'layer2.environmental.irradiance');
});
