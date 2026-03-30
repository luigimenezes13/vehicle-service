from dataclasses import dataclass, field

from domain.tracked_vehicle_state import TrackedVehicleState


@dataclass
class ParkingState:
    vehicle_in_parking: bool = False
    absent_cycles: int = 0
    tracked_vehicle: TrackedVehicleState | None = None
    tracking_id_by_plate: dict[str, str] = field(default_factory=dict)
