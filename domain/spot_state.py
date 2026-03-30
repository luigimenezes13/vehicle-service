from dataclasses import dataclass

from settings import SpotRegion


@dataclass
class SpotState:
    spot_id: str
    region: SpotRegion
    occupied: bool = False
    current_plate: str | None = None
    plate_confidence: float | None = None
    current_tracking_id: str | None = None
