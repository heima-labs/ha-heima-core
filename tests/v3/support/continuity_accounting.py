"""Shared continuity-accounting instant builder."""

from datetime import timedelta

from custom_components.heima.v3.contracts.instants import format_instant, parse_instant

ANCHOR = "2026-01-01T00:00:00.000000+00:00"


def instant(us):
    return format_instant(parse_instant(ANCHOR) + timedelta(microseconds=us))
