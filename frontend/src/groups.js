import {reactionRenameEdit, makeEdit, unwrap, renderedPointers, isReadonlyField,
  canonicalChoice, savedEdit, setPayloadField} from './forms.js';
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

export function scenarioEnvelope(descriptor, choices) {
  const base = structuredClone(descriptor.permitted_direct_envelope);
  for (const axis of descriptor.optional_direct_axes || []) {
    if (choices[axis.slot_id] == null) continue;
    base.axes.push({slot_id: axis.slot_id, partition_id: axis.partition_id,
      value_kind: axis.value_kind});
    base.supported_cells = base.supported_cells.map(cell => ({...cell,
      axis_values: [...cell.axis_values, {kind: 'boolean', value: choices[axis.slot_id]}]}));
  }
  return base;
}

export function scenarioName(groupLabel, descriptor, choices, translate) {
  return [groupLabel, ...(descriptor.optional_direct_axes || []).flatMap(axis => {
    const bucket = axis.buckets.find(item => item.value === choices[axis.slot_id]);
    return bucket ? [translate(bucket.label_key)] : [];
  })].join(' · ');
}

export function variantDraft(source, groupLabel, takenIds) {
  const payload = structuredClone(unwrap(source.definition));
  payload.reaction_id = nextId(`${source.object_id}_variant`, new Set(takenIds));
  payload.group_label = groupLabel;
  payload.display_name = null;
  return payload;
}

const excludedGroupFields = new Set(['/reaction_id', '/reaction_descriptor_id',
  '/reaction_descriptor_version', '/display_name', '/group_label']);

function pointerValue(value, path) {
  return path.slice(1).split('/').map(part => part.replaceAll('~1', '/').replaceAll('~0', '~'))
    .reduce((current, part) => current?.[part], value);
}

export function groupCommonFields(savedMembers, stagedEdits = []) {
  if (!savedMembers.length) return null;
  const definitions = savedMembers.map(member => {
    const staged = stagedEdits.find(edit => edit.object_kind === 'reaction' &&
      edit.object_id === member.object_id && edit.operation === 'replace');
    return unwrap(staged?.payload ?? member.definition);
  });
  const {reaction_descriptor_id: descriptorId, reaction_descriptor_version: version} = definitions[0];
  if (definitions.some(definition => definition.reaction_descriptor_id !== descriptorId ||
    definition.reaction_descriptor_version !== version)) return null;
  const paths = new Set(definitions.flatMap(definition => [...renderedPointers(definition)]));
  return [...paths].filter(path => !excludedGroupFields.has(path) &&
    !path.startsWith('/canonical_descriptor_configuration/bundle') &&
    definitions.every(definition => {
      const value = pointerValue(definition, path);
      return value !== undefined && (value === null || typeof value !== 'object');
    })).map(path => {
    const editableIndexes = savedMembers.flatMap((member, index) =>
      isReadonlyField(path, 'reaction', member.editable_fields) ? [] : [index]);
    const compared = editableIndexes.length ? editableIndexes : savedMembers.map((_, index) => index);
    const values = compared.map(index => pointerValue(definitions[index], path));
    return {path, value: values[0], different: values.some(value =>
      canonicalChoice(value) !== canonicalChoice(values[0])),
    editableMemberIds: editableIndexes.map(index => savedMembers[index].object_id),
    readonlyMemberIds: savedMembers.filter((_, index) => !editableIndexes.includes(index))
      .map(member => member.object_id)};
  });
}

export function groupFieldEdits(savedMembers, stagedEdits, path, raw) {
  const targets = savedMembers.filter(member =>
    !isReadonlyField(path, 'reaction', member.editable_fields) &&
    !stagedEdits.some(edit => edit.object_kind === 'reaction' &&
      edit.object_id === member.object_id && edit.operation === 'remove'));
  const basePayload = member => {
    const staged = stagedEdits.find(edit => edit.object_kind === 'reaction' &&
      edit.object_id === member.object_id);
    const payload = structuredClone(staged?.operation === 'replace' ? staged.payload
      : unwrap(member.definition));
    if (staged?.operation === 'rename') {
      payload.display_name = staged.payload.display_name;
      payload.group_label = staged.payload.group_label;
    }
    return payload;
  };
  if (!targets.length) return [];
  return targets.map(member => {
    return savedEdit(member, 'replace', setPayloadField(basePayload(member), path, raw));
  });
}
