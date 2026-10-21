"""Assess state availability from selected facts and explicit source-age gaps."""

from ..contracts.history_intervals import HistoryInterval
from ..contracts.observation import ObservationCoverage
from ..contracts.observation_gaps import ObservationGap, assess_observation_coverage
from .history_record_selection import SelectedHistoryStream


def assess_source_availability(
    request: HistoryInterval,
    streams: tuple[SelectedHistoryStream, ...],
    source_age_gaps: tuple[ObservationGap, ...],
    *,
    metadata_trustworthy: bool,
) -> ObservationCoverage:
    """Return only required-stream availability, never full observation proof.

    `streams` comes from one committed historical selection. Source-age gaps
    are separately durable, stream-scoped evidence selected by the caller.
    An absent state predecessor cannot prove availability at request start.
    """
    if not isinstance(request, HistoryInterval):
        raise TypeError("Source availability requires a bounded request")
    HistoryInterval.__post_init__(request)
    if type(streams) is not tuple or type(source_age_gaps) is not tuple:
        raise TypeError("Source availability requires immutable evidence")
    if type(metadata_trustworthy) is not bool:
        raise TypeError("Source boundary trust must be boolean")
    gaps = list(source_age_gaps)
    for gap in gaps:
        if not isinstance(gap, ObservationGap):
            raise TypeError("Source-age gap must be an ObservationGap")
        ObservationGap.__post_init__(gap)
        if gap.reason != "required_stream_unavailable":
            raise ValueError("Source-age gap has an unrelated reason")
    trustworthy = metadata_trustworthy
    for stream in streams:
        if not isinstance(stream, SelectedHistoryStream):
            raise TypeError("Source availability requires selected streams")
        if stream.binding.kind != "state":
            continue
        if stream.predecessor is None:
            trustworthy = False
            continue
        active_start = request.start if not stream.predecessor.fact.how.available else None
        if active_start is not None and stream.predecessor.fact.when < request.start:
            active_start = stream.predecessor.fact.when
        for record in stream.records:
            if record.fact.how.available:
                if active_start is not None and record.fact.when > active_start:
                    gaps.append(
                        ObservationGap(
                            HistoryInterval(active_start, record.fact.when, True, False),
                            "required_stream_unavailable",
                        )
                    )
                active_start = None
            elif active_start is None:
                active_start = record.fact.when
        if active_start is not None:
            gaps.append(
                ObservationGap(
                    HistoryInterval(active_start, request.end, True, request.include_end),
                    "required_stream_unavailable",
                )
            )
    return assess_observation_coverage(request, tuple(gaps), metadata_trustworthy=trustworthy)
