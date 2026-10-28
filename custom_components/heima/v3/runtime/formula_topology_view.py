"""Closed, frozen candidate Topology reads for Formula binding validators."""

from dataclasses import dataclass
from hashlib import sha256
from types import MappingProxyType
from typing import Mapping

from ..contracts.canonical_json import canonical_json_bytes
from .topology_staging import CompassOrientation, OpeningType, StagedTopology


@dataclass(frozen=True, slots=True)
class FrozenFormulaOpening:
    opening_id: str
    room_id: str
    type: OpeningType
    orientation: CompassOrientation | None
    other_side: str
    fingerprint: str


@dataclass(frozen=True, slots=True, init=False)
class FrozenTopologyView:
    """Expose only opening geometry and semantic fingerprints, never live registry I/O."""

    openings: Mapping[str, FrozenFormulaOpening]
    fingerprint: str

    def __init__(self) -> None:
        raise TypeError("Freeze a staged candidate Topology")

    def opening(self, opening_id: str) -> FrozenFormulaOpening:
        try:
            return self.openings[opening_id]
        except KeyError as error:
            raise ValueError("Formula opening is absent from candidate Topology") from error


def freeze_formula_topology(topology: StagedTopology) -> FrozenTopologyView:
    if type(topology) is not StagedTopology:
        raise TypeError("Formula Topology needs a staged candidate")
    openings: dict[str, FrozenFormulaOpening] = {}
    for opening in topology.openings:
        fields = (
            opening.opening_id,
            opening.room_id,
            opening.type,
            opening.orientation,
            opening.other_side,
        )
        digest = sha256(canonical_json_bytes(fields)).hexdigest()
        openings[opening.opening_id] = FrozenFormulaOpening(*fields, digest)
    full = sha256(
        canonical_json_bytes(
            tuple((key, item.fingerprint) for key, item in sorted(openings.items()))
        )
    ).hexdigest()
    view = object.__new__(FrozenTopologyView)
    object.__setattr__(view, "openings", MappingProxyType(openings))
    object.__setattr__(view, "fingerprint", full)
    return view
