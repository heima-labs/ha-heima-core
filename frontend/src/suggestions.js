export function suggestionSection(suggestion) {
  if (suggestion.object_kind === 'room' || suggestion.object_kind === 'zone') return 'house';
  if (suggestion.object_kind === 'person') return 'people';
  return 'devices';
}

export function suggestionGroups(suggestions, section, registeredDeviceIds = new Set()) {
  const visible = suggestions.filter(item => suggestionSection(item) === section);
  const groups = new Map();
  const add = (key, suggestion) => {
    if (!groups.has(key)) groups.set(key, new Map());
    groups.get(key).set(`${suggestion.key.source}\0${suggestion.key.source_id}`, suggestion);
  };
  for (const suggestion of visible) {
    const deviceRoom = ['discovery_entity', 'actuator_entity', 'device_sibling'].includes(suggestion.key.source);
    const key = section === 'devices' && deviceRoom
      ? suggestion.room_id ? `room:${suggestion.room_id}` : 'no-room'
      : suggestion.key.source === 'actuator_entity' && suggestion.grouping_key
      ? `actuator:${suggestion.grouping_key}`
      : suggestion.key.source === 'device_sibling' && suggestion.device_id
        ? `device:${suggestion.device_id}`
        : suggestion.suggested_location?.room_id
          ? `room:${suggestion.suggested_location.room_id}:${suggestion.object_kind}`
      : suggestion.object_kind === 'room' && suggestion.key.source === 'ha_area'
        ? 'rooms:areas'
        : `single:${suggestion.key.source}:${suggestion.key.source_id}`;
    add(key, suggestion);
    if (section === 'devices' && suggestion.device_id &&
      registeredDeviceIds.has(suggestion.device_id)) add(`device:${suggestion.device_id}`, suggestion);
  }
  const entries = [...groups.entries()];
  if (section === 'devices') entries.sort(([a], [b]) => {
    const rank = key => key === 'no-room' ? 1 : key.startsWith('room:') ? 0 : 2;
    return rank(a) - rank(b) || a.localeCompare(b);
  });
  return entries.map(([key, items]) => ({key, items: [...items.values()]}));
}

export function requiredDecision(requiredDecisions, path) {
  return requiredDecisions.some(required => required === path || required === '/'
    || path.startsWith(`${required}/`) || required.startsWith(`${path}/`));
}

export function suggestionPayload(suggestion) {
  return structuredClone(suggestion.definition);
}

export function suggestionStaged(suggestion, edits) {
  const ids = {room: 'room_id', zone: 'zone_id', sensor: 'sensor_id',
    actuator: 'actuator_id', person: 'ha_person_id'};
  const objectId = suggestion.definition[ids[suggestion.object_kind]];
  return edits.some(edit => edit.object_kind === suggestion.object_kind &&
    (edit.object_id === objectId || (suggestion.object_kind === 'actuator' &&
      edit.payload?.entity_id === suggestion.definition.entity_id) ||
      (suggestion.object_kind === 'sensor' &&
        JSON.stringify(edit.payload?.binding) === JSON.stringify(suggestion.definition.binding))));
}

export function nextId(base, taken) {
  if (!taken.has(base)) { taken.add(base); return base; }
  let suffix = 2;
  while (taken.has(`${base}_${suffix}`)) suffix += 1;
  const id = `${base}_${suffix}`;
  taken.add(id);
  return id;
}

export function rederiveSuggestionId(suggestion, payload, takenIds, idEdited = false,
  factTypeEdited = false, evidenceKind = undefined, templateSlot = null) {
  const room = payload.where?.room_id;
  const scope = payload.where?.scope;
  if (idEdited) return payload;
  const result = structuredClone(payload);
  if (suggestion.object_kind === 'actuator' && room) {
    const kind = suggestion.definition.channels?.[0]?.channel_kind;
    if (kind) result.actuator_id = nextId(`${room}_${kind}`, takenIds);
  } else if (suggestion.object_kind === 'sensor') {
    const environmental = templateSlot !== null;
    const slot = templateSlot ||
      (evidenceKind === undefined ? suggestion.definition.fact_type?.split('.')[2] : evidenceKind);
    if (!slot) return result;
    if (room || (environmental && scope === 'casa')) {
      const sensorId = nextId(room ? `${room}_${slot}` : `outdoor_${slot}`, takenIds);
      result.sensor_id = sensorId;
      if (!factTypeEdited) result.fact_type = environmental
        ? `${room ? 'room_signal' : 'external'}.${slot}.${sensorId}`
        : `occupancy.evidence.${slot}.${sensorId}`;
      if (!environmental && suggestion.definition.correlation_group?.startsWith('sensor:')) {
        result.correlation_group = `sensor:${sensorId}`;
      }
    }
  }
  return result;
}

export function actuatorBatchEdits(suggestions, sharedPayload, takenIds = new Set()) {
  const taken = new Set(takenIds);
  return suggestions.map(suggestion => {
    const payload = suggestionPayload(suggestion);
    payload.where = structuredClone(sharedPayload.where);
    payload.hold_duration = structuredClone(sharedPayload.hold_duration);
    payload.channels = structuredClone(sharedPayload.channels);
    if (payload.where?.room_id !== suggestion.definition.where?.room_id) {
      const kind = payload.channels?.[0]?.channel_kind || suggestion.definition.channels?.[0]?.channel_kind;
      if (kind && payload.where?.room_id) payload.actuator_id = nextId(`${payload.where.room_id}_${kind}`, taken);
    }
    return {owner_layer: 'layer2', object_kind: 'actuator', object_id: payload.actuator_id,
      operation: 'add', expected_fingerprint: null, payload};
  });
}

export function sensorBatchEdits(sections, takenIds = new Set(), templates = []) {
  const taken = new Set(takenIds);
  return sections.flatMap(section => section.rows.map(row => {
    const payload = rederiveSuggestionId(row.suggestion,
      {...structuredClone(row.payload), where: structuredClone(section.where)}, taken,
      false, false, section.kind === 'evidence'
        ? row.kind || row.suggestion.definition.fact_type?.split('.')[2] : undefined,
      templates.find(template => template.template_id === row.suggestion.template_id)?.slot ?? null);
    return {owner_layer: 'layer2', object_kind: 'sensor', object_id: payload.sensor_id,
      operation: 'add', expected_fingerprint: null, payload};
  }));
}
