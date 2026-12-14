"""Decision rows for shared failing-edit removal."""

import pytest

from custom_components.heima.v3.adapters.ha.failing_edit_recovery import (
    stage_without_failing_edits,
)
from custom_components.heima.v3.runtime.staging_error import StagingFailure


def _edit(kind, object_id):
    return {"owner_layer": "layer2", "object_kind": kind, "object_id": object_id}


def _failure(kind, object_id, *, code="invalid_value", reference_kind=None):
    params = {} if reference_kind is None else {"reference_kind": reference_kind}
    return StagingFailure(code, "/field", "invalid", params).bind("layer2", kind, object_id)


@pytest.mark.asyncio
async def test_initial_failure_removes_edit_before_retry():
    failure = _failure("room", "bad")
    good = _edit("room", "good")

    async def stage(remaining):
        assert remaining["edits"] == [good]
        return "staged"

    staged, failures = await stage_without_failing_edits(
        {"edits": [_edit("room", "bad"), good]}, stage, first_failure=failure
    )
    assert (staged, failures) == ("staged", [failure])


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "missing",
    [None, "owner_layer", "object_kind", "object_id"],
)
async def test_failure_identity_requires_all_three_fields(missing):
    failure = _failure("room", "bad")
    if missing is not None:
        setattr(failure, missing, None)

    async def stage(remaining):
        if len(remaining["edits"]) == 2:
            raise failure
        return "staged"

    bad_edit = _edit("room", "bad")
    if missing is not None:
        bad_edit[missing] = None
    change_set = {"edits": [bad_edit, _edit("room", "good")]}
    if missing is None:
        staged, failures = await stage_without_failing_edits(
            change_set, stage, first_failure=failure
        )
        assert staged == "staged"
        assert failures == [failure]
    else:
        with pytest.raises(StagingFailure) as caught:
            await stage_without_failing_edits(change_set, stage, first_failure=failure)
        assert caught.value is failure


@pytest.mark.asyncio
@pytest.mark.parametrize("candidate", [None, _edit("room", "other"), _edit("room", "bad")])
async def test_failure_edit_match_requires_dictionary_and_identity(candidate):
    failure = _failure("room", "bad")
    edits = [candidate, _edit("room", "good")]

    async def stage(remaining):
        if len(remaining["edits"]) == 2:
            raise failure
        return "staged"

    if candidate == _edit("room", "bad"):
        staged, failures = await stage_without_failing_edits(
            {"edits": edits}, stage, first_failure=failure
        )
        assert staged == "staged"
        assert failures == [failure]
    else:
        with pytest.raises(StagingFailure) as caught:
            await stage_without_failing_edits({"edits": edits}, stage, first_failure=failure)
        assert caught.value is failure


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "code,reference_kind,suppressed",
    [
        ("unknown_reference", "room", True),
        ("invalid_value", "room", False),
        ("unknown_reference", "ha_area", False),
        ("unknown_reference", "unrecognized", False),
    ],
)
async def test_dependent_failure_suppression_needs_code_and_removed_kind(
    code, reference_kind, suppressed
):
    first = _failure("room", "bad")
    second = _failure("actuator", "dependent", code=code, reference_kind=reference_kind)
    change_set = {"edits": [_edit("room", "bad"), _edit("actuator", "dependent")]}

    async def stage(remaining):
        if len(remaining["edits"]) == 2:
            raise first
        raise second

    staged, failures = await stage_without_failing_edits(change_set, stage)
    assert staged is None
    assert failures == ([first] if suppressed else [first, second])
