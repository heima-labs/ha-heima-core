import test from 'node:test';
import assert from 'node:assert/strict';
import {hasUnappliedChanges, previewReady, reviewedFingerprint, rebaseEdits,
  discardEdit, retryOperationId} from '../src/change-set.js';

const added = {owner_layer: 'layer2', object_kind: 'room', object_id: 'living',
  operation: 'add', expected_fingerprint: null, payload: {room_id: 'living'}};
const replaced = {...added, object_id: 'kitchen', operation: 'replace', expected_fingerprint: 'old'};

test('preview and review gate apply according to blocking errors and impact', () => {
  assert.equal(previewReady({errors: [{code: 'conflict'}]}), false);
  assert.equal(previewReady({errors: [], impact: {entries: []}}), true);
  assert.equal(reviewedFingerprint({impact: {entries: []}, impact_fingerprint: 'hash'}), null);
  assert.equal(reviewedFingerprint({impact: {entries: [{classification: 'breaking'}]},
    impact_fingerprint: 'hash'}), 'hash');
});

test('rebase preserves safe edits and reports stale or colliding objects', () => {
  const same = rebaseEdits([added, replaced], {room: [{object_id: 'kitchen', fingerprint: 'old'}]});
  assert.deepEqual(same.conflicts, []);
  assert.deepEqual(same.edits, [added, replaced]);
  const changed = rebaseEdits([added, replaced], {room: [
    {object_id: 'living', fingerprint: 'new'}, {object_id: 'kitchen', fingerprint: 'new'},
  ]});
  assert.equal(changed.conflicts.length, 2);
  assert.deepEqual(discardEdit(changed.edits, added), [replaced]);
});

test('exit warning follows unapplied edits', () => {
  assert.equal(hasUnappliedChanges([]), false);
  assert.equal(hasUnappliedChanges([added]), true);
});

test('apply retry retains its operation ID on secure and HTTP hosts', () => {
  const secure = {randomUUID: () => 'secure-id'};
  assert.equal(retryOperationId(null, secure), 'secure-id');
  assert.equal(retryOperationId('secure-id', {randomUUID: () => { throw Error('minted twice'); }}),
    'secure-id');
  const http = {getRandomValues: array => array.fill(7)};
  assert.equal(retryOperationId(null, http), '07'.repeat(16));
});
