import test from 'node:test';
import assert from 'node:assert/strict';
import {parseAddress} from '../src/addresses.js';
import en from '../locales/en.json' with {type: 'json'};
import it from '../locales/it.json' with {type: 'json'};

globalThis.HTMLElement = class {};
const values = new Map();
const storage = {
  getItem: key => values.get(key) ?? null,
  setItem: (key, value) => values.set(key, value),
  removeItem: key => values.delete(key),
};
globalThis.window = {sessionStorage: storage,
  location: {href: 'http://localhost/heima/automations/goal?room=kitchen&step=conditions'},
  history: {replaceState: () => {}, pushState: () => {}}};
globalThis.customElements = {define: (_name, component) => { globalThis.HeimaPanel = component; }};
await import('../src/panel.js');

function markup(value) {
  if (Array.isArray(value)) return value.map(markup).join('');
  if (value?.strings && value?.values) return value.strings.map((part, index) =>
    part + markup(value.values[index])).join('');
  return value == null ? '' : String(value);
}

function panel(calls = []) {
  const instance = Object.create(globalThis.HeimaPanel.prototype);
  instance.hass = {user: {id: 'alice'}, locale: {language: 'en'}, states: {},
    callWS: async message => {
      calls.push(message);
      if (message.type === 'heima/v3/session') return {roles: ['administrator']};
      if (message.type === 'heima/v3/change_set/validate_edit') return {errors: []};
      if (message.type === 'heima/v3/objects/list') return {
        composed_generation_id: 'g2', objects: []};
      if (message.type === 'heima/v3/suggestions/list') return {
        composed_generation_id: 'g2', suggestions: []};
      if (message.type === 'heima/v3/goals/list') return {goals: [], staged_reactions: []};
      if (message.type === 'heima/v3/reactions/descriptors') return {descriptors: []};
      if (message.type === 'heima/v3/forms/schema') return {object_kind: message.object_kind,
        fields: []};
      return {};
    }};
  instance._address = parseAddress(window.location.href);
  instance._session = null;
  instance._sessionRecordRestored = false;
  instance._lastSessionRecord = undefined;
  instance._loading = false;
  instance._edits = [];
  instance._baseGeneration = undefined;
  instance._changeGroups = [];
  instance._changeGroupSerial = 0;
  instance._openGoalDraft = null;
  instance._draft = null;
  instance._draftNeeds = [];
  instance._goalStep = 0;
  instance._nestedStack = [];
  instance._items = {};
  instance._errors = [];
  instance._conflicts = [];
  instance._loadSerial = 0;
  instance._needSerial = 0;
  instance._showDismissed = false;
  instance._syncHaControls = () => {};
  instance._loadGoals = () => {};
  instance._isFirstStartPeopleStep = () => false;
  instance.requestUpdate = () => {};
  return instance;
}

const edit = id => ({object_kind: 'sensor', object_id: id, operation: 'add',
  payload: {sensor_id: id}});
const draft = (otherAutomation = false) => ({kind: 'reaction', goalLabel: 'Light',
  otherAutomation, payload: {subject: {scope: 'room', room_id: 'kitchen'}},
  stagedEditKeys: []});

async function savedInstance({edits = [edit('one')], goal = draft(), step = 2} = {}) {
  values.clear();
  window.sessionStorage = storage;
  const first = panel();
  first._sessionRecordRestored = true;
  first._baseGeneration = 'g1';
  first._edits = edits;
  first._changeGroups = [{id: 'changes-3', type: 'goal', editKeys: ['sensor:one']}];
  first._openGoalDraft = goal;
  first._goalStep = step;
  first.updated(new Map());
  assert.equal(values.size, 1);
  return first;
}

test('CA4-251/S1: edits and Conditions goal draft survive reload and validate again', async () => {
  await savedInstance({edits: [edit('one'), edit('two')]});
  const calls = [];
  const next = panel(calls);
  const callWS = next.hass.callWS;
  next.hass.callWS = async message => message.type === 'heima/v3/change_set/validate_edit' &&
    message.edit.object_id === 'one' ? (calls.push(message), {errors: [{object_kind: 'sensor',
      object_id: 'one', field_path: '/sensor_id', code: 'required', params: {}}]})
    : callWS(message);
  await next._loadSession();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(next._edits.length, 2);
  assert.equal(next._changeGroups[0].id, 'changes-3');
  assert.equal(next._draft.goalLabel, 'Light');
  assert.equal(next._goalStepTokens()[next._goalStep], 'conditions');
  assert.match(markup(next._renderChangesLink()), /Review changes \(2\)/);
  assert.deepEqual(calls.filter(call => call.type === 'heima/v3/change_set/validate_edit')
    .map(call => call.edit.object_id), ['one', 'two']);
  assert.equal(next._errors[0].field_path, '/sensor_id');
});

test('CA4-251/S2: stale base survives object load and preview conflict rebases', async () => {
  await savedInstance({goal: null});
  const calls = [];
  const next = panel(calls);
  await next._loadSession();
  await next._loadObjects();
  assert.equal(next._baseGeneration, 'g1');
  next._busyChange = false;
  next._rebaseChanges = async () => { next.rebased = true; };
  next.hass.callWS = async message => {
    if (message.type === 'heima/v3/change_set/preview') throw {code: 'conflict'};
    return {composed_generation_id: 'g2', objects: []};
  };
  await next._previewChanges();
  assert.equal(next.rebased, true);
});

test('CA4-251/S3: changed bundle discards record and shows notice once', async () => {
  await savedInstance();
  const key = [...values.keys()][0];
  values.set(key, values.get(key).replace('"panelBundleId":"test"',
    '"panelBundleId":"old"'));
  const next = panel();
  await next._loadSession();
  assert.equal(values.size, 0);
  assert.equal(next._toast, en.session_reload_discarded);
  next._restoreSessionRecord();
  assert.equal(next._toast, en.session_reload_discarded);
});

test('CA4-251/S4: different HA user discards changes', async () => {
  await savedInstance();
  const next = panel();
  next.hass.user.id = 'bob';
  await next._loadSession();
  assert.deepEqual(next._edits, []);
  assert.equal(values.size, 0);
});

test('CA4-251/S5: storage read and write errors leave staging usable', async () => {
  values.clear();
  window.sessionStorage = {getItem: () => { throw Error('read'); },
    setItem: () => { throw Error('write'); }, removeItem: () => { throw Error('remove'); }};
  const next = panel();
  await next._loadSession();
  next._edits = [edit('one')];
  next.updated(new Map());
  assert.equal(next._edits.length, 1);
  window.sessionStorage = storage;
});

test('CA4-251/S6: nested form is lost while its goal step reopens', async () => {
  const first = await savedInstance();
  window.location.href = 'http://localhost/heima/automations/goal?room=kitchen&step=turn_on';
  first._nestedStack = [{type: 'device', consumer: first._openGoalDraft,
    form: {kind: 'sensor', secret: 'unsaved'}}];
  first.updated(new Map());
  const next = panel();
  next._goalNeedMember = () => ({action_intent: 'turn_on', actuator_id: 'light'});
  const callWS = next.hass.callWS;
  next.hass.callWS = async message => message.type === 'heima/v3/goals/list'
    ? {goals: [], staged_reactions: [{reaction_id: undefined, needs: [{kind: 'channel'}]}]}
    : callWS(message);
  await next._loadSession();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(next._goalStepTokens()[next._goalStep], 'turn_on');
  assert.deepEqual(next._nestedStack, []);
  assert.equal(next._deviceFlow, undefined);
});

test('CA4-251/S7: successful apply removes stored record', async () => {
  await savedInstance({goal: null});
  const next = panel();
  await next._loadSession();
  next._preview = {impact_fingerprint: 'fingerprint', impact: {entries: []}, errors: []};
  next._busyChange = false;
  next._navigate = () => {};
  next._showToast = () => {};
  next._loadSession = async () => {};
  next._loadObjects = async () => {};
  next._loadSetupProgress = async () => {};
  next._loadPanelReads = async () => {};
  next.hass.callWS = async () => ({});
  await next._applyChanges();
  next.updated(new Map());
  assert.equal(values.size, 0);
});

test('CA4-251/S9: malformed record is removed', async () => {
  values.clear();
  values.set('heima:v3:panel:session', '{broken');
  const next = panel();
  await next._loadSession();
  assert.equal(values.size, 0);
  assert.deepEqual(next._edits, []);
});

test('CA4-251/S10: unstaged other automation draft reopens at Settings', async () => {
  window.location.href = 'http://localhost/heima/automations/goal?room=kitchen&step=settings';
  await savedInstance({edits: [], goal: draft(true), step: 1});
  const next = panel();
  await next._loadSession();
  assert.equal(next._edits.length, 0);
  assert.equal(next._draft.otherAutomation, true);
  assert.equal(next._goalStepTokens()[next._goalStep], 'settings');
  assert.equal(values.size, 1);
});

test('CA4-251/S3: discard notice has both locale strings', () => {
  assert.equal(en.session_reload_discarded,
    'Unapplied changes from before the reload were discarded.');
  assert.equal(it.session_reload_discarded,
    'Le modifiche non applicate prima del ricaricamento sono state scartate.');
});
