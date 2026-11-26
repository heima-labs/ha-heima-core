import {reactionRenameEdit} from './forms.js';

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
