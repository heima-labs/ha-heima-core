"""Shared integration fixtures for generated Room occupancy."""

from dataclasses import replace

import pytest

from custom_components.heima.v3.contracts.timing import Window
from custom_components.heima.v3.runtime import fusion_staging
from custom_components.heima.v3.runtime.fusion_staging import Stability


@pytest.fixture
def fast_room_exit(monkeypatch, request):
    """Keep older cycle integration tests fast while using generated Room rules.

    Mark time-sensitive tests to keep the generated vacancy dwell.
    """
    if request.node.get_closest_marker("generated_room_exit") is not None:
        return
    derive = fusion_staging._derive_room_occupancy

    def with_fast_exit(sensors, rooms, generated_stability=None):
        rules, diagnostics = derive(sensors, rooms, generated_stability)
        return (
            tuple(replace(rule, stability=Stability(to_false=Window(0.04))) for rule in rules),
            diagnostics,
        )

    monkeypatch.setattr(fusion_staging, "_derive_room_occupancy", with_fast_exit)
