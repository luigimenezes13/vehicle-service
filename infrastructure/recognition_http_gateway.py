import base64
from datetime import datetime

import cv2
import numpy as np
import requests

from domain.recognition_gateway import (
    FramePresence,
    RecognitionGateway,
    SpotRecognition,
    VehicleBoundingBox,
)
from infrastructure.recognition_contract import (
    FramePresenceRequest,
    FramePresenceResponse,
    SpotRecognitionRequest,
    SpotRecognitionResponse,
)
from settings import settings


class RecognitionHttpGateway(RecognitionGateway):
    def __init__(self):
        self._base_url = settings.recognition_service_base_url.rstrip("/")
        self._timeout = settings.recognition_request_timeout_seconds

    def detect_frame_presence(self, frame_image: np.ndarray) -> FramePresence:
        payload = FramePresenceRequest(
            frame_image_base64=_encode_image(frame_image),
            capture_timestamp=datetime.now().isoformat(),
        )
        response = requests.post(
            f"{self._base_url}/recognition/frame-presence",
            json=payload.model_dump(),
            timeout=self._timeout,
        )
        response.raise_for_status()
        body = FramePresenceResponse.model_validate(response.json())
        vehicle_bbox = _parse_vehicle_bbox(body.vehicle_bbox)
        return FramePresence(
            vehicle_detected=body.vehicle_detected,
            confidence=body.confidence,
            plate=body.plate,
            plate_confidence=body.plate_confidence,
            vehicle_model=body.vehicle_model,
            vehicle_bbox=vehicle_bbox,
            ocr_applied=body.ocr_applied,
            ocr_source=body.ocr_source,
        )

    def detect_spot(self, spot_id: str, spot_image: np.ndarray) -> SpotRecognition:
        payload = SpotRecognitionRequest(
            spot_id=spot_id,
            spot_image_base64=_encode_image(spot_image),
            capture_timestamp=datetime.now().isoformat(),
        )
        response = requests.post(
            f"{self._base_url}/recognition/spot",
            json=payload.model_dump(),
            timeout=self._timeout,
        )
        response.raise_for_status()
        body = SpotRecognitionResponse.model_validate(response.json())
        return SpotRecognition(
            vehicle_detected=body.vehicle_detected,
            plate=body.plate,
            confidence=body.confidence,
        )


def _encode_image(image: np.ndarray) -> str:
    success, encoded = cv2.imencode(".jpg", image)
    if not success:
        raise ValueError("Falha ao codificar imagem para JPEG.")
    return base64.b64encode(encoded.tobytes()).decode("utf-8")


def _parse_vehicle_bbox(raw_bbox: dict[str, int | float] | None) -> VehicleBoundingBox | None:
    if raw_bbox is None:
        return None
    return VehicleBoundingBox(
        x=int(raw_bbox.get("x", 0)),
        y=int(raw_bbox.get("y", 0)),
        width=int(raw_bbox.get("width", 0)),
        height=int(raw_bbox.get("height", 0)),
        confidence=float(raw_bbox.get("confidence", 0.0)),
    )
