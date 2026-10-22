"""Immediate, replay-safe audit checkpoint for process-local recovery requests."""

import json
from dataclasses import dataclass
from sqlite3 import Connection
from typing import cast

from ..contracts.canonical_json import canonical_json_bytes
from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.location import location_from_key
from ..runtime.recovery_confirmation import (
    PendingRecoveryTransition,
    RecoveryConfirmationProposal,
    RecoveryConfirmationRequest,
    RecoveryRequestState,
)

_STATES = frozenset({"open", "approved", "dismissed", "invalidated", "cancelled", "expired"})
_LIMIT = 8192


def prepare_recovery_confirmation_schema(connection: Connection) -> None:
    if not connection.in_transaction:
        raise RuntimeError("Recovery confirmation schema needs a transaction")
    connection.execute(
        """CREATE TABLE IF NOT EXISTS recovery_confirmation_requests_v1 (
            request_id TEXT PRIMARY KEY CHECK(request_id <> ''),
            recovery_episode_id TEXT NOT NULL CHECK(recovery_episode_id <> ''),
            actuator_id TEXT NOT NULL CHECK(actuator_id <> ''),
            controlled_channel TEXT NOT NULL CHECK(controlled_channel <> ''),
            state TEXT NOT NULL CHECK(state IN
                ('open','approved','dismissed','invalidated','cancelled','expired')),
            envelope_bytes BLOB NOT NULL
        ) STRICT"""
    ).close()
    connection.execute(
        """CREATE UNIQUE INDEX IF NOT EXISTS recovery_confirmation_one_open_v1
            ON recovery_confirmation_requests_v1(recovery_episode_id, actuator_id, controlled_channel)
            WHERE state = 'open'"""
    ).close()


def _encode(transition: PendingRecoveryTransition) -> bytes:
    if type(transition) is not PendingRecoveryTransition:
        raise TypeError("Recovery checkpoint needs a typed transition")
    request = transition.request
    proposal = transition.proposal
    request.__post_init__()
    proposal.__post_init__()
    if request.recovery_episode_id != proposal.recovery_episode_id:
        raise ValueError("Recovery checkpoint episode mismatch")
    if request.actuator_channel_id != proposal.controlled_channel:
        raise ValueError("Recovery checkpoint channel mismatch")
    if transition.actor_ref is not None and (
        type(transition.actor_ref) is not str or not transition.actor_ref
    ):
        raise ValueError("Recovery confirmation actor reference is invalid")
    if (request.state in ("approved", "dismissed")) != (transition.actor_ref is not None):
        raise ValueError("Recovery confirmation actor reference does not match state")
    parse_instant(request.created_at)
    parse_instant(request.expires_at)
    parse_instant(transition.occurred_at)
    encoded = canonical_json_bytes(
        {
            "request": request,
            "proposal": {
                "recovery_episode_id": proposal.recovery_episode_id,
                "actuator_id": proposal.actuator_id,
                "controlled_channel": proposal.controlled_channel,
                "subject": proposal.subject.key,
                "proposed_facets": proposal.proposed_facets,
                "proposal_fingerprint": proposal.proposal_fingerprint,
            },
            "occurred_at": transition.occurred_at,
            "actor_ref": transition.actor_ref,
        }
    )
    if len(encoded) > _LIMIT:
        raise ValueError("Recovery confirmation envelope exceeds 8 KiB")
    return encoded


@dataclass(frozen=True, slots=True)
class WriteRecoveryConfirmationTransition:
    transition: PendingRecoveryTransition

    def __call__(self, connection: Connection) -> bool:
        if not connection.in_transaction:
            raise RuntimeError("Recovery confirmation write needs a transaction")
        encoded = _encode(self.transition)
        request = self.transition.request
        proposal = self.transition.proposal
        existing = connection.execute(
            "SELECT state, envelope_bytes FROM recovery_confirmation_requests_v1 WHERE request_id = ?",
            (request.request_id,),
        ).fetchone()
        if existing is not None:
            if existing == (request.state, encoded):
                return False
            if existing[0] != "open" or request.state == "open":
                raise ValueError("Recovery confirmation transition is stale")
            changed = connection.execute(
                """UPDATE recovery_confirmation_requests_v1 SET state = ?, envelope_bytes = ?
                   WHERE request_id = ? AND state = 'open'""",
                (request.state, encoded, request.request_id),
            ).rowcount
            if changed != 1:
                raise RuntimeError("Recovery confirmation compare-and-swap failed")
            return True
        if request.state != "open":
            raise ValueError("Recovery terminal transition has no open request")
        connection.execute(
            "INSERT INTO recovery_confirmation_requests_v1 VALUES (?, ?, ?, ?, ?, ?)",
            (
                request.request_id,
                request.recovery_episode_id,
                proposal.actuator_id,
                request.actuator_channel_id,
                request.state,
                encoded,
            ),
        ).close()
        return True


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate recovery confirmation JSON key")
        result[key] = value
    return result


def _reject_constant(value: str) -> object:
    raise ValueError(f"Recovery confirmation has a non-JSON number: {value}")


def read_recovery_confirmation_requests(
    connection: Connection,
) -> tuple[PendingRecoveryTransition, ...]:
    """Read prior-run audit records; caller must invalidate opens before new requests."""
    if not connection.in_transaction:
        raise RuntimeError("Recovery confirmation read needs a transaction")
    rows = connection.execute(
        """SELECT request_id, recovery_episode_id, actuator_id, controlled_channel,
                  state, envelope_bytes FROM recovery_confirmation_requests_v1 ORDER BY request_id"""
    ).fetchall()
    result = []
    for request_id, episode_id, actuator_id, channel, state, encoded in rows:
        if type(encoded) is not bytes or len(encoded) > _LIMIT:
            raise ValueError("Recovery confirmation envelope is not bounded bytes")
        data = json.loads(
            encoded.decode("utf-8"),
            object_pairs_hook=_unique,
            parse_constant=_reject_constant,
        )
        if type(data) is not dict or set(data) != {
            "request",
            "proposal",
            "occurred_at",
            "actor_ref",
        }:
            raise ValueError("Recovery confirmation envelope shape is invalid")
        r = data["request"]
        p = data["proposal"]
        if type(r) is not dict or type(p) is not dict or state not in _STATES:
            raise ValueError("Recovery confirmation record is invalid")
        if set(r) != {
            "request_id",
            "recovery_episode_id",
            "actuator_channel_id",
            "generation_fingerprint",
            "proposal_fingerprint",
            "created_at",
            "expires_at",
            "state",
        } or set(p) != {
            "recovery_episode_id",
            "actuator_id",
            "controlled_channel",
            "subject",
            "proposed_facets",
            "proposal_fingerprint",
        }:
            raise ValueError("Recovery confirmation fields are invalid")
        proposal = RecoveryConfirmationProposal(
            p["recovery_episode_id"],
            p["actuator_id"],
            p["controlled_channel"],
            location_from_key(tuple(p["subject"])),
            tuple(tuple(item) for item in p["proposed_facets"]),
            p["proposal_fingerprint"],
        )
        proposal.__post_init__()
        request = RecoveryConfirmationRequest(
            r["request_id"],
            r["recovery_episode_id"],
            r["actuator_channel_id"],
            r["generation_fingerprint"],
            r["proposal_fingerprint"],
            EvidenceInstant(r["created_at"]),
            EvidenceInstant(r["expires_at"]),
            cast(RecoveryRequestState, r["state"]),
        )
        transition = PendingRecoveryTransition(
            request,
            proposal,
            EvidenceInstant(data["occurred_at"]),
            0,
            actor_ref=data["actor_ref"],
        )
        if (
            request_id != request.request_id
            or episode_id != request.recovery_episode_id
            or actuator_id != proposal.actuator_id
            or channel != proposal.controlled_channel
            or state != request.state
            or _encode(transition) != encoded
        ):
            raise ValueError("Recovery confirmation row and envelope differ")
        result.append(transition)
    return tuple(result)
