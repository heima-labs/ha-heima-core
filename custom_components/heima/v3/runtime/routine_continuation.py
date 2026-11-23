"""Process-local guard-vetoed routine activations."""

from dataclasses import dataclass

from .routine_decision import RoutinePlan


@dataclass(frozen=True, slots=True)
class OpenContinuation:
    activation_id: str
    signature: tuple[object, ...]


class RoutineContinuationOwner:
    """Retain one open activation per Reaction generation, without persistence or jobs."""

    def __init__(self) -> None:
        self._open: dict[tuple[str, str], OpenContinuation] = {}

    def open(
        self,
        reaction_id: str,
        generation_id: str,
        activation_id: str,
        signature: tuple[object, ...],
    ) -> None:
        self._open[(reaction_id, generation_id)] = OpenContinuation(activation_id, signature)

    def get(self, reaction_id: str, generation_id: str) -> OpenContinuation | None:
        return self._open.get((reaction_id, generation_id))

    def update_signature(
        self, reaction_id: str, generation_id: str, signature: tuple[object, ...]
    ) -> None:
        current = self._open[(reaction_id, generation_id)]
        self._open[(reaction_id, generation_id)] = OpenContinuation(
            current.activation_id, signature
        )

    def retire(self, reaction_id: str, generation_id: str) -> None:
        self._open.pop((reaction_id, generation_id), None)

    def retire_reactions(self, reaction_ids: frozenset[str]) -> None:
        for key in tuple(self._open):
            if key[0] in reaction_ids:
                del self._open[key]

    def retain_automatic(self, pairs: frozenset[tuple[str, str]]) -> None:
        for key in tuple(self._open):
            if key not in pairs:
                del self._open[key]

    def retire_channel(self, channel_key: tuple[str, str], plans: tuple[RoutinePlan, ...]) -> None:
        reaction_ids = frozenset(
            plan.reaction_id
            for plan in plans
            if any(
                (member.actuator_id, member.controlled_channel) == channel_key
                for member in plan.members
            )
        )
        self.retire_reactions(reaction_ids)
