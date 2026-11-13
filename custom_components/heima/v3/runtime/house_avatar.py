"""House avatar state and season selection from committed facts.

CA4-189: House avatar placed in the panel header. Displays household state and meteorological
season. State is selected from a fixed precedence over committed facts; season is computed from
the local date and HA latitude, with no weather input. Residents see the selected state; all
other viewers see the season's 'home' image.
"""

from datetime import date
from typing import Literal, cast


AvatarState = Literal[
    "vacation", "away", "guest", "sleeping", "working", "relax", "home"
]
Season = Literal["spring", "summer", "autumn", "winter"]


def select_avatar_state(
    *,
    vacation_active: bool,
    casa_presence_absent: bool,
    guest_active: bool,
    activity_sleeping: bool,
    activity_working: bool,
    activity_relax: bool,
) -> AvatarState:
    """Select avatar state from committed facts in fixed precedence.

    Precedence: vacation > away > guest > sleeping > working > relax > home.
    Each fact is evaluated in order; if false/unavailable, moves to the next.

    Args:
        vacation_active: whether household.planned_absence is active
        casa_presence_absent: whether casa presence is 'absent'
        guest_active: whether household.guest_stay is active
        activity_sleeping: whether casa-scoped activity.sleeping claim is True
        activity_working: whether casa-scoped activity.working claim is True
        activity_relax: whether casa-scoped activity.relax claim is True

    Returns:
        Avatar state, never None.
    """
    if vacation_active:
        return "vacation"
    if casa_presence_absent:
        return "away"
    if guest_active:
        return "guest"
    if activity_sleeping:
        return "sleeping"
    if activity_working:
        return "working"
    if activity_relax:
        return "relax"
    return "home"


def meteorological_season(local_date: date, ha_latitude: float | None) -> Season:
    """Compute meteorological season for local date, accounting for hemisphere.

    Meteorological seasons (fixed calendar months): Mar–May spring, Jun–Aug summer,
    Sep–Nov autumn, Dec–Feb winter. For negative latitude (Southern hemisphere),
    shift by six months.

    Args:
        local_date: date in the HA time zone
        ha_latitude: HA latitude setting (degrees), or None

    Returns:
        Meteorological season.
    """
    month = local_date.month
    # Meteorological seasons: spring (3-5), summer (6-8), autumn (9-11), winter (12, 1-2)
    if month in (3, 4, 5):
        base = "spring"
    elif month in (6, 7, 8):
        base = "summer"
    elif month in (9, 10, 11):
        base = "autumn"
    else:  # 12, 1, 2
        base = "winter"

    # Shift by six months for Southern hemisphere (negative latitude)
    if ha_latitude is not None and ha_latitude < 0:
        shift: dict[str, Season] = {
            "spring": "autumn",
            "summer": "winter",
            "autumn": "spring",
            "winter": "summer",
        }
        return cast(Season, shift[base])
    return cast(Season, base)
