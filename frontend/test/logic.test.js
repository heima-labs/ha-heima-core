import test from 'node:test';
import assert from 'node:assert/strict';
import {parseAddress, addressFor} from '../src/addresses.js';
import {panelState, healthBanner, healthEntityState} from '../src/state.js';

test('stable addresses encode identities and reject unknown routes', () => {
  const path = addressFor('devices', 'sensor', 'light/a b');
  assert.equal(path, '/heima/devices/sensor/light%2Fa%20b');
  assert.deepEqual(parseAddress(path), {section: 'devices', type: 'sensor', id: 'light/a b'});
  assert.deepEqual(parseAddress('/heima/house/room'), {section: 'house', type: 'room'});
  assert.deepEqual(parseAddress('/heima/house/map'), {section: 'house', type: 'map'});
  assert.deepEqual(parseAddress('/heima/house/map/id'), {section: 'overview'});
  assert.deepEqual(parseAddress('/heima/unknown'), {section: 'overview'});
  assert.deepEqual(parseAddress('/heima/devices/unknown/x'), {section: 'overview'});
});

test('CA4-245/S15: admin addresses and unknown types resolve by contract', () => {
  assert.equal(addressFor('automations', 'guard_profile'), '/heima/automations/guard_profile');
  const path = addressFor('automations', 'guard_profile', 'living/occupancy');
  assert.equal(path, '/heima/automations/guard_profile/living%2Foccupancy');
  assert.deepEqual(parseAddress(path), {
    section: 'automations', type: 'guard_profile', id: 'living/occupancy',
  });
  assert.deepEqual(parseAddress('/heima/automations/guard_profile'), {
    section: 'automations', type: 'guard_profile',
  });
  assert.deepEqual(parseAddress('/heima/system/guard_profile'), {section: 'overview'});
  assert.deepEqual(parseAddress('/heima/changes'), {section: 'changes'});
  assert.deepEqual(parseAddress('/heima/automations/unknown'), {section: 'overview'});
  const goal = addressFor('automations', 'goal', undefined, {room: 'kitchen/one', step: 'light_state'});
  assert.equal(goal, '/heima/automations/goal?room=kitchen%2Fone&step=light_state');
  assert.deepEqual(parseAddress(goal), {section: 'automations', type: 'goal',
    room: 'kitchen/one', step: 'light_state'});
  assert.deepEqual(parseAddress('/heima/system/info'), {section: 'system', type: 'info'});
  assert.equal(addressFor('system', 'info'), '/heima/system/info');
});

test('health entity follows HA display registry metadata in any locale', () => {
  const hass = {
    entities: {
      'sensor.salute_heima': {entity_id: 'sensor.salute_heima', platform: 'heima', translation_key: 'health'},
      'sensor.other': {entity_id: 'sensor.other', platform: 'other', translation_key: 'health'},
    },
    states: {'sensor.salute_heima': {state: 'degraded'}},
  };
  assert.equal(healthEntityState(hass), 'degraded');
  assert.equal(healthEntityState({...hass, entities: {}}), undefined);
});

test('session generation controls first-start state for every role', () => {
  assert.equal(panelState(null, false), 'unreachable');
  assert.equal(panelState({composed_generation_id: null}, true), 'unconfigured');
  assert.equal(panelState({composed_generation_id: 'g1'}, true), 'ready');
  assert.equal(healthBanner('degraded', ['resident']), null);
  assert.equal(healthBanner('degraded', ['administrator']), 'health_degraded');
  assert.equal(healthBanner('error', []), 'health_error_public');
});

test('CA4-206/S3-S4,S10: stale panels warn all roles below health errors', () => {
  assert.equal(healthBanner('ok', ['administrator'], 'old', 'new'), 'panel_outdated');
  assert.equal(healthBanner('ok', ['resident'], 'old', 'new'), 'panel_outdated');
  assert.equal(healthBanner('ok', [], 'old', 'new'), 'panel_outdated');
  assert.equal(healthBanner('error', ['administrator'], 'old', 'new'), 'health_error_admin');
  assert.equal(healthBanner('error', ['resident'], 'old', 'new'), 'health_error_public');
  assert.equal(healthBanner('ok', ['resident'], 'new', 'new'), null);
  assert.equal(panelState({composed_generation_id: 'g1'}, false), 'unreachable');
});
