export function panelState(session, reachable) {
  if (!reachable) return 'unreachable';
  if (session.composed_generation_id === null) return 'unconfigured';
  return 'ready';
}

export function healthBanner(health, roles) {
  if (health === 'error') return roles.includes('administrator') ? 'health_error_admin' : 'health_error_public';
  if (health === 'degraded' && roles.includes('administrator')) return 'health_degraded';
  return null;
}
