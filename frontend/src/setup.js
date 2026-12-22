export const setupSections = Object.freeze(['topology', 'goals', 'devices', 'people']);

export function setupSection(step) {
  return ({topology: 'house', goals: 'automations',
    devices: 'devices', people: 'people'})[step];
}

export function setupStep(objects, goalsSkipped = false, devicesContinued = false) {
  if (!(objects.opening || []).length) return 'topology';
  if (!(objects.reaction || []).length && !goalsSkipped) return 'goals';
  if (!['sensor', 'actuator', 'fusion_rule'].some(kind => (objects[kind] || []).length) &&
    !devicesContinued) return 'devices';
  if (!(objects.person || []).length) return 'people';
  return null;
}
