import test from 'node:test';
import assert from 'node:assert/strict';
import {parseAddress, addressFor} from '../src/addresses.js';
import {panelState, healthBanner} from '../src/state.js';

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

test('session generation controls first-start state for every role', () => {
  assert.equal(panelState(null, false), 'unreachable');
  assert.equal(panelState({composed_generation_id: null}, true), 'unconfigured');
  assert.equal(panelState({composed_generation_id: 'g1'}, true), 'ready');
  assert.equal(healthBanner('degraded', ['resident']), null);
  assert.equal(healthBanner('degraded', ['administrator']), 'health_degraded');
  assert.equal(healthBanner('error', []), 'health_error_public');
});
