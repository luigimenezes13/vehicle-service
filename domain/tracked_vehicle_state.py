from dataclasses import dataclass

from domain.recognition_gateway import VehicleBoundingBox


@dataclass
class TrackedVehicleState:
    tracking_id: str
    plate: str | None = None
    plate_confidence: float | None = None
    vehicle_model: str | None = None
    last_bbox: VehicleBoundingBox | None = None
    current_spot_id: str | None = None
    entered_event_emitted: bool = False
