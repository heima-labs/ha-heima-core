"""Load the shipped Reaction presentation labels at the HA boundary."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Mapping

from ...runtime.reaction_descriptor_labels import (
    SHIPPED_REACTION_LOCALES,
    validate_reaction_descriptor_labels,
)
from ...runtime.reaction_descriptors import ROUTINE_ACTUATION_BUNDLE

_RESOURCE_DIR = Path(__file__).resolve().parents[2] / "resources"


@lru_cache(maxsize=1)
def reaction_descriptor_labels() -> Mapping[str, Mapping[str, str]]:
    resources = {
        locale: json.loads((_RESOURCE_DIR / f"{locale}.json").read_text())
        for locale in SHIPPED_REACTION_LOCALES
    }
    return validate_reaction_descriptor_labels(
        (ROUTINE_ACTUATION_BUNDLE.reaction_descriptor_id,), resources
    )
