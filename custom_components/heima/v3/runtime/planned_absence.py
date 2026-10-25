"""Pure planned-absence interval union from frozen calendar and panel inputs."""

from dataclasses import dataclass

from ..contracts.deadlines import Unrepresentable, derive_instant
from ..contracts.instants import EvidenceInstant, parse_instant
from ..contracts.timing import Window
from .declared_context_staging import StagedDeclaredContext
from .frozen_calendar_view import FrozenCalendarView
from .guest_stay import HouseholdDeclaration

_HORIZON = Window(14 * 86400)


@dataclass(frozen=True, slots=True)
class PlannedAbsenceValue:
    active: bool
    start: EvidenceInstant | None
    end: EvidenceInstant | None
    end_beyond_horizon: bool

    def __post_init__(self) -> None:
        if type(self.active) is not bool or type(self.end_beyond_horizon) is not bool:
            raise TypeError("Planned absence flags must be boolean")
        for instant in (self.start, self.end):
            if instant is not None:
                parse_instant(instant)


@dataclass(frozen=True, slots=True)
class PlannedAbsenceEvaluation:
    available: bool
    value: PlannedAbsenceValue | None


def _coalesce(
    intervals: list[tuple[EvidenceInstant, EvidenceInstant]],
) -> tuple[tuple[EvidenceInstant, EvidenceInstant], ...]:
    merged: list[tuple[EvidenceInstant, EvidenceInstant]] = []
    for start, end in sorted(set(intervals)):
        if merged and start <= merged[-1][1]:
            prior_start, prior_end = merged[-1]
            merged[-1] = (prior_start, max(prior_end, end))
        else:
            merged.append((start, end))
    return tuple(merged)


def evaluate_planned_absence(
    staged: StagedDeclaredContext,
    calendar: FrozenCalendarView,
    declarations: tuple[HouseholdDeclaration, ...],
) -> PlannedAbsenceEvaluation:
    """Return only the interval containing this cycle instant, if any."""
    if type(staged) is not StagedDeclaredContext or type(calendar) is not FrozenCalendarView:
        raise TypeError("Planned absence needs staged context and frozen calendar")
    if type(declarations) is not tuple:
        raise TypeError("Planned absence needs immutable panel declarations")
    now = calendar.barrier.when
    horizon_end = derive_instant(now, _HORIZON)
    if isinstance(horizon_end, Unrepresentable):
        raise ValueError("Planned absence horizon cannot be represented")
    intervals: list[tuple[EvidenceInstant, EvidenceInstant]] = []
    for declaration in declarations:
        if type(declaration) is not HouseholdDeclaration:
            raise TypeError("Planned absence needs concrete panel declarations")
        declaration.__post_init__()
        if declaration.fact_type != "household.planned_absence":
            continue
        assert declaration.end is not None
        if declaration.start <= now < declaration.end:
            intervals.append((declaration.start, declaration.end))
    source = staged.by_fact_type.get("household.planned_absence")
    if source is not None:
        classifier = staged.classifiers[source.fact_type]
        for entity_id in source.calendar_entity_ids:
            requirement_id = f"layer2.declared_context.planned_absence.{entity_id}"
            active = calendar.active(requirement_id)
            upcoming = calendar.upcoming(requirement_id)
            if active.status == "failed" or upcoming.status == "failed":
                return PlannedAbsenceEvaluation(False, None)
            for window in (*active.windows, *upcoming.windows):
                if classifier.classify((window.summary,)) is not None:
                    intervals.append((window.start, window.end))
    for start, end in _coalesce(intervals):
        if start <= now < end:
            beyond = end > horizon_end
            return PlannedAbsenceEvaluation(
                True, PlannedAbsenceValue(True, start, horizon_end if beyond else end, beyond)
            )
    return PlannedAbsenceEvaluation(True, PlannedAbsenceValue(False, None, None, False))
