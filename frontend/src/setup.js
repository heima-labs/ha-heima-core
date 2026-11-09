export const setupSections = Object.freeze(['house', 'devices', 'people', 'automations']);

export function setupStep(objects) {
  if (!(objects.room || []).length) return 'house';
  if (!['sensor', 'actuator', 'fusion_rule'].some(kind => (objects[kind] || []).length)) return 'devices';
  if (!(objects.person || []).length) return 'people';
  if (!(objects.reaction || []).length) return 'automations';
  return null;
}
