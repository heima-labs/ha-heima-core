import test from 'node:test';
import assert from 'node:assert/strict';

globalThis.HTMLElement = class {};
globalThis.window = {location: {href: 'http://localhost/heima/automations', pathname: '/heima/automations',
  search: ''}, history: {pushState: () => {}, replaceState: () => {}}};
globalThis.customElements = {define: (_name, component) => { globalThis.HeimaPanel = component; }};
await import('../src/panel.js');

const requirement = {fact_type: null, fusion: {strategy_id: 'numeric.hysteresis_condition.v1',
  parameters: {direction: 'below'}}};

function panel({where = {scope: 'room', room_id: 'cucina'}, fixedFact = null,
  goal = false} = {}) {
  const instance = Object.create(globalThis.HeimaPanel.prototype);
  const consumer = goal ? {kind: 'reaction', goalLabel: 'Dark room', payload: {},
    conditionsProfile: {bindings: [{capability: {capability_id: 'ambient_dark'}}]}}
    : {kind: 'guard_profile', payload: {bindings: [{capability: {capability_id: 'ambient_dark'}}]}};
  instance._draft = consumer;
  instance._producerFlow = {step: 'fusion', requirement: {...requirement, fact_type: fixedFact},
    path: '/bindings/0/canonical_binding/fact_type', consumer};
  instance._formSchemas = {fusion_rule: {fields: []}};
  instance._items = {fusion_rule: []};
  instance._edits = [];
  instance._pushNested = () => {};
  instance._revealDraft = () => {};
  instance._validateDraft = () => {};
  instance._syncGroupChoice = () => {};
  instance._startFusionProducer({fact_type: 'sensor.cucina_lux', where,
    unit: 'lx'});
  return instance;
}

function set(panel, path, changes) {
  panel._setDraftPayload(path, {...structuredClone(panel._draft.payload), ...changes});
}

test('CA4-253/S1: Room prefill sets ids and keeps thresholds required', () => {
  const instance = panel();
  const {payload, requiredDecisions} = instance._draft;
  assert.equal(payload.fusion_id, 'cucina_ambient_dark');
  assert.equal(payload.produces, 'room_signal.ambient_dark.cucina_ambient_dark');
  assert.equal(payload.inputs[1].fact_type, payload.produces);
  assert.ok(!requiredDecisions.includes('/fusion_id'));
  assert.ok(!requiredDecisions.includes('/produces'));
  assert.ok(requiredDecisions.includes('/strategy/configuration/entry_threshold'));
  assert.ok(requiredDecisions.includes('/strategy/configuration/exit_threshold'));
});

test('CA4-253/S2: casa prefill uses outdoor and external ids', () => {
  const instance = panel({where: {scope: 'casa'}});
  assert.equal(instance._draft.payload.fusion_id, 'outdoor_ambient_dark');
  assert.equal(instance._draft.payload.produces,
    'external.ambient_dark.outdoor_ambient_dark');
});

test('CA4-253/S3: Zone prefill uses the Zone namespace', () => {
  const instance = panel({where: {scope: 'zone', zone_id: 'piano_terra'}});
  assert.equal(instance._draft.payload.fusion_id, 'piano_terra_ambient_dark');
  assert.equal(instance._draft.payload.produces,
    'zone_signal.ambient_dark.piano_terra_ambient_dark');
});

test('CA4-253/S4: active and pending Fusion ids both reserve suffixes', () => {
  const active = panel();
  active._items.fusion_rule = [{object_id: 'cucina_ambient_dark'}];
  active._startFusionProducer({fact_type: 'sensor.cucina_lux',
    where: {scope: 'room', room_id: 'cucina'}, unit: 'lx'});
  assert.equal(active._draft.payload.fusion_id, 'cucina_ambient_dark_2');
  assert.equal(active._draft.payload.produces,
    'room_signal.ambient_dark.cucina_ambient_dark_2');

  const pending = panel();
  pending._edits = [{object_kind: 'fusion_rule', object_id: 'cucina_ambient_dark'}];
  pending._startFusionProducer({fact_type: 'sensor.cucina_lux',
    where: {scope: 'room', room_id: 'cucina'}, unit: 'lx'});
  assert.equal(pending._draft.payload.fusion_id, 'cucina_ambient_dark_2');
});

test('CA4-253/S5: fixed fact type stays as output while its last segment names the Fusion', () => {
  const instance = panel({where: {scope: 'casa'}, fixedFact: 'environment.wind_hazard'});
  assert.equal(instance._draft.payload.fusion_id, 'outdoor_wind_hazard');
  assert.equal(instance._draft.payload.produces, 'environment.wind_hazard');
  assert.ok(!instance._draft.requiredDecisions.includes('/produces'));
});

test('CA4-253/S6: edited Fusion id and output survive Location changes', () => {
  const instance = panel();
  set(instance, '/fusion_id', {fusion_id: 'my_fusion'});
  set(instance, '/produces', {produces: 'room_signal.custom'});
  set(instance, '/where', {where: {scope: 'zone', zone_id: 'upstairs'}});
  assert.equal(instance._draft.payload.fusion_id, 'my_fusion');
  assert.equal(instance._draft.payload.produces, 'room_signal.custom');
  assert.deepEqual(instance._draft.payload.inputs[1], {fact_type: 'room_signal.custom',
    where: {scope: 'zone', zone_id: 'upstairs'}, previous_cycle: true});
  assert.ok(instance._draft.touchedPaths.includes('/fusion_id'));
  assert.ok(instance._draft.touchedPaths.includes('/produces'));
});

test('CA4-253/S7: Room to Zone re-derives ids and the previous-cycle input', () => {
  const instance = panel();
  set(instance, '/where', {where: {scope: 'zone', zone_id: 'piano_terra'}});
  assert.equal(instance._draft.payload.fusion_id, 'piano_terra_ambient_dark');
  assert.equal(instance._draft.payload.produces,
    'zone_signal.ambient_dark.piano_terra_ambient_dark');
  assert.deepEqual(instance._draft.payload.inputs[1], {fact_type: instance._draft.payload.produces,
    where: {scope: 'zone', zone_id: 'piano_terra'}, previous_cycle: true});
});

test('CA4-253: goal-condition binding token comes from conditionsProfile', () => {
  const instance = panel({goal: true});
  assert.equal(instance._draft.payload.fusion_id, 'cucina_ambient_dark');
});
