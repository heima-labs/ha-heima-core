import test from 'node:test';
import assert from 'node:assert/strict';
import en from '../locales/en.json' with {type: 'json'};
import it from '../locales/it.json' with {type: 'json'};
import {hasUnappliedChanges, previewReady, reviewedFingerprint, rebaseEdits,
  discardEdit, retryOperationId, adoptableReactionIds} from '../src/change-set.js';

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

test('CA4-207/S7 adopts only listed Reaction consumers with breaking Layer-5 impact', () => {
  const entries = [
    {layer: 'layer5', classification: 'breaking', consumer_id: 'alpha'},
    {layer: 'layer5', classification: 'breaking', consumer_id: 'alpha'},
    {layer: 'layer5', classification: 'semantic_only', consumer_id: 'beta'},
    {layer: 'layer2', classification: 'breaking', consumer_id: 'gamma'},
    {layer: 'layer5', classification: 'breaking', consumer_id: 'reaction_looks_valid'},
  ];
  assert.deepEqual(adoptableReactionIds(entries, [{object_id: 'alpha'}, {object_id: 'beta'}]), ['alpha']);
  assert.deepEqual(adoptableReactionIds(entries, []), []);
  for (const locale of [en, it]) {
    assert.match(locale.reaction_adopted_trial, /\{name\}/);
    assert.doesNotMatch(locale.reaction_adopted_trial, /\{id\}/);
    assert.match(locale.reaction_adopted_trial, /consent|consenso/i);
  }
});
