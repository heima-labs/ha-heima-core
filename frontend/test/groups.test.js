import test from 'node:test';
import assert from 'node:assert/strict';
import {reactionGroupEntries, groupRenameEdits} from '../src/groups.js';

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
