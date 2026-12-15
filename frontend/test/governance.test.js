import assert from 'node:assert/strict';
import test from 'node:test';
import {requiredDispositions, immediateCommand, canPromote, canDisable, canRevoke, modeTone} from '../src/governance.js';
import {setupStep} from '../src/setup.js';
import {addressFor, parseAddress} from '../src/addresses.js';

const authority = {authority_generation_id: 'authority-1', person_ids: ['p1', 'p2'], current_grants: [
  {reaction_id: 'r1', granted_by: 'u1', granted_by_person_id: 'p1'},
  {reaction_id: 'r2', granted_by: 'u1', granted_by_person_id: 'p1'},
  {reaction_id: 'r3', granted_by: 'u2', granted_by_person_id: 'p2'},
]};

test('removing an authority actor requires one explicit choice for each of their grants', () => {
  assert.equal(requiredDispositions(authority, ['p2'], {}), null);
  assert.equal(requiredDispositions(authority, ['p2'], {'r1\0u1': 'retain_current_consent'}), null);
  const choices = {'r1\0u1': 'retain_current_consent', 'r2\0u1': 'revoke_current_consent'};
  assert.deepEqual(requiredDispositions(authority, ['p2'], choices), [
    {reaction_id: 'r1', granted_by: 'u1', disposition: 'retain_current_consent'},
    {reaction_id: 'r2', granted_by: 'u1', disposition: 'revoke_current_consent'},
  ]);
  assert.deepEqual(requiredDispositions(authority, ['p1', 'p2'], {}), []);
});

test('immediate commands carry exact heads and one retry-stable operation id', () => {
  const item = {reaction_id: 'r1', configuration_generation_id: 'g1', authority_transition_id: null};
  assert.deepEqual(immediateCommand('promote', item, null, null, null, 'op'), {
    type: 'heima/v3/reactions/promote', operation_id: 'op', correlation_id: 'op', reaction_id: 'r1',
    expected_configuration_generation_id: 'g1', expected_authority_transition_id: null});
  assert.deepEqual(immediateCommand('disable', item, null, null, null, 'op'), {
    type: 'heima/v3/reactions/disable', operation_id: 'op', correlation_id: 'op', reaction_id: 'r1',
    expected_configuration_generation_id: 'g1', expected_authority_transition_id: null});
  assert.equal(immediateCommand('grant', item, null, null, null, 'op').household_consent, true);
  assert.equal(immediateCommand('revoke', item, null, null, null, 'op').household_consent, false);
  const stage = immediateCommand('stage_authority', null, authority, ['p2'], [], 'op');
  assert.equal(stage.expected_authority_generation_id, 'authority-1');
  assert.deepEqual(stage.person_ids, ['p2']);
  assert.deepEqual(stage.dispositions, []);
});

test('buttons depend on current mode and exact preconditions', () => {
  assert.equal(canPromote({mode: 'notification_only', configuration_generation_id: 'g'}), true);
  assert.equal(canPromote({mode: 'automatic', configuration_generation_id: 'g'}), false);
  for (const mode of ['automatic', 'authorized_awaiting_household_consent']) {
    assert.equal(canDisable({mode, configuration_generation_id: 'g'}), true);
    assert.equal(canDisable({mode}), false);
  }
  for (const mode of ['notification_only', 'configuration_invalid']) {
    assert.equal(canDisable({mode, configuration_generation_id: 'g'}), false);
  }
  assert.equal(canRevoke({mode: 'automatic', configuration_generation_id: 'g', authority_transition_id: 't'}), true);
  assert.equal(canRevoke({mode: 'configuration_invalid', configuration_generation_id: 'g', authority_transition_id: 't'}), true);
  assert.equal(canRevoke({mode: 'automatic', configuration_generation_id: 'g', authority_transition_id: null}), false);
});

test('CA4-245/S50-S53 setup progress follows applied objects and visit choices', () => {
  assert.equal(setupStep({}), 'rooms');
  assert.equal(setupStep({room: [{}]}), 'topology');
  assert.equal(setupStep({room: [{}], opening: [{}]}), 'goals');
  assert.equal(setupStep({room: [{}], opening: [{}], sensor: [{}]}), 'goals');
  assert.equal(setupStep({room: [{}], opening: [{}], reaction: [{}]}), 'devices');
  assert.equal(setupStep({room: [{}], opening: [{}]}, true), 'devices');
  assert.equal(setupStep({room: [{}], opening: [{}]}, true, true), 'people');
  assert.equal(setupStep({room: [{}], opening: [{}], actuator: [{}]}, true), 'people');
  assert.equal(setupStep({room: [{}], opening: [{}], fusion_rule: [{}], person: [{}],
    reaction: [{}]}), null);
  assert.equal(setupStep({room: [{}], opening: [{}], person: [{}]}, true, true), null);
});

test('resident todo has a stable address', () => {
  assert.equal(addressFor('todo'), '/heima/todo');
  assert.deepEqual(parseAddress('/heima/todo'), {section: 'todo'});
});

test('automation card tone follows the effective mode', () => {
  assert.equal(modeTone('automatic'), 'on');
  assert.equal(modeTone('notification_only'), 'held');
  assert.equal(modeTone('authorized_awaiting_household_consent'), 'held');
  assert.equal(modeTone('configuration_invalid'), 'bad');
  assert.equal(modeTone('disabled'), 'off');
});
