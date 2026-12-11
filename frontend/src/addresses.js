const types = Object.freeze({
  overview: {},
  todo: {},
  house: {room: true, opening: true, zone: true, map: false},
  devices: {sensor: true, actuator: true, fusion_rule: true, actuator_defaults: true},
  people: {person: true, consent_authority: false},
  automations: {reaction: true, proposal: true},
  notifications: {recipient: true},
  system: {info: false, health: false, guard_profile: true},
});

export const sections = Object.freeze(Object.keys(types).filter(section => section !== 'todo'));

export function parseAddress(value) {
  let url;
  try { url = new URL(value, 'http://heima.local'); } catch { return {section: 'overview'}; }
  const parts = url.pathname.split('/').filter(Boolean);
  if (parts[0] !== 'heima' || parts.length > 4 || !Object.hasOwn(types, parts[1])) return {section: 'overview'};
  const section = parts[1];
  if (parts.length === 2) return {section};
  const type = parts[2];
  if (!Object.hasOwn(types[section], type)) return {section: 'overview'};
  if (parts.length === 3) return {section, type};
  if (!types[section][type]) return {section: 'overview'};
  let id;
  try { id = decodeURIComponent(parts[3]); } catch { return {section: 'overview'}; }
  if (!id) return {section: 'overview'};
  return {section, type, id};
}

export function addressFor(section, type, id) {
  if (!Object.hasOwn(types, section)) return '/heima/overview';
  if (type === undefined) return `/heima/${section}`;
  if (!Object.hasOwn(types[section], type)) return '/heima/overview';
  if (id === undefined) return `/heima/${section}/${type}`;
  if (!types[section][type] || !id) return '/heima/overview';
  return `/heima/${section}/${type}/${encodeURIComponent(id)}`;
}
