"""Shared builders extracted from storage/test_confirmed_composed_generation.py."""

from custom_components.heima.v3.contracts.generations import (
    ComposedGenerationManifest,
    LayerGenerationRef,
)
from custom_components.heima.v3.runtime.composed_impact import (
    stage_composed_impact,
)
from custom_components.heima.v3.storage.sqlite_composed_generation import (
    ComposedGenerationWrite,
    stage_layer_record,
)


def write(base=None, *, impact_entries=(), version=1):
    refs = tuple(
        LayerGenerationRef(f"layer{number}", f"{number}-{version}", f"fp-{number}-{version}")
        for number in range(2, 7)
    )
    impact = stage_composed_impact(base, refs, impact_entries)
    manifest = ComposedGenerationManifest(
        f"composed-{version}",
        base,
        refs,
        impact.fingerprint,
        (),
        "admin",
        f"2026-10-24T12:00:0{version}.000000+00:00",
    )
    write = ComposedGenerationWrite(
        manifest,
        tuple(stage_layer_record(ref, {"id": ref.generation_id}) for ref in refs),
        (),
    )
    return write, impact
