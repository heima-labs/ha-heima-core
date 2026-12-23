import assert from 'node:assert/strict';
import test from 'node:test';

globalThis.HTMLElement = class {};
globalThis.window = {location: {href: 'http://localhost/heima/house'}};
globalThis.customElements = {define: (_name, component) => { globalThis.HeimaPanel = component; }};
await import('../src/panel.js');

function panel(holds = []) {
  const instance = Object.create(globalThis.HeimaPanel.prototype);
  instance._address = {section: 'house'};
  instance._baseGeneration = 'g';
  instance._edits = [];
  instance._items = {reconciliation_hold: holds, derivation_exclusion: []};
  instance._suggestions = [];
  instance._haAreas = [{area_id: 'living', name: 'Living room'}];
  instance._showDismissed = true;
  instance.requestUpdate = () => {};
  instance.hass = {locale: {language: 'en'}, callWS: async message => {
    instance.lastRequest = message;
    return {errors: []};
  }};
  return instance;
}

function markup(value) {
  if (Array.isArray(value)) return value.map(markup).join('');
  if (value?.strings && value?.values) return value.strings.map((part, i) =>
    part + markup(value.values[i])).join('');
  return typeof value === 'string' || typeof value === 'number' ? String(value) : '';
}

const room = {object_kind: 'room', object_id: 'living', fingerprint: 'room-fp',
  definition: {room_id: 'living'}, derivation_key: {source: 'ha_area', source_id: 'living'}};
const hold = {object_kind: 'reconciliation_hold', object_id: 'room:living', fingerprint: 'hold-fp',
  definition: {object_kind: 'room', object_id: 'living'}};

test('CA4-254/S11: Remove stages an exclusion add', async () => {
  const instance = panel();
  await instance._stageRemove(room);
  assert.deepEqual(instance._edits, [{owner_layer: 'layer2', object_kind: 'derivation_exclusion',
    object_id: 'ha_area:living', operation: 'add', expected_fingerprint: null,
    payload: {key: {source: 'ha_area', source_id: 'living'}}}]);
});

test('CA4-254/S11: held Remove stages hold removal in the same group', async () => {
  const instance = panel([hold]);
  await instance._stageRemove(room);
  assert.equal(instance._edits.length, 2);
  assert.equal(instance._edits[1].object_kind, 'reconciliation_hold');
  assert.equal(instance._edits[1].expected_fingerprint, 'hold-fp');
  assert.equal(instance._changeGroups[0].editKeys.length, 2);
});

test('CA4-254/S11: Show dismissed uses area name and fallback id', async () => {
  const instance = panel();
  const exclusion = source_id => ({object_kind: 'derivation_exclusion', object_id: `ha_area:${source_id}`,
    fingerprint: 'ex-fp', definition: {key: {source: 'ha_area', source_id}}});
  instance._items.derivation_exclusion = [exclusion('living'), exclusion('missing')];
  const view = markup(instance._renderSuggestions('house'));
  assert.match(view, /Living room/);
  assert.match(view, /missing/);
  assert.match(view, /Excluded/);
  await instance._restoreExclusion(instance._items.derivation_exclusion[0]);
  assert.deepEqual(instance._edits[0], {owner_layer: 'layer2', object_kind: 'derivation_exclusion',
    object_id: 'ha_area:living', operation: 'remove', expected_fingerprint: 'ex-fp', payload: null});
});

function findClick(value) {
  if (Array.isArray(value)) return value.map(findClick).find(Boolean);
  if (!value?.values) return null;
  for (const candidate of value.values) {
    if (typeof candidate === 'function') return candidate;
    const nested = findClick(candidate);
    if (nested) return nested;
  }
  return null;
}

test('CA4-254 L8 §7: Overview hold action stages a remove from the item itself', async () => {
  const panel = Object.create(globalThis.HeimaPanel.prototype);
  const hold = {kind: 'reconciliation_hold', object_kind: 'reconciliation_hold',
    object_id: 'room:living', fingerprint: 'fingerprint', definition: {object_kind: 'room',
      object_id: 'living', held_definition: null, cause: 'staging_error', consumers: []},
    effective_name: 'Living', held_addition: true};
  panel._overview = {pending_items: [hold]};
  panel._edits = [];
  panel._items = {};
  panel._errors = [];
  panel._baseGeneration = 'base';
  panel._address = {section: 'overview'};
  panel._t = key => key;
  panel.requestUpdate = () => {};
  panel._newChangeGroup = () => 'group';
  panel._recordChangeGroup = () => {};
  panel._navigate = section => { panel._address = {section}; };
  let validated;
  panel.hass = {callWS: async message => { validated = message; return {errors: []}; }};
  await findClick(panel._renderOverviewHolds())();
  assert.equal(validated.edit.object_kind, 'reconciliation_hold');
  assert.equal(validated.edit.object_id, 'room:living');
  assert.equal(validated.edit.operation, 'remove');
  assert.equal(validated.edit.expected_fingerprint, 'fingerprint');
  assert.equal(panel._address.section, 'changes');
});
