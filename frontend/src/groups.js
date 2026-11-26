import {reactionRenameEdit, makeEdit, unwrap} from './forms.js';
import {nextId} from './suggestions.js';

// The key comes from the backend's trim/NFC/casefold presentation-name rule.
export function reactionGroupEntries(items) {
  const entries = [];
  const groups = new Map();
  for (const item of items) {
    if (item.group_key == null) {
      entries.push({key: null, label: null, members: [item]});
      continue;
    }
    let group = groups.get(item.group_key);
    if (!group) {
      group = {key: item.group_key, label: item.group_label, members: []};
      groups.set(item.group_key, group);
      entries.push(group);
    }
    group.members.push(item);
  }
  return entries;
}

export function groupRenameEdits(savedMembers, label) {
  return savedMembers.map(member => ({
    ...reactionRenameEdit(member, member.definition.display_name ?? ''),
    payload: {display_name: member.definition.display_name ?? null, group_label: label || null},
  }));
}

export function groupCreateEdits(payload, baseId, takenIds, actuatorLabel, memberNames = []) {
  const taken = new Set(takenIds);
  return payload.canonical_descriptor_configuration.bundle.map((member, index) => {
    const definition = structuredClone(payload);
    definition.reaction_id = nextId(`${baseId}_${member.actuator_id}`, taken);
    definition.display_name = memberNames[index] ??
      `${payload.group_label} · ${actuatorLabel(member.actuator_id)}`;
    definition.canonical_descriptor_configuration.bundle = [structuredClone(member)];
    return makeEdit('reaction', definition.reaction_id, definition);
  });
}

export function addMemberDraft(savedMembers) {
  if (!savedMembers.length) return null;
  const firstDefinition = unwrap(savedMembers[0].definition);
  if (!savedMembers.every(member => {
    const definition = unwrap(member.definition);
    return definition.reaction_descriptor_id === firstDefinition.reaction_descriptor_id &&
      definition.reaction_descriptor_version === firstDefinition.reaction_descriptor_version;
  })) return null;
  const source = savedMembers.find(member => member.editable_fields == null);
  if (!source) return null;
  const payload = structuredClone(unwrap(source.definition));
  if (!Array.isArray(payload.canonical_descriptor_configuration?.bundle) ||
    !payload.canonical_descriptor_configuration.bundle.length) return null;
  payload.reaction_id = '';
  payload.display_name = null;
  payload.canonical_descriptor_configuration.bundle = [
    {...structuredClone(payload.canonical_descriptor_configuration.bundle[0]), actuator_id: ''}];
  return payload;
}
