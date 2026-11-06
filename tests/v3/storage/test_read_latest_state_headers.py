"""Bootstrap reads latest state metadata without a current value contract."""

import json
from sqlite3 import connect

import pytest

from custom_components.heima.v3.contracts.canonical_json import canonical_json_bytes
from custom_components.heima.v3.contracts.fact_sources import FactSource, UserActor
from custom_components.heima.v3.contracts.fact_state import state_identity_key
from custom_components.heima.v3.contracts.house_facts import build_house_fact
from custom_components.heima.v3.contracts.instants import EvidenceInstant
from custom_components.heima.v3.contracts.location import Location
from custom_components.heima.v3.runtime.queue_loss import LossStreamBinding
from custom_components.heima.v3.runtime.retry_queue_policy import queued_fact_bytes
from custom_components.heima.v3.runtime.state_acceptance import AppendOrder
from custom_components.heima.v3.storage.queued_fact_codec import decode_latest_state_header
from custom_components.heima.v3.storage.read_latest_state_headers import read_latest_state_headers
from custom_components.heima.v3.storage.sqlite_cycle_batch import prepare_cycle_batch_schema
from custom_components.heima.v3.storage.sqlite_queue_loss import (
    LossBindingWrite,
    prepare_queue_loss_schema,
)


def _fact(fact_type, when, *, available):
    return build_house_fact(
        fact_type=fact_type,
        value={"removed_schema": ["opaque"]} if available else None,
        where=Location("casa"),
        when=EvidenceInstant(when),
        source=FactSource(
            "semantic_resolver",
            "old-resolver",
            configuration_fingerprint="old-version",
            correlation_id="old-cycle",
        ),
        confidence=1 if available else None,
        available=available,
    ).fact


def test_latest_committed_record_suppresses_old_available_and_ignores_unmarked():
    with connect(":memory:") as connection:
        connection.execute("BEGIN")
        prepare_cycle_batch_schema(connection)
        prepare_queue_loss_schema(connection)
        LossBindingWrite(
            (
                LossStreamBinding("old-state", "state", "old.state", Location("casa")),
                LossStreamBinding("removed-kind", "state", "removed.kind", Location("casa")),
            )
        )(connection)
        records = (
            (1, _fact("old.state", "2026-11-05T00:00:01.000000+00:00", available=True)),
            (2, _fact("old.state", "2026-11-05T00:00:02.000000+00:00", available=False)),
            (3, _fact("removed.kind", "2026-11-05T00:00:03.000000+00:00", available=True)),
        )
        for cycle_id, fact in records:
            connection.execute(
                "INSERT INTO cycle_commit_markers_v1 VALUES (?, ?, ?)",
                ("run", cycle_id, fact.when),
            )
            connection.execute(
                "INSERT INTO cycle_facts_v1 VALUES (?, ?, ?, ?, ?)",
                ("run", cycle_id, 1, "state", queued_fact_bytes(fact, AppendOrder(cycle_id, 1))),
            )
        unmarked = _fact("old.state", "2026-11-05T00:00:04.000000+00:00", available=True)
        connection.execute(
            "INSERT INTO cycle_facts_v1 VALUES (?, ?, ?, ?, ?)",
            ("run", 4, 1, "state", queued_fact_bytes(unmarked, AppendOrder(4, 1))),
        )
        headers = {header.key: header for header in read_latest_state_headers(connection)}
    assert headers[state_identity_key("old.state", Location("casa"))].available is False
    removed = headers[state_identity_key("removed.kind", Location("casa"))]
    assert removed.available is True
    assert removed.source.source_id == "old-resolver"
    assert removed.source.configuration_fingerprint == "old-version"


def test_latest_header_preserves_user_actor_without_decoding_the_value():
    source = FactSource(
        "admin_command",
        "old-source",
        source_type="old-command",
        route_fingerprint="old-route",
        actor_type="user",
        correlation_id="original",
        user_actor=UserActor("resident", False),
    )
    fact = build_house_fact(
        fact_type="removed.state",
        value={"old_schema": {"unknown": True}},
        where=Location("casa"),
        when=EvidenceInstant("2026-11-05T00:00:01.000000+00:00"),
        source=source,
        confidence=1,
    ).fact
    header = decode_latest_state_header(queued_fact_bytes(fact, AppendOrder(1, 1)))
    assert header.source == source
    assert header.key == state_identity_key(fact.fact_type, fact.where)


def test_latest_header_rejects_noncanonical_or_duplicate_envelope():
    with pytest.raises(ValueError, match="duplicate"):
        decode_latest_state_header(b'{"fact":{},"fact":{},"order":{}}')
    with pytest.raises(ValueError, match="canonical"):
        decode_latest_state_header(b'{ "fact":{},"order":{} }')


@pytest.mark.parametrize(
    "field,value",
    [("cycle_id", "1"), ("ordinal", 0)],
)
def test_latest_header_rejects_invalid_append_order(field, value):
    fact = _fact("old.state", "2026-11-05T00:00:01.000000+00:00", available=True)
    envelope = json.loads(queued_fact_bytes(fact, AppendOrder(1, 1)))
    envelope["order"][field] = value
    with pytest.raises((TypeError, ValueError)):
        decode_latest_state_header(canonical_json_bytes(envelope))
