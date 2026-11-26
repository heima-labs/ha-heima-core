import test from 'node:test';
import assert from 'node:assert/strict';
import {reactionGroupEntries, groupRenameEdits, groupCreateEdits, addMemberDraft} from '../src/groups.js';

globalThis.HTMLElement = class {};
globalThis.window = {location: {href: 'http://localhost/heima/automations'}};
globalThis.customElements = {define: (_name, component) => { globalThis.HeimaPanel = component; }};
await import('../src/panel.js');

function textOf(value) {
  if (Array.isArray(value)) return value.map(textOf).join(' ');
  if (value?.strings && value?.values) return value.values.map(textOf).join(' ');
  return typeof value === 'string' || typeof value === 'number' ? String(value) : '';
}

function markupOf(value) {
  if (Array.isArray(value)) return value.map(markupOf).join('');
  if (value?.strings && value?.values) return value.strings.map((part, index) =>
    part + markupOf(value.values[index])).join('');
  return typeof value === 'string' || typeof value === 'number' ? String(value) : '';
}

function member(id, groupLabel, groupKey, mode = 'notification_only') {
  return {reaction_id: id, display_name: id, group_label: groupLabel, group_key: groupKey,
    mode, configuration_generation_id: `generation-${id}`, authority_transition_id: null};
}

test('backend normalized labels form one entry that opens to independent members', () => {
  const items = [member('a', ' Café ', 'café'), member('b', 'CAFE\u0301', 'café'),
    member('c', null, null)];
  const entries = reactionGroupEntries(items);
  assert.deepEqual(entries.map(entry => entry.members.map(item => item.reaction_id)),
    [['a', 'b'], ['c']]);
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  panel.hass = {locale: {language: 'en'}};
  panel._session = {roles: ['administrator']};
  panel._address = {section: 'automations'};
  panel._overview = {automations: items};
  panel._groupLabels = {};
  panel._errors = [];
  const view = panel._renderAutomations(['administrator']);
  assert.match(markupOf(view), /<details><summary>/);
  assert.match(markupOf(view), /Café[\s\S]*2 members[\s\S]*a[\s\S]*b[\s\S]*c/);
});

test('group rename expands to one two-field metadata edit per member', () => {
  const saved = ['a', 'b'].map(id => ({object_id: id, fingerprint: `fingerprint-${id}`,
    definition: {display_name: id === 'a' ? 'First' : null, group_label: 'Old'}}));
  const edits = groupRenameEdits(saved, 'New');
  assert.deepEqual(edits.map(edit => edit.payload), [
    {display_name: 'First', group_label: 'New'},
    {display_name: null, group_label: 'New'},
  ]);
  assert.deepEqual(edits.map(edit => edit.operation), ['rename', 'rename']);
  assert.deepEqual(edits.map(edit => edit.expected_fingerprint),
    ['fingerprint-a', 'fingerprint-b']);
});

test('CA4-219/S4 panel stages one validated rename per group member', async () => {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  const saved = ['a', 'b'].map(id => ({object_id: id, fingerprint: `fingerprint-${id}`,
    definition: {display_name: id, group_label: 'Old'}}));
  const requests = [];
  panel.hass = {callWS: async request => { requests.push(request); return {errors: []}; }};
  panel._items = {reaction: saved};
  panel._groupLabels = {old: 'New'};
  panel._baseGeneration = 'base';
  panel._edits = [];
  panel.requestUpdate = () => {};
  await panel._stageGroupRename({key: 'old', label: 'Old', members: [
    member('a', 'Old', 'old'), member('b', 'Old', 'old')]});
  assert.equal(requests.length, 2);
  assert.deepEqual(panel._edits.map(edit => edit.payload.group_label), ['New', 'New']);
  assert.equal(requests[1].change_set.edits.length, 2);
});

function groupPayload() {
  return {reaction_id: '', reaction_descriptor_id: 'lights', reaction_descriptor_version: '1',
    display_name: null, group_label: 'Kitchen lights', subject: {scope: 'room', room_id: 'kitchen'},
    canonical_descriptor_configuration: {trigger: {kind: 'state_transition'},
      guard_profile_id: 'home', bundle: [
        {actuator_id: 'ceiling', controlled_channel: 'on_off'},
        {actuator_id: 'counter', controlled_channel: 'on_off'}]}};
}

test('CA4-219/S1 group create stages one add per member with unique ids and names', async () => {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  panel.hass = {locale: {language: 'en'}, callWS: async request => {
    requests.push(request); return {errors: []}; }};
  const requests = [];
  panel._draft = {kind: 'reaction', id: '', payload: groupPayload(), groupCreate: true,
    groupBaseId: 'kitchen', memberNames: []};
  panel._items = {reaction: [{object_id: 'kitchen_ceiling'}], actuator: [
    {object_id: 'ceiling', definition: {display_name: 'Ceiling light'}},
    {object_id: 'counter', definition: {display_name: 'Counter light'}}]};
  panel._edits = [];
  panel._baseGeneration = 'base';
  panel.requestUpdate = () => {};
  await panel._stageDraft();
  assert.deepEqual(panel._edits.map(edit => edit.object_id),
    ['kitchen_ceiling_2', 'kitchen_counter']);
  assert.deepEqual(panel._edits.map(edit => edit.payload.display_name),
    ['Kitchen lights · Ceiling light', 'Kitchen lights · Counter light']);
  assert.deepEqual(panel._edits.map(edit => edit.payload.group_label),
    ['Kitchen lights', 'Kitchen lights']);
  assert.deepEqual(panel._edits.map(edit => edit.payload.canonical_descriptor_configuration.bundle.length),
    [1, 1]);
  assert.deepEqual(panel._edits.map(edit => edit.payload.canonical_descriptor_configuration.trigger),
    [{kind: 'state_transition'}, {kind: 'state_transition'}]);
  assert.equal(requests[1].change_set.edits.length, 2);
  const named = groupCreateEdits(groupPayload(), 'kitchen', new Set(), id => id,
    ['Main lights', 'Counter lights']);
  assert.deepEqual(named.map(edit => edit.payload.display_name), ['Main lights', 'Counter lights']);
});

test('CA4-219/S1 second-member validation error stages nothing and retains member id', async () => {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  let count = 0;
  panel.hass = {locale: {language: 'en'}, callWS: async request => {
    count += 1;
    return {errors: count === 2 ? [{object_kind: 'reaction', object_id: request.edit.object_id,
      field_path: '/canonical_descriptor_configuration/bundle/0/actuator_id',
      code: 'unknown_reference', params: {}}] : []}; }};
  panel._draft = {kind: 'reaction', id: '', payload: groupPayload(), groupCreate: true,
    groupBaseId: 'kitchen', memberNames: []};
  panel._items = {reaction: [], actuator: []};
  panel._edits = [];
  panel._baseGeneration = 'base';
  await panel._stageDraft();
  assert.deepEqual(panel._edits, []);
  assert.equal(panel._errors[0].object_id, 'kitchen_counter');
  assert.match(textOf(panel._renderInspector()), /kitchen_counter/);
});

test('CA4-219/S6 removing a group member stages only its remove', async () => {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  const saved = ['a', 'b'].map(id => ({object_kind: 'reaction', object_id: id,
    fingerprint: `fingerprint-${id}`, definition: {}}));
  panel._selected = saved[0];
  panel._items = {reaction: saved};
  panel._edits = [];
  panel._baseGeneration = 'base';
  panel.hass = {callWS: async () => ({errors: []})};
  panel.requestUpdate = () => {};
  await panel._stageRemove(saved[1]);
  assert.deepEqual(panel._edits.map(edit => [edit.object_id, edit.operation]), [['b', 'remove']]);
});

test('CA4-219/S6 add member uses first editable member and hides mixed-descriptor action', () => {
  const saved = ['a', 'b'].map((id, index) => ({object_id: id,
    editable_fields: index ? null : ['/group_label'],
    definition: {...groupPayload(), reaction_id: id,
      canonical_descriptor_configuration: {...groupPayload().canonical_descriptor_configuration,
        bundle: [{actuator_id: index ? 'counter' : 'ceiling'}]}}}));
  const draft = addMemberDraft(saved);
  assert.equal(draft.reaction_id, '');
  assert.equal(draft.display_name, null);
  assert.equal(draft.group_label, 'Kitchen lights');
  assert.equal(draft.canonical_descriptor_configuration.bundle[0].actuator_id, '');
  assert.equal(draft.canonical_descriptor_configuration.bundle.length, 1);
  assert.equal(addMemberDraft(saved.map(item => ({...item, editable_fields: ['/group_label']}))), null);
  assert.equal(addMemberDraft([saved[0], {...saved[1], definition:
    {...saved[1].definition, reaction_descriptor_id: 'other'}}]), null);
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  panel.hass = {locale: {language: 'en'}};
  panel._session = {roles: ['administrator']};
  panel._address = {section: 'automations'};
  panel._overview = {automations: [member('a', 'Kitchen lights', 'kitchen'),
    member('b', 'Kitchen lights', 'kitchen')]};
  panel._items = {reaction: [saved[0], {...saved[1], definition:
    {...saved[1].definition, reaction_descriptor_id: 'other'}}]};
  panel._errors = [];
  panel._groupLabels = {};
  assert.doesNotMatch(markupOf(panel._renderAutomations(['administrator'])), /Add member/);
});

test('CA4-219/S6 add member opens an ordinary single-Reaction draft', async () => {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  const source = {object_id: 'a', editable_fields: null, definition: {...groupPayload(),
    reaction_id: 'a', canonical_descriptor_configuration: {
      ...groupPayload().canonical_descriptor_configuration,
      bundle: [{actuator_id: 'ceiling', controlled_channel: 'on_off'}]}}};
  panel._items = {reaction: [source]};
  panel._descriptors = [{reaction_descriptor_id: 'lights', version: '1'}];
  panel._edits = [];
  panel._baseGeneration = 'base';
  panel._revealDraft = () => {};
  panel.hass = {callWS: async () => ({errors: []})};
  panel.requestUpdate = () => {};
  panel._startGroupMember({members: [member('a', 'Kitchen lights', 'kitchen')]});
  assert.equal(panel._draft.groupCreate, undefined);
  assert.equal(panel._draft.payload.canonical_descriptor_configuration.bundle[0].actuator_id, '');
  panel._draft.payload.reaction_id = 'kitchen_new';
  panel._draft.payload.canonical_descriptor_configuration.bundle[0].actuator_id = 'counter';
  await panel._stageDraft();
  assert.deepEqual(panel._edits.map(edit => [edit.object_id, edit.operation]),
    [['kitchen_new', 'add']]);
});

test('member joins and leaves with a metadata-only rename', async () => {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  panel._address = {type: 'reaction'};
  panel._selected = {object_id: 'a', fingerprint: 'current',
    definition: {display_name: 'First', group_label: null}};
  panel._renameName = 'First';
  panel._renameGroup = 'Kitchen';
  panel._edits = [];
  panel._baseGeneration = 'base';
  panel.hass = {callWS: async () => ({errors: []})};
  panel.requestUpdate = () => {};
  await panel._stageReactionRename();
  assert.deepEqual(panel._edits[0].payload, {display_name: 'First', group_label: 'Kitchen'});
  panel._renameGroup = '';
  await panel._stageReactionRename();
  assert.deepEqual(panel._edits[0].payload, {display_name: 'First', group_label: null});
});

test('CA4-219/S10 group action reports each member after partial failure', async () => {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  panel.hass = {locale: {language: 'en'}, callWS: async command => {
    if (command.reaction_id === 'b') return {outcome: 'rejected', rejection_codes: ['consent_missing']};
    return {outcome: 'applied'};
  }};
  panel._loadPanelReads = async () => {};
  panel._busyAction = false;
  const members = ['a', 'b', 'c'].map(id => member(id, 'Kitchen', 'kitchen'));
  panel._prepareGroupAction('promote', members);
  assert.equal(panel._pendingAction.commands.length, 3);
  await panel._confirmAction();
  assert.deepEqual(panel._pendingAction.results.map(result =>
    [result.reaction_id, result.outcome, result.code]), [
    ['a', 'applied', ''], ['b', 'rejected', 'consent_missing'], ['c', 'applied', ''],
  ]);
  assert.match(textOf(panel._renderActionDialog()), /a.*applied.*b.*rejected consent_missing.*c.*applied/);
});
