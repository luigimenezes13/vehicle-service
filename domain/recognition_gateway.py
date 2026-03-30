from dataclasses import dataclass
from typing import Protocol

import numpy as np


@dataclass(frozen=True)
class VehicleBoundingBox:
    x: int
    y: int
    width: int
    height: int
    confidence: float


@dataclass(frozen=True)
class FramePresence:
    vehicle_detected: bool
    confidence: float
    plate: str | None = None
    plate_confidence: float | None = None
    vehicle_model: str | None = None
    vehicle_bbox: VehicleBoundingBox | None = None
    ocr_applied: bool = False
    ocr_source: str | None = None


@dataclass(frozen=True)
class SpotRecognition:
    vehicle_detected: bool
    plate: str | None
    confidence: float | None


class RecognitionGateway(Protocol):
    def detect_frame_presence(self, frame_image: np.ndarray) -> FramePresence:
        ...

    def detect_spot(self, spot_id: str, spot_image: np.ndarray) -> SpotRecognition:
        ...
