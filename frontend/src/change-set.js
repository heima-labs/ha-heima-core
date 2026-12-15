import {putEdit} from './forms.js';

export function hasUnappliedChanges(edits) {
  return edits.length > 0;
}

export function previewReady(preview) {
  return !!preview?.impact && preview.errors.length === 0;
}

export function reviewedFingerprint(preview) {
  return preview.impact.entries.length ? preview.impact_fingerprint : null;
}

export function retryOperationId(existing, cryptoApi = globalThis.crypto) {
  if (existing) return existing;
  if (cryptoApi.randomUUID) return cryptoApi.randomUUID();
  return Array.from(cryptoApi.getRandomValues(new Uint8Array(16)), byte =>
    byte.toString(16).padStart(2, '0')).join('');
}

export function rebaseEdits(edits, objectsByKind) {
  const conflicts = [];
  const rebased = edits.map(edit => {
    const current = (objectsByKind[edit.object_kind] || []).find(
      item => item.object_id === edit.object_id);
    if (edit.operation === 'add') {
      if (current) conflicts.push({edit, current});
      return edit;
    }
    if (!current || current.fingerprint !== edit.expected_fingerprint) {
      conflicts.push({edit, current: current || null});
    }
    return edit;
  });
  return {edits: rebased, conflicts};
}

export function discardEdit(edits, edit) {
  return edits.filter(item => !(item.owner_layer === edit.owner_layer &&
    item.object_kind === edit.object_kind && item.object_id === edit.object_id));
}

export function changeEditKey(edit) {
  return `${edit.owner_layer}\0${edit.object_kind}\0${edit.object_id}`;
}

export function editsForGroup(edits, group) {
  const keys = new Set(group?.editKeys || []);
  return edits.filter(edit => keys.has(changeEditKey(edit)));
}

export function discardGroupEdits(edits, group, groups) {
  const keys = new Set(group?.editKeys || []);
  const needed = new Set((groups || []).filter(item => item.id !== group?.id)
    .flatMap(item => item.editKeys || []));
  return edits.filter(edit => !keys.has(changeEditKey(edit)) || needed.has(changeEditKey(edit)));
}

export function replaceEdit(edits, edit) {
  return putEdit(edits, edit);
}

export function adoptableReactionIds(entries, reactions) {
  const reactionIds = new Set((reactions || []).map(item => item.object_id));
  return [...new Set((entries || []).filter(entry => entry.layer === 'layer5' &&
    entry.classification === 'breaking' && reactionIds.has(entry.consumer_id))
    .map(entry => entry.consumer_id))];
}
