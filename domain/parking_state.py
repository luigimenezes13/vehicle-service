from dataclasses import dataclass

from domain.tracked_vehicle_state import TrackedVehicleState


@dataclass
class ParkingState:
    vehicle_in_parking: bool = False
    absent_cycles: int = 0
    tracked_vehicle: TrackedVehicleState | None = None
