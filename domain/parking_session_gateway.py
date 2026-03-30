from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class SessionCorrelation:
    tracking_id: str | None
    plate: str | None
    plate_confidence: float | None
    vehicle_model: str | None
    identification_source: str


class ParkingSessionGateway(Protocol):
    def synchronize_vehicle_entered(self, correlation: SessionCorrelation):
        ...

    def synchronize_spot_occupied(self, spot_id: str, correlation: SessionCorrelation):
        ...

    def synchronize_spot_released(self, spot_id: str, correlation: SessionCorrelation):
        ...

    def synchronize_vehicle_exited(self, correlation: SessionCorrelation):
        ...
