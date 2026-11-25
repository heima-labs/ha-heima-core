export function suggestionSection(suggestion) {
  if (suggestion.object_kind === 'room' || suggestion.object_kind === 'zone') return 'house';
  if (suggestion.object_kind === 'person') return 'people';
  return 'devices';
}

export function suggestionGroups(suggestions, section) {
  const visible = suggestions.filter(item => suggestionSection(item) === section);
  const groups = new Map();
  for (const suggestion of visible) {
    const key = suggestion.key.source === 'actuator_entity' && suggestion.grouping_key
      ? `actuator:${suggestion.grouping_key}`
      : suggestion.key.source === 'device_sibling' && suggestion.device_id
        ? `device:${suggestion.device_id}`
        : suggestion.suggested_location?.room_id
          ? `room:${suggestion.suggested_location.room_id}:${suggestion.object_kind}`
      : suggestion.object_kind === 'room' && suggestion.key.source === 'ha_area'
        ? 'rooms:areas'
        : `single:${suggestion.key.source}:${suggestion.key.source_id}`;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(suggestion);
  }
  return [...groups.entries()].map(([key, items]) => ({key, items}));
}

export function requiredDecision(requiredDecisions, path) {
  return requiredDecisions.some(required => required === path || required === '/'
    || path.startsWith(`${required}/`) || required.startsWith(`${path}/`));
}

export function suggestionPayload(suggestion) {
  return structuredClone(suggestion.definition);
}

export function actuatorBatchEdits(suggestions, sharedPayload) {
  return suggestions.map(suggestion => {
    const payload = suggestionPayload(suggestion);
    payload.where = structuredClone(sharedPayload.where);
    payload.hold_duration = structuredClone(sharedPayload.hold_duration);
    payload.channels = structuredClone(sharedPayload.channels);
    return {owner_layer: 'layer2', object_kind: 'actuator', object_id: payload.actuator_id,
      operation: 'add', expected_fingerprint: null, payload};
  });
}
