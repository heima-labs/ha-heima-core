export function panelState(session, reachable) {
  if (!reachable) return 'unreachable';
  if (session.composed_generation_id === null) return 'unconfigured';
  return 'ready';
}

export function healthBanner(health, roles, loadedBundleId, servedBundleId) {
  if (health === 'error') return roles.includes('administrator') ? 'health_error_admin' : 'health_error_public';
  if (loadedBundleId && servedBundleId && loadedBundleId !== servedBundleId) return 'panel_outdated';
  if (health === 'degraded' && roles.includes('administrator')) return 'health_degraded';
  return null;
}

export function healthEntityState(hass) {
  const entry = Object.entries(hass?.entities || {}).find(
    ([, entity]) => entity.platform === 'heima' && entity.translation_key === 'health',
  );
  const entityId = entry?.[1].entity_id || entry?.[0];
  return entityId ? hass?.states?.[entityId]?.state : undefined;
}
