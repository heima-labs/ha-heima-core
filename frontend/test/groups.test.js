import test from 'node:test';
import assert from 'node:assert/strict';
import {reactionGroupEntries, groupRenameEdits, groupCreateEdits, addMemberDraft,
  groupCommonFields, groupFieldEdits} from '../src/groups.js';
import {setPayloadField} from '../src/forms.js';
import {previewReady} from '../src/change-set.js';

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
  assert.match(markupOf(view), /Café[\s\S]*2 members/);
  panel._groupPageKey = 'café';
  assert.match(markupOf(panel._renderGroupPage()), /a[\s\S]*b/);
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

function savedGroupMember(id, delay = 120, editableFields = null, descriptor = 'lights') {
  const definition = groupPayload();
  definition.reaction_id = id;
  definition.reaction_descriptor_id = descriptor;
  definition.canonical_descriptor_configuration.minimum_delay_seconds = delay;
  definition.canonical_descriptor_configuration.bundle = [{actuator_id: id,
    controlled_channel: 'on_off'}];
  return {object_kind: 'reaction', object_id: id, fingerprint: `fingerprint-${id}`,
    editable_fields: editableFields, definition};
}

function groupPanel(saved) {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  panel.hass = {locale: {language: 'en'}, callWS: async () => ({errors: []})};
  panel._items = {reaction: saved};
  panel._overview = {automations: saved.map(item => member(item.object_id, 'Kitchen lights', 'kitchen'))};
  panel._session = {roles: ['administrator']};
  panel._address = {section: 'automations'};
  panel._groupLabels = {};
  panel._openGroupKey = 'kitchen';
  panel._groupPageKey = 'kitchen';
  panel._errors = [];
  panel._edits = [];
  panel._baseGeneration = 'base';
  panel.requestUpdate = () => {};
  return panel;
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
  assert.match(textOf(panel._renderFormPage()), /kitchen_counter/);
});

test('CA4-219/S1 empty group base ID shows the required error beside its input', async () => {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  panel.hass = {locale: {language: 'en'}};
  panel._draft = {kind: 'reaction', id: '', payload: groupPayload(), groupCreate: true,
    groupBaseId: '', memberNames: []};
  panel._errors = [];
  panel._items = {reaction: [], actuator: []};
  panel._edits = [];
  await panel._stageDraft();
  assert.equal(panel._errors[0].field_path, '/reaction_id');
  assert.match(markupOf(panel._renderFormPage()), /Group base ID[\s\S]*required[\s\S]*<\/label>/i);
});

test('CA4-219/S1 removing middle bundle item keeps the third member name', () => {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  const payload = groupPayload();
  payload.canonical_descriptor_configuration.bundle.push(
    {actuator_id: 'third', controlled_channel: 'on_off'});
  panel._draft = {kind: 'reaction', id: '', payload, groupCreate: true,
    groupBaseId: 'kitchen', memberNames: ['First', 'Second', 'Third']};
  panel._errors = [];
  panel._validateDraft = () => {};
  panel._changeArray('/canonical_descriptor_configuration/bundle', 1);
  assert.deepEqual(panel._draft.memberNames, ['First', 'Third']);
  assert.deepEqual(groupCreateEdits(panel._draft.payload, 'kitchen', new Set(), id => id,
    panel._draft.memberNames).map(edit => edit.payload.display_name), ['First', 'Third']);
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
  panel._session = {roles: ['administrator']};
  panel._overview = {consent_authority: {current_grants: []}};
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

test('CA4-219/S14 promote all skips a member without its own action', async () => {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  const sent = [];
  panel.hass = {locale: {language: 'en'}, callWS: async command => {
    sent.push(command); return {outcome: 'applied'};
  }};
  panel._session = {roles: ['administrator']};
  panel._overview = {consent_authority: {current_grants: []}};
  panel._loadPanelReads = async () => {};
  const members = ['a', 'b', 'c'].map(id => member(id, 'Kitchen', 'kitchen'));
  members[1].mode = 'automatic';
  panel._prepareGroupAction('promote', members);
  assert.equal(panel._pendingAction.commands.length, 2);
  const dialog = markupOf(panel._renderActionDialog());
  assert.match(dialog.match(/<strong>a<\/strong>[\s\S]*?<\/li>/)[0], /Promoting a/);
  assert.match(dialog.match(/<strong>b<\/strong>[\s\S]*?<\/li>/)[0], /Not applicable/);
  assert.doesNotMatch(dialog.match(/<strong>b<\/strong>[\s\S]*?<\/li>/)[0], /Promoting b/);
  await panel._confirmAction();
  assert.deepEqual(sent.map(command => command.reaction_id), ['a', 'c']);
  assert.deepEqual(panel._pendingAction.results.map(result => result.reaction_id), ['a', 'c']);
  assert.doesNotMatch(markupOf(panel._renderActionDialog()).match(/<strong>b<\/strong>[\s\S]*?<\/li>/)[0],
    /role="status"/);
});

test('group disable all skips trial members and shows only not applicable', async () => {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  const sent = [];
  panel.hass = {locale: {language: 'en'}, callWS: async command => {
    sent.push(command); return {outcome: 'applied'};
  }};
  panel._session = {roles: ['administrator']};
  const members = ['a', 'b', 'c'].map(id => member(id, 'Kitchen', 'kitchen', 'automatic'));
  members[1].mode = 'notification_only';
  panel._overview = {automations: members, consent_authority: {current_grants: []}};
  panel._address = {section: 'overview'};
  panel._groupLabels = {};
  panel._errors = [];
  panel._loadPanelReads = async () => {};
  panel._groupPageKey = 'kitchen';
  assert.match(markupOf(panel._renderGroupPage()), /Disable all/);
  panel._prepareGroupAction('disable', members);
  assert.equal(panel._pendingAction.commands.length, 2);
  const dialog = markupOf(panel._renderActionDialog());
  assert.match(dialog.match(/<strong>a<\/strong>[\s\S]*?<\/li>/)[0], /Disabling a/);
  assert.match(dialog.match(/<strong>b<\/strong>[\s\S]*?<\/li>/)[0], /Not applicable/);
  assert.doesNotMatch(dialog.match(/<strong>b<\/strong>[\s\S]*?<\/li>/)[0], /Disabling b/);
  await panel._confirmAction();
  assert.deepEqual(sent.map(command => [command.type, command.reaction_id]), [
    ['heima/v3/reactions/disable', 'a'], ['heima/v3/reactions/disable', 'c']]);
  assert.match(markupOf(panel._renderActionDialog()), /b[\s\S]*Not applicable/);
  assert.deepEqual(panel._pendingAction.results.map(result => result.reaction_id), ['a', 'c']);
  assert.doesNotMatch(markupOf(panel._renderActionDialog()).match(/<strong>b<\/strong>[\s\S]*?<\/li>/)[0],
    /role="status"/);
});

test('admin card offers disable only for active Reaction; resident card does not', () => {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  panel.hass = {locale: {language: 'en'}};
  panel._overview = {consent_authority: {current_grants: []}};
  const active = member('active', null, null, 'automatic');
  const trial = member('trial', null, null);
  panel._session = {roles: ['administrator']};
  assert.match(markupOf(panel._renderAutomationCard(active, true, false, [])), /Disable/);
  assert.doesNotMatch(markupOf(panel._renderAutomationCard(trial, true, false, [])), /Disable/);
  panel._session = {roles: ['resident'], consent_authority: true};
  assert.doesNotMatch(markupOf(panel._renderAutomationCard(active, false, true, [])), /Disable/);
});

test('CA4-219/S15 revoke all includes only resident consented members', async () => {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  const sent = [];
  panel.hass = {locale: {language: 'en'}, callWS: async command => {
    sent.push(command); return {outcome: 'applied'};
  }};
  panel._session = {roles: ['resident'], consent_authority: true};
  const members = ['a', 'b', 'c'].map(id => member(id, 'Kitchen', 'kitchen', 'automatic'));
  members.forEach(item => { item.authority_transition_id = `transition-${item.reaction_id}`; });
  members[2].authority_transition_id = null;
  panel._overview = {automations: members, consent_authority: {current_grants: []}};
  panel._loadPanelReads = async () => {};
  panel._prepareGroupAction('revoke', members);
  assert.equal(panel._pendingAction.commands.length, 2);
  const dialog = markupOf(panel._renderActionDialog());
  assert.match(dialog.match(/<strong>a<\/strong>[\s\S]*?<\/li>/)[0], /Revoking consent stops a/);
  assert.match(dialog.match(/<strong>c<\/strong>[\s\S]*?<\/li>/)[0], /Not applicable/);
  assert.doesNotMatch(dialog.match(/<strong>c<\/strong>[\s\S]*?<\/li>/)[0], /Revoking consent stops c/);
  await panel._confirmAction();
  assert.deepEqual(sent.map(command => command.reaction_id), ['a', 'b']);
  assert.match(markupOf(panel._renderActionDialog()), /c[\s\S]*Not applicable/);
  assert.deepEqual(panel._pendingAction.results.map(result => result.reaction_id), ['a', 'b']);
  assert.doesNotMatch(markupOf(panel._renderActionDialog()).match(/<strong>c<\/strong>[\s\S]*?<\/li>/)[0],
    /role="status"/);
});

test('CA4-219/S2 common delay stages two member-specific replacements', async () => {
  const saved = [savedGroupMember('a'), savedGroupMember('b')];
  const panel = groupPanel(saved);
  const requests = [];
  panel.hass.callWS = async request => { requests.push(request); return {errors: []}; };
  await panel._stageGroupField({members: panel._overview.automations},
    '/canonical_descriptor_configuration/minimum_delay_seconds', '180');
  assert.equal(requests.length, 2);
  assert.equal(requests[1].change_set.edits.length, 2);
  assert.deepEqual(panel._edits.map(edit => [edit.operation, edit.object_id,
    edit.expected_fingerprint, edit.payload.canonical_descriptor_configuration.minimum_delay_seconds]), [
    ['replace', 'a', 'fingerprint-a', 180], ['replace', 'b', 'fingerprint-b', 180]]);
  assert.deepEqual(panel._edits.map(edit => edit.payload.canonical_descriptor_configuration.bundle[0].actuator_id),
    ['a', 'b']);
  assert.deepEqual(panel._edits.map(edit => edit.payload.canonical_descriptor_configuration.guard_profile_id),
    ['home', 'home']);
  assert.equal(groupCommonFields(saved, panel._edits).find(field =>
    field.path.endsWith('/minimum_delay_seconds')).value, 180);
});

test('CA4-219/S2 group subject room edit syncs each member trigger where', () => {
  const saved = [savedGroupMember('a'), savedGroupMember('b')];
  for (const item of saved) {
    item.definition.canonical_descriptor_configuration.trigger.where =
      structuredClone(item.definition.subject);
  }
  const path = '/subject/room_id';
  const edits = groupFieldEdits(saved, [], path, 'living');
  assert.deepEqual(edits.map(edit => edit.payload),
    saved.map(item => setPayloadField(item.definition, path, 'living')));
  assert.deepEqual(edits.map(edit => edit.payload.canonical_descriptor_configuration.trigger.where.room_id),
    ['living', 'living']);
});

test('CA4-219/S2 group timing path set matches each single-form edit', () => {
  const saved = [savedGroupMember('a'), savedGroupMember('b')];
  for (const item of saved) {
    const config = item.definition.canonical_descriptor_configuration;
    config.timing_path_id = null;
    delete config.minimum_delay_seconds;
    config.maximum_delay_seconds = 300;
    config.trigger.from_value = 'absent';
    config.trigger.to_value = 'present';
  }
  const path = '/canonical_descriptor_configuration/timing_path_id';
  const edits = groupFieldEdits(saved, [], path, 'room_vacancy_return_delay');
  assert.deepEqual(edits.map(edit => edit.payload),
    saved.map(item => setPayloadField(item.definition, path, 'room_vacancy_return_delay')));
  assert.deepEqual(edits.map(edit => [edit.payload.canonical_descriptor_configuration.minimum_delay_seconds,
    edit.payload.canonical_descriptor_configuration.seed_delay_seconds,
    edit.payload.canonical_descriptor_configuration.trigger.from_value,
    edit.payload.canonical_descriptor_configuration.trigger.to_value]), [
    [null, null, 'present', 'absent'], [null, null, 'present', 'absent']]);
});

test('CA4-219/S2 group timing path clear removes each member delay fields', () => {
  const saved = [savedGroupMember('a'), savedGroupMember('b')];
  for (const item of saved) {
    const config = item.definition.canonical_descriptor_configuration;
    config.timing_path_id = 'room_vacancy_return_delay';
    config.seed_delay_seconds = 60;
    config.maximum_delay_seconds = 300;
  }
  const path = '/canonical_descriptor_configuration/timing_path_id';
  const edits = groupFieldEdits(saved, [], path, '');
  assert.deepEqual(edits.map(edit => edit.payload),
    saved.map(item => setPayloadField(item.definition, path, '')));
  for (const edit of edits) {
    assert.equal('minimum_delay_seconds' in edit.payload.canonical_descriptor_configuration, false);
    assert.equal('seed_delay_seconds' in edit.payload.canonical_descriptor_configuration, false);
  }
});

test('CA4-219/S2 group stages a field present in both staged replacements', async () => {
  const saved = [savedGroupMember('a'), savedGroupMember('b')];
  const panel = groupPanel(saved);
  panel._edits = saved.map(item => ({owner_layer: 'layer5', object_kind: 'reaction',
    object_id: item.object_id, operation: 'replace', expected_fingerprint: item.fingerprint,
    payload: {...structuredClone(item.definition), canonical_descriptor_configuration: {
      ...structuredClone(item.definition.canonical_descriptor_configuration), timing_path_id: null}}}));
  await panel._stageGroupField({members: panel._overview.automations},
    '/canonical_descriptor_configuration/timing_path_id', 'room_vacancy_return_delay');
  assert.deepEqual(panel._edits.map(edit =>
    edit.payload.canonical_descriptor_configuration.timing_path_id),
  ['room_vacancy_return_delay', 'room_vacancy_return_delay']);
});

test('CA4-219/S2 group form field input routes to group staging', async () => {
  const panel = groupPanel([savedGroupMember('a'), savedGroupMember('b')]);
  const requests = [];
  panel.hass.callWS = async request => { requests.push(request); return {errors: []}; };
  panel._setField('/canonical_descriptor_configuration/minimum_delay_seconds', '180');
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(requests.length, 2);
  assert.deepEqual(panel._edits.map(edit => edit.payload.canonical_descriptor_configuration.minimum_delay_seconds),
    [180, 180]);
});

test('CA4-219/S2 change set names each replaced Reaction and shows per-row no-field status', () => {
  const panel = groupPanel([savedGroupMember('a'), savedGroupMember('b')]);
  panel._edits = ['a', 'b'].map((object_id, index) => ({object_kind: 'reaction', object_id,
    operation: 'replace', payload: {display_name: `Reaction ${index + 1}`}}));
  panel._edits.push({object_kind: 'reaction', object_id: 'c', operation: 'adopt',
    payload: {display_name: 'Adopted reaction'}});
  panel._conflicts = [];
  panel._preview = {errors: [], impact: {entries: []}, changes: ['a', 'b'].map(object_id =>
    ({object_kind: 'reaction', object_id, operation: 'replace', fields: []}))};
  panel._showChanges = true;
  panel._changeGroups = [{id: 'adoptions', type: 'adoptions', editKeys: panel._edits.map(edit =>
    `${edit.owner_layer}\0${edit.object_kind}\0${edit.object_id}`), rowEdits: []}];
  const rendered = textOf(panel._renderChangeSetPage());
  assert.match(rendered, /Effects on the house/);
  assert.match(rendered, /Blocking errors/);
  assert.doesNotMatch(rendered, /What changes/);
  assert.equal((rendered.match(/Reaction [12] returns to trial/g) || []).length, 2);
  assert.doesNotMatch(rendered, /Adopted reaction returns to trial/);
  assert.equal((rendered.match(/No field changes/g) || []).length, 2);
});

test('CA4-247/S27 change set shows overlap and keeps Apply enabled', () => {
  const panel = groupPanel([savedGroupMember('a'), savedGroupMember('b')]);
  panel._edits = [{owner_layer: 'layer5', object_kind: 'reaction', object_id: 'a',
    operation: 'replace', payload: {display_name: 'First'}}];
  panel._conflicts = [];
  panel._preview = {errors: [], warnings: [{owner_layer: 'layer5', object_kind: 'reaction',
    object_id: 'a', field_path: '/canonical_envelope', code: 'overlap',
    params: {reference_kind: 'reaction', reference_id: 'b'}}],
  impact: {entries: []}, changes: []};
  panel._showChanges = true;
  const rendered = markupOf(panel._renderChangeSetPage());
  assert.match(rendered, /First and kitchen can act on the same light at the same moment/);
  assert.match(rendered, /Heima then blocks both/);
  assert.match(rendered, /First<\/ha-button>[\s\S]*kitchen<\/ha-button>/);
  assert.equal(previewReady(panel._preview), true);
});

test('NAV-4-FIX2: no-field status waits for a matching preview row and covers one edit', () => {
  const panel = groupPanel([savedGroupMember('a')]);
  panel._edits = [{owner_layer: 'layer5', object_kind: 'reaction', object_id: 'a', operation: 'replace',
    payload: {display_name: 'Kitchen light'}}];
  panel._conflicts = [];
  panel._showChanges = true;
  panel._changeGroups = [{id: 'one', type: 'object', editKeys: [
    'layer5\0reaction\0a'], rowEdits: []}];
  assert.doesNotMatch(textOf(panel._renderChangeSetPage()), /No field changes/);
  panel._preview = {errors: [], impact: {entries: []}, changes: []};
  assert.doesNotMatch(textOf(panel._renderChangeSetPage()), /No field changes/);
  panel._preview.changes = [{object_kind: 'reaction', object_id: 'a', fields: []}];
  assert.match(textOf(panel._renderChangeSetPage()), /No field changes/);
});

test('CA4-219/S5 different delay values show a blank common input', () => {
  const saved = [savedGroupMember('a', 120), savedGroupMember('b', 180)];
  const fields = groupCommonFields(saved);
  assert.equal(fields.find(field => field.path.endsWith('/minimum_delay_seconds')).different, true);
  assert.equal(fields.find(field => field.path.endsWith('/guard_profile_id')).different, false);
  const panel = groupPanel(saved);
  const markup = markupOf(panel._renderGroupPage());
  assert.match(markup, /Different values/);
  assert.doesNotMatch(markup, /<ha-input[^>]*value="120"/);
});

test('CA4-219/S7 editable_fields makes one member read-only for delay', async () => {
  const saved = [savedGroupMember('a'), savedGroupMember('b', 120,
    ['/canonical_descriptor_configuration/guard_profile_id'])];
  const delay = groupCommonFields(saved).find(field => field.path.endsWith('/minimum_delay_seconds'));
  assert.deepEqual(delay.readonlyMemberIds, ['b']);
  const panel = groupPanel(saved);
  assert.match(markupOf(panel._renderGroupPage()), /Read-only for b/);
  const group = {members: panel._overview.automations};
  await panel._stageGroupField(group, delay.path, '180');
  assert.deepEqual(panel._edits.map(edit => edit.object_id), ['a']);
  await panel._stageGroupField(group, '/canonical_descriptor_configuration/guard_profile_id', 'other');
  assert.deepEqual(panel._edits.map(edit => edit.object_id), ['a', 'b']);
});

test('CA4-219/S8 mixed descriptors show no common-field form', () => {
  const saved = [savedGroupMember('a'), savedGroupMember('b', 120, null, 'other')];
  assert.equal(groupCommonFields(saved), null);
  assert.doesNotMatch(markupOf(groupPanel(saved)._renderGroupPage()),
    /Edit common fields/);
});

test('CA4-219/S9 second-member validation failure stages nothing and binds its error', async () => {
  const panel = groupPanel([savedGroupMember('a'), savedGroupMember('b')]);
  let count = 0;
  panel.hass.callWS = async request => {
    count += 1;
    return {errors: count === 2 ? [{object_kind: 'reaction', object_id: request.edit.object_id,
      field_path: '/canonical_descriptor_configuration/minimum_delay_seconds',
      code: 'out_of_range', params: {min: 0, max: 120}}] : []};
  };
  await panel._stageGroupField({members: panel._overview.automations},
    '/canonical_descriptor_configuration/minimum_delay_seconds', '180');
  assert.deepEqual(panel._edits, []);
  assert.equal(panel._errors[0].object_id, 'b');
  assert.match(markupOf(panel._renderGroupPage()), /b[\s\S]*out of range/i);
});

test('CA4-219/S2 staged rename survives replace and staged remove is skipped', () => {
  const saved = [savedGroupMember('a'), savedGroupMember('b'), savedGroupMember('c')];
  const staged = [
    {object_kind: 'reaction', object_id: 'a', operation: 'rename',
      payload: {display_name: 'Renamed', group_label: 'New group'}},
    {object_kind: 'reaction', object_id: 'c', operation: 'remove', payload: null},
  ];
  const edits = groupFieldEdits(saved, staged,
    '/canonical_descriptor_configuration/minimum_delay_seconds', '180');
  assert.deepEqual(edits.map(edit => edit.object_id), ['a', 'b']);
  assert.deepEqual([edits[0].payload.display_name, edits[0].payload.group_label],
    ['Renamed', 'New group']);
});

test('CA4-219/S2 staged replace keeps its earlier member-specific field', () => {
  const saved = [savedGroupMember('a'), savedGroupMember('b')];
  const earlier = structuredClone(saved[0].definition);
  earlier.canonical_descriptor_configuration.guard_profile_id = 'staged_guard';
  const edits = groupFieldEdits(saved, [{object_kind: 'reaction', object_id: 'a',
    operation: 'replace', payload: earlier}],
  '/canonical_descriptor_configuration/minimum_delay_seconds', '180');
  assert.deepEqual(edits.map(edit => edit.payload.canonical_descriptor_configuration.guard_profile_id),
    ['staged_guard', 'home']);
});
