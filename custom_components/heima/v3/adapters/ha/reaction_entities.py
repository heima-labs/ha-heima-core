"""Automation-state catalog and read-only projection feed for HA sensors."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ...runtime.change_set_preview import ChangeSetPreview
from ...runtime.reaction_authority import FrozenReactionAuthorityView, ReactionMode
from ...runtime.reaction_descriptor_labels import validate_reaction_descriptor_labels
from ...runtime.reaction_presentation import render_reaction_name
from ...runtime.routine_decision import load_routine_plans

_RESOURCE_DIR = Path(__file__).resolve().parents[2] / "resources"
_MODE_STATES = {
    "notification_only": "trial",
    "authorized_awaiting_household_consent": "awaiting_consent",
    "automatic": "automatic",
}


@dataclass(frozen=True, slots=True)
class ReactionEntityDefinition:
    reaction_id: str
    descriptor_id: str
    room_id: str
    ha_area_id: str | None
    room_display_name: str | None
    reaction_display_name: str | None = None

    @property
    def unique_id(self) -> str:
        return "heima_v3_automation_" + self.reaction_id


def automation_state_from_mode(mode: ReactionMode) -> str:
    """Map only installed Layer-5 modes; Layer-6 blocked is not fabricated."""
    return _MODE_STATES[mode]


class ReactionAutomationFeed:
    """Rebuild on catalog commits and typed authority transitions, never poll."""

    def __init__(self) -> None:
        self.definitions: dict[str, ReactionEntityDefinition] = {}
        self.states: dict[str, str | None] = {}
        self._invalidated: set[str] = set()
        self._fingerprint: str | None = None
        self._catalog_listeners: set[Callable[[], None]] = set()
        self._state_listeners: set[Callable[[str], None]] = set()
        resources = {
            locale: json.loads((_RESOURCE_DIR / f"{locale}.json").read_text())
            for locale in ("en", "it")
        }
        self.labels = validate_reaction_descriptor_labels(("routine.actuation_bundle",), resources)

    def listen_catalog(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._catalog_listeners.add(listener)
        listener()
        return lambda: self._catalog_listeners.discard(listener)

    def listen_state(self, listener: Callable[[str], None]) -> Callable[[], None]:
        self._state_listeners.add(listener)
        return lambda: self._state_listeners.discard(listener)

    def activate(self, preview: ChangeSetPreview) -> None:
        """Invalidate old modes until the new authority projection is rebuilt."""
        definitions = {}
        catalog = {
            item["reaction_id"]: item.get("display_name")
            for item in json.loads(preview.records[3].definition_bytes)["definitions"]
        }
        for plan in load_routine_plans(preview.records[3]):
            room_id = plan.subject.room_id
            if room_id is None:
                raise ValueError("A configured routine Reaction needs a Room subject")
            room = preview.registry.rooms.by_id[room_id]
            definition = ReactionEntityDefinition(
                plan.reaction_id,
                plan.descriptor_id,
                room_id,
                room.ha_area_id,
                room.display_name,
                catalog[plan.reaction_id],
            )
            definitions[definition.unique_id] = definition
        invalidated = {
            dependent.removeprefix("layer5:")
            for dependent in preview.producers.manifest.invalidated_dependents
            if dependent.startswith("layer5:")
        }
        self._invalidated = invalidated
        self._fingerprint = preview.records[3].ref.definition_fingerprint
        self.definitions = definitions
        self.states = {
            unique_id: "invalid" if definition.reaction_id in invalidated else None
            for unique_id, definition in definitions.items()
        }
        for listener in tuple(self._catalog_listeners):
            listener()
        for unique_id in definitions:
            self._publish_state(unique_id)

    def apply_authority(self, view: FrozenReactionAuthorityView) -> None:
        """Ignore an old-generation read result and publish only current heads."""
        if view.layer5_generation_fingerprint != self._fingerprint:
            return
        modes = {reaction_id: mode for reaction_id, _generation, mode in view.active_modes}
        for unique_id, definition in self.definitions.items():
            state = (
                "invalid"
                if definition.reaction_id in self._invalidated
                else automation_state_from_mode(modes[definition.reaction_id])
                if definition.reaction_id in modes
                else None
            )
            if self.states.get(unique_id) != state:
                self.states[unique_id] = state
                self._publish_state(unique_id)

    def clear(self) -> None:
        self.definitions = {}
        self.states = {}
        self._invalidated.clear()
        self._fingerprint = None
        for listener in tuple(self._catalog_listeners):
            listener()

    def translated_name(
        self, definition: ReactionEntityDefinition, *, locale: str, subject_name: str
    ) -> str:
        return render_reaction_name(
            definition.descriptor_id,
            subject_effective_name=subject_name,
            locale=locale if locale in self.labels else "en",
            labels=self.labels,
            display_name=definition.reaction_display_name,
        )

    def _publish_state(self, unique_id: str) -> None:
        for listener in tuple(self._state_listeners):
            listener(unique_id)
