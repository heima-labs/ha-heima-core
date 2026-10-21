"""Read durable ordinary queue losses for exactly the required streams."""

from dataclasses import dataclass
from sqlite3 import Connection

from ..contracts.history_intervals import HistoryInterval
from ..contracts.location import location_key_json
from ..contracts.observation import ObservationCoverage
from ..contracts.observation_gaps import ObservationGap, assess_observation_coverage
from ..runtime.queue_loss import LossStreamBinding, StreamQueueLoss, validate_loss_stream_bindings


@dataclass(frozen=True, slots=True)
class ReadStreamQueueLossCoverage:
    """Project persisted per-stream loss; never certify full historical coverage.

    The caller supplies a staged required-stream inventory and whether all
    pending loss boundaries are acknowledged. Process gaps, global overflow,
    source availability, retention and other streams remain separate inputs.
    """

    request: HistoryInterval
    required_streams: tuple[LossStreamBinding, ...]
    pending_boundaries_acknowledged: bool

    def __post_init__(self) -> None:
        if not isinstance(self.request, HistoryInterval):
            raise TypeError("Queue-loss coverage requires a bounded interval")
        HistoryInterval.__post_init__(self.request)
        validate_loss_stream_bindings(self.required_streams)
        if type(self.pending_boundaries_acknowledged) is not bool:
            raise TypeError("Pending loss acknowledgement requires a boolean")

    def __call__(self, connection: Connection) -> ObservationCoverage:
        self.__post_init__()
        if not connection.in_transaction:
            raise RuntimeError("Queue-loss coverage requires an explicit transaction")
        trustworthy = self.pending_boundaries_acknowledged
        gaps: list[ObservationGap] = []
        for binding in {item.stream_ref: item for item in self.required_streams}.values():
            expected = (
                binding.stream_ref,
                binding.kind,
                binding.fact_type,
                location_key_json(binding.where),
            )
            cursor = connection.execute(
                """SELECT stream_ref, kind, fact_type, where_key
                   FROM loss_stream_bindings_v1 WHERE stream_ref = ?""",
                (binding.stream_ref,),
            )
            try:
                if cursor.fetchone() != expected:
                    trustworthy = False
            finally:
                cursor.close()
            cursor = connection.execute(
                """SELECT first_lost_at, last_lost_at FROM stream_queue_losses_v1
                   WHERE stream_ref = ? ORDER BY first_lost_at, last_lost_at""",
                (binding.stream_ref,),
            )
            try:
                for first, last in cursor:
                    try:
                        loss = StreamQueueLoss(binding.stream_ref, first, last)
                        gaps.append(
                            ObservationGap(
                                HistoryInterval(loss.first_lost_at, loss.last_lost_at, True, True),
                                "queue_overflow",
                            )
                        )
                    except TypeError, ValueError:
                        trustworthy = False
            finally:
                cursor.close()
        return assess_observation_coverage(
            self.request, tuple(gaps), metadata_trustworthy=trustworthy
        )
