"""Pure startup operation replay rules without an HA runtime."""

from typing import cast

import pytest

from custom_components.heima.v3.contracts.generations import ComposedGenerationManifest
from custom_components.heima.v3.runtime.startup_runtime import StartupRuntimeCore


def test_first_start_replay_requires_the_same_request_identity():
    owner = object.__new__(StartupRuntimeCore)
    manifest = cast(ComposedGenerationManifest, object())
    owner._first_start_operation = ("operation-1", "change-1", "admin-1", None, manifest)

    assert owner.replay_first_start("operation-1", "change-1", "admin-1", None) is manifest
    assert owner.replay_first_start("operation-2", "change-1", "admin-1", None) is None
    with pytest.raises(ValueError, match="already used"):
        owner.replay_first_start("operation-1", "change-2", "admin-1", None)
