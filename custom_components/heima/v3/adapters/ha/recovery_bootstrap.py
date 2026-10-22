"""Stage A4 owners from one untrusted Recovery bootstrap read and C1 handoff."""

import json
from dataclasses import dataclass
from typing import cast

from ...contracts.instants import EvidenceInstant
from ...runtime.recovery_confirmation import RecoveryConfirmationOwner
from ...runtime.recovery_cycle_owner import RecoveryCycleOwner
from ...runtime.recovery_generation_cutover import RecoveryGenerationCutover
from ...runtime.recovery_generation_handoff import RecoveryGenerationHandoff
from ...runtime.recovery_targets import RecoveryTargets
from ...runtime.response_ingress import ResponseIngress
from ...storage.recovery_checkpoint_owner import RecoveryCheckpointOwner
from ...storage.recovery_confirmation_checkpoint_owner import RecoveryConfirmationCheckpointOwner
from ...storage.sqlite_recovery_checkpoint import (
    prepare_critical_checkpoint_entries,
    prepare_recovery_targets,
)
from ...storage.writer_host import SQLiteWriterHost
from .startup import RecoveryBootstrapSnapshot


@dataclass(frozen=True, slots=True)
class RecoveryBootstrapOwners:
    cycle: RecoveryCycleOwner
    targets: RecoveryTargets
    checkpoint: RecoveryCheckpointOwner
    confirmation: RecoveryConfirmationOwner
    confirmation_checkpoint: RecoveryConfirmationCheckpointOwner
    cutover: RecoveryGenerationCutover


def compose_recovery_bootstrap(
    snapshot: RecoveryBootstrapSnapshot,
    handoff: RecoveryGenerationHandoff,
    host: SQLiteWriterHost,
    ingress: ResponseIngress,
    started_at: EvidenceInstant,
    *,
    run_id: str,
) -> RecoveryBootstrapOwners:
    """Validate persisted trace against the staged generation without authorizing old requests."""
    if type(snapshot) is not RecoveryBootstrapSnapshot:
        raise TypeError("Recovery bootstrap needs its durable snapshot")
    if type(handoff) is not RecoveryGenerationHandoff:
        raise TypeError("Recovery bootstrap needs a staged generation handoff")
    handoff.__post_init__()
    if type(host) is not SQLiteWriterHost or type(ingress) is not ResponseIngress:
        raise TypeError("Recovery bootstrap needs its writer and response ingress")
    observation_set = handoff.observation_set
    stored = snapshot.critical
    matched = stored.for_observation_set(observation_set) if stored is not None else None
    projections = (
        {
            member: cast(dict[str, object], json.loads(projection.canonical_bytes))
            for member, projection in matched
        }
        if matched is not None
        else {}
    )
    entries = prepare_critical_checkpoint_entries(observation_set, projections)
    targets = RecoveryTargets(snapshot.targets)
    checkpoint = RecoveryCheckpointOwner(
        host,
        observation_set,
        committed=entries if matched is not None else None,
        committed_at=stored.completed_at if stored is not None else None,
        committed_targets=prepare_recovery_targets(snapshot.targets),
    )
    checkpoint.replace_observation_set(entries, dict(handoff.active_channels))
    targets.retain_compatible(dict(handoff.active_channels))
    cycle = RecoveryCycleOwner(observation_set, stored, started_at, run_id=run_id)
    confirmation = RecoveryConfirmationOwner(run_id=run_id)
    confirmation.load_pre_restart(snapshot.confirmations)
    confirmation_checkpoint = RecoveryConfirmationCheckpointOwner(checkpoint, confirmation, ingress)
    cutover = RecoveryGenerationCutover(cycle, targets, checkpoint)
    return RecoveryBootstrapOwners(
        cycle, targets, checkpoint, confirmation, confirmation_checkpoint, cutover
    )
