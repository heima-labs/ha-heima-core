export const setupSections = Object.freeze(['house', 'automations', 'devices', 'people']);

export function setupStep(objects, goalsSkipped = false) {
  if (!(objects.room || []).length) return 'house';
  if (!(objects.reaction || []).length && !goalsSkipped) return 'automations';
  if (!['sensor', 'actuator', 'fusion_rule'].some(kind => (objects[kind] || []).length)) return 'devices';
  if (!(objects.person || []).length) return 'people';
  return null;
}
