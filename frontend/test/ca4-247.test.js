import test from 'node:test';
import assert from 'node:assert/strict';
import {ROUTINE} from './fixtures/ca4-247.js';

globalThis.HTMLElement = class {};
globalThis.window = {location: {href: 'http://localhost/heima/automations'}};
globalThis.customElements = {define: (_name, component) => { globalThis.HeimaPanel = component; }};
await import('../src/panel.js');

function markup(value) {
  if (Array.isArray(value)) return value.map(markup).join('');
  if (value?.strings && value?.values) return value.strings.map((part, index) =>
    part + markup(value.values[index])).join('');
  return typeof value === 'string' || typeof value === 'number' ? String(value) : '';
}

function panel(source = ROUTINE) {
  const instance = Object.create(globalThis.HeimaPanel.prototype);
  instance.hass = {locale: {language: 'en'}, callWS: async () => ({errors: []})};
  instance._descriptors = [ROUTINE.descriptor];
  instance._items = {reaction: [source], sensor: []};
  instance._edits = [];
  instance._errors = [];
  instance._baseGeneration = 'base';
  instance._newChangeGroup = () => 'variant';
  instance._revealDraft = () => {};
  instance._loadDraftNeed = () => {};
  instance._validateDraft = () => {};
  instance._syncGroupChoice = () => {};
  instance._draftGroupId = () => {};
  instance._rememberGoalEdit = () => {};
  instance._recordChangeGroup = () => {};
  instance.requestUpdate = () => {};
  return instance;
}

test('CA4-247/S19 Add variant stages complementary source replace and named add', async () => {
  const view = panel();
  view._startVariant(ROUTINE);
  view._setVariantAxis('quiet_hours');
  view._setWhen('quiet_hours', 'true');
  assert.equal(view._draft.payload.display_name, 'Kitchen lights · Only during quiet hours');
  await view._stageDraft();
  assert.deepEqual(view._edits.map(edit => edit.operation), ['replace', 'add']);
  assert.deepEqual(view._edits.map(edit => edit.payload.canonical_descriptor_configuration
    .canonical_envelope.supported_cells[0].axis_values[0].value), [false, true]);
  assert.deepEqual(view._edits.map(edit => edit.payload.group_label),
    ['Kitchen lights', 'Kitchen lights']);
  assert.equal(view._edits[0].payload.canonical_descriptor_configuration.guard_profile_id,
    view._edits[1].payload.canonical_descriptor_configuration.guard_profile_id);
});

test('CA4-247/S20 unchecked source replacement uses rename and shows preview warning at When', async () => {
  const view = panel();
  view._startVariant(ROUTINE);
  view._setVariantAxis('quiet_hours');
  view._setWhen('quiet_hours', 'true');
  view._draft.variantReplaceSource = false;
  await view._stageDraft();
  assert.deepEqual(view._edits.map(edit => edit.operation), ['rename', 'add']);
  view._draft = {kind: 'reaction', payload: view._edits[1].payload,
    descriptor: ROUTINE.descriptor};
  view._preview = {warnings: [{object_kind: 'reaction', object_id: view._draft.payload.reaction_id,
    field_path: '/canonical_envelope', code: 'overlap', params: {reference_kind: 'reaction',
      reference_id: 'kitchen'}}]};
  assert.match(markup(view._renderWhen()), /When[\s\S]*can act on the same light/);
});

test('CA4-247/S21 missing quiet-hours producer blocks goal Conditions and offers creation', () => {
  const view = panel();
  view._startVariant(ROUTINE);
  view._setVariantAxis('quiet_hours');
  view._setWhen('quiet_hours', 'true');
  view._draft.guardCapabilities = {required: []};
  view._draft.conditionsProfile = {bindings: []};
  assert.equal(view._goalConditionsDone(), false);
  assert.match(markup(view._renderWhen()), /quiet_hours.active[\s\S]*Create from an HA entity/);
  view._items.sensor = [{object_id: 'schedule', definition: {fact_type: 'quiet_hours.active',
    where: {scope: 'casa'}, interpretation: {kind: 'mapping_interpretation',
      mapping: {on: true, off: false}}}}];
  assert.equal(view._goalConditionsDone(), true);
});

test('CA4-247/S21 pending quiet-hours Fusion satisfies When and shows its name', () => {
  const view = panel();
  view._startVariant(ROUTINE);
  view._setVariantAxis('quiet_hours');
  view._setWhen('quiet_hours', 'true');
  view._draft.guardCapabilities = {required: []};
  view._draft.conditionsProfile = {bindings: []};
  view._edits = [{object_kind: 'fusion_rule', object_id: 'quiet_hours_rule', operation: 'add',
    payload: {display_name: 'Quiet hours rule', produces: 'quiet_hours.active',
      where: {scope: 'casa', room_id: null, zone_id: null, room_ids: null}}}];
  assert.equal(view._goalConditionsDone(), true);
  const when = markup(view._renderWhen());
  assert.match(when, /Quiet hours rule/);
  assert.doesNotMatch(when, /Create from an HA entity/);
});

test('CA4-247/S22 casa place offers no privacy choice', () => {
  const view = panel();
  view._startVariant(ROUTINE);
  view._draft.payload.subject = {scope: 'casa'};
  assert.doesNotMatch(markup(view._renderWhen()), /room is private/);
  assert.equal(view._whenAxes().some(axis => axis.slot_id === 'privacy'), false);
});

test('CA4-247/S34 prefilled variant names avoid duplicate effective names in validation', async () => {
  const view = panel({...ROUTINE, definition: {...ROUTINE.definition, display_name: null}});
  view._overview = {automations: [{reaction_id: 'kitchen', display_name: 'Kitchen'}]};
  view._startVariant(view._items.reaction[0]);
  view._setVariantAxis('quiet_hours');
  view._setWhen('quiet_hours', 'true');
  const sourceEdit = view._variantSourceEdit(view._draft);
  assert.equal(sourceEdit.payload.display_name, 'Kitchen · Only outside quiet hours');
  assert.equal(view._draft.payload.display_name, 'Kitchen · Only during quiet hours');
  let validated;
  view.hass.callWS = async request => { validated = request; return {errors: []}; };
  await globalThis.HeimaPanel.prototype._validateDraft.call(view);
  assert.deepEqual(validated.change_set.edits.map(edit => edit.payload.display_name),
    ['Kitchen · Only outside quiet hours', 'Kitchen · Only during quiet hours']);
  assert.deepEqual(view._errors, []);
});

test('CA4-247/S21 Always leaves the zero-axis envelope and shared profile unchanged', () => {
  const view = panel();
  view._draft = {kind: 'reaction', descriptor: ROUTINE.descriptor,
    payload: structuredClone(ROUTINE.definition), touchedPaths: []};
  const profile = structuredClone(view._draft.payload.canonical_descriptor_configuration.guard_profile_id);
  view._setWhen('quiet_hours', 'true');
  view._setWhen('quiet_hours', '');
  assert.deepEqual(view._draft.payload.canonical_descriptor_configuration.canonical_envelope,
    ROUTINE.descriptor.permitted_direct_envelope);
  assert.deepEqual(view._draft.payload.canonical_descriptor_configuration.guard_profile_id, profile);
});

test('CA4-247/S35 one selected axis changes while the other and canonical names remain', async () => {
  const source = structuredClone(ROUTINE);
  source.object_id = 'bathroom';
  source.definition.reaction_id = 'bathroom';
  source.definition.group_label = 'Bathroom';
  source.definition.display_name = 'Bathroom day';
  source.definition.subject.room_id = 'bathroom';
  source.definition.canonical_descriptor_configuration.canonical_envelope = {
    axes: ROUTINE.descriptor.optional_direct_axes.map(({slot_id, partition_id, value_kind}) =>
      ({slot_id, partition_id, value_kind})),
    supported_cells: [{axis_values: [{kind: 'boolean', value: true},
      {kind: 'boolean', value: false}], support: null, calibrated: null}],
  };
  const view = panel(source);
  view._startVariant(source);
  assert.equal(view._draft.variantAxis, null);
  view._setVariantAxis('privacy');
  assert.deepEqual(view._whenChoices(), {quiet_hours: true, privacy: true});
  assert.equal(view._draft.payload.display_name,
    'Bathroom · Only during quiet hours · Only while the room is private');
  await view._stageDraft();
  assert.deepEqual(view._edits.map(edit => edit.operation), ['add']);
  assert.deepEqual(source.definition.canonical_descriptor_configuration.canonical_envelope
    .supported_cells[0].axis_values.map(item => item.value), [true, false]);
});

test('CA4-247/S35 added axis retains the source axis in both variants', () => {
  const source = structuredClone(ROUTINE);
  source.definition.group_label = 'Bathroom';
  source.definition.display_name = null;
  source.definition.canonical_descriptor_configuration.canonical_envelope = {
    axes: [{slot_id: 'quiet_hours', partition_id: 'boolean.v1', value_kind: 'categorical'}],
    supported_cells: [{axis_values: [{kind: 'boolean', value: true}],
      support: null, calibrated: null}],
  };
  const view = panel(source);
  view._startVariant(source);
  assert.equal(view._draft.variantAxis, 'quiet_hours');
  view._setVariantAxis('privacy');
  view._setWhen('privacy', 'false');
  assert.deepEqual(view._whenChoices(), {quiet_hours: true, privacy: false});
  const sourceEdit = view._variantSourceEdit(view._draft);
  assert.equal(sourceEdit.operation, 'replace');
  assert.deepEqual(sourceEdit.payload.canonical_descriptor_configuration.canonical_envelope
    .supported_cells[0].axis_values.map(item => item.value), [true, true]);
  assert.equal(sourceEdit.payload.display_name,
    'Bathroom · Only during quiet hours · Only while the room is private');
  assert.equal(view._draft.payload.display_name,
    'Bathroom · Only during quiet hours · Only while the room is not private');
});

test('CA4-247/S19 group page offers Add variant for a shared descriptor', () => {
  const source = structuredClone(ROUTINE);
  source.definition.group_label = 'Kitchen';
  const view = panel(source);
  view._session = {roles: ['administrator']};
  view._overview = {automations: [{reaction_id: 'kitchen', group_key: 'kitchen',
    group_label: 'Kitchen', display_name: 'Kitchen lights'}]};
  view._groupPageKey = 'kitchen';
  view._groupLabels = {};
  view._renderAutomationCard = () => '';
  view._renderGroupFields = () => '';
  view._canOfferAction = () => false;
  assert.match(markup(view._renderGroupPage()), /Add variant/);
});

test('CA4-247/S34 group label updates only an untouched variant name', () => {
  const view = panel();
  view._startVariant(ROUTINE);
  view._setVariantAxis('quiet_hours');
  view._setWhen('quiet_hours', 'true');
  view._setField('/group_label', 'Kitchen');
  assert.equal(view._draft.payload.display_name, 'Kitchen · Only during quiet hours');
  view._setField('/display_name', 'Night lights');
  view._setField('/group_label', 'New Kitchen');
  assert.equal(view._draft.payload.display_name, 'Night lights');
});
