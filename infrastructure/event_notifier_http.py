import logging
from datetime import datetime

import requests

from settings import settings

logger = logging.getLogger(__name__)


class EventNotifierHttp:
    def notify_vehicle_entered(
        self,
        tracking_id: str,
        plate: str | None,
        plate_confidence: float | None,
        vehicle_model: str | None,
    ):
        self._send(
            {
                "event": "vehicle.entered",
                "tracking_id": tracking_id,
                "plate": plate,
                "plate_confidence": plate_confidence if plate_confidence is not None else 0.0,
                "vehicle_model": vehicle_model,
                "timestamp": datetime.now().isoformat(),
            }
        )

    def notify_vehicle_exited(
        self,
        tracking_id: str,
        plate: str | None,
        plate_confidence: float | None,
        vehicle_model: str | None,
    ):
        self._send(
            {
                "event": "vehicle.exited",
                "tracking_id": tracking_id,
                "plate": plate,
                "plate_confidence": plate_confidence if plate_confidence is not None else 0.0,
                "vehicle_model": vehicle_model,
                "timestamp": datetime.now().isoformat(),
            }
        )

    def notify_spot_occupied(
        self,
        spot_id: str,
        tracking_id: str | None,
        plate: str | None,
        confidence: float | None,
        identification_source: str,
    ):
        self._send(
            {
                "event": "spot.occupied",
                "spot_id": spot_id,
                "tracking_id": tracking_id,
                "plate": plate,
                "confidence": confidence if confidence is not None else 0.0,
                "identification_source": identification_source,
                "timestamp": datetime.now().isoformat(),
            }
        )

    def notify_spot_released(self, spot_id: str, tracking_id: str | None):
        self._send(
            {
                "event": "spot.released",
                "spot_id": spot_id,
                "tracking_id": tracking_id,
                "timestamp": datetime.now().isoformat(),
            }
        )

    def _send(self, payload: dict):
        url = f"{settings.api_base_url}/events"
        try:
            response = requests.post(url, json=payload, timeout=settings.api_timeout_seconds)
            response.raise_for_status()
            logger.info("Evento enviado: %s", payload["event"])
        except requests.RequestException as error:
            logger.error("Falha ao enviar evento: %s", error)
