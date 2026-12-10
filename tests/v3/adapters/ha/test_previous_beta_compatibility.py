"""Start the current build on a committed configuration from the prior beta."""

import json
import re
import shutil
from pathlib import Path

import pytest

from custom_components.heima.v3.adapters.ha.startup import start_ha_runtime

ROOT = Path(__file__).resolve().parents[4]
FIXTURES = ROOT / "tests/fixtures/v3/released_builds"


@pytest.mark.asyncio
async def test_previous_beta_committed_configuration_starts(tmp_path: Path) -> None:
    manifest = json.loads((ROOT / "custom_components/heima/manifest.json").read_text())
    match = re.fullmatch(r"3\.0\.0b([1-9][0-9]*)", manifest["version"])
    assert match is not None, "The compatibility fixture test requires a 3.0.0 beta version"
    beta_number = int(match.group(1))
    if beta_number == 1:
        pytest.skip("3.0.0b1 has no previous released beta database")

    previous = FIXTURES / f"3.0.0b{beta_number - 1}" / "v3.sqlite3"
    assert previous.is_file(), f"Missing previous released beta fixture: {previous}"
    candidate = tmp_path / "v3.sqlite3"
    shutil.copyfile(previous, candidate)

    runtime = await start_ha_runtime(candidate)
    try:
        assert runtime.stored_composition is not None
        assert runtime.stored_composition.manifest is not None
        assert runtime.stored_composition.layers
    finally:
        await runtime.aclose()
