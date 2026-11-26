export function requiredDispositions(authority, selectedIds, choices) {
  const removed = new Set(authority.person_ids.filter(id => !selectedIds.includes(id)));
  const affected = authority.current_grants.filter(grant => removed.has(grant.granted_by_person_id));
  if (affected.some(grant => !choices[`${grant.reaction_id}\0${grant.granted_by}`])) return null;
  return affected.map(grant => ({reaction_id: grant.reaction_id, granted_by: grant.granted_by,
    disposition: choices[`${grant.reaction_id}\0${grant.granted_by}`]}));
}

export function immediateCommand(action, item, authority, selectedIds, dispositions, operationId) {
  const common = {operation_id: operationId, correlation_id: operationId};
  if (action === 'stage_authority') return {type: 'heima/v3/consent_authority/stage', ...common,
    expected_authority_generation_id: authority.authority_generation_id,
    person_ids: selectedIds, dispositions};
  return {type: `heima/v3/reactions/${action === 'grant' || action === 'revoke' ? 'set_consent'
    : action === 'disable' ? 'disable' : 'promote'}`,
    ...common, reaction_id: item.reaction_id,
    expected_configuration_generation_id: item.configuration_generation_id,
    expected_authority_transition_id: item.authority_transition_id,
    ...(action === 'grant' || action === 'revoke' ? {household_consent: action === 'grant'} : {})};
}

export function canPromote(item) {
  return item.mode === 'notification_only' && !!item.configuration_generation_id;
}

export function canDisable(item) {
  return !!item.configuration_generation_id &&
    (item.mode === 'automatic' || item.mode === 'authorized_awaiting_household_consent');
}

export function canRevoke(item) {
  return !!item.configuration_generation_id &&
    item.authority_transition_id != null;
}

// Pill tone of an automation card (D-I6-5): on, waiting, problem or off.
export function modeTone(mode) {
  return {automatic: 'on', notification_only: 'held', authorized_awaiting_household_consent: 'held',
    configuration_invalid: 'bad'}[mode] || 'off';
}
