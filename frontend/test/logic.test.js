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

test('guard profile list and object addresses use the approved automation type', () => {
  assert.equal(addressFor('automations', 'guard_profile'), '/heima/automations/guard_profile');
  const path = addressFor('automations', 'guard_profile', 'living/occupancy');
  assert.equal(path, '/heima/automations/guard_profile/living%2Foccupancy');
  assert.deepEqual(parseAddress(path), {
    section: 'automations', type: 'guard_profile', id: 'living/occupancy',
  });
  assert.deepEqual(parseAddress('/heima/automations/guard_profile'), {
    section: 'automations', type: 'guard_profile',
  });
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
