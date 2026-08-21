import logging
from datetime import datetime, timezone

import requests

from settings import settings

logger = logging.getLogger(__name__)


# Placa em branco nao e placa: o dominio recusa "" e o evento morre na fila.
# "Nao consegui ler" se expressa com null, que o contrato aceita.
def _plate_or_absent(plate: str | None) -> str | None:
    if plate is None:
        return None

    stripped = plate.strip()
    return stripped if stripped else None


class EventNotifierHttp:
    def notify_vehicle_entered(self, plate: str | None):
        self._send(
            {
                "event": "vehicle.entered",
                "plate": _plate_or_absent(plate),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

    def notify_vehicle_exited(self, plate: str | None):
        self._send(
            {
                "event": "vehicle.exited",
                "plate": _plate_or_absent(plate),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

    def notify_spot_occupied(
        self,
        spot_id: str,
        plate: str | None,
        confidence: float | None,
    ):
        self._send(
            {
                "event": "spot.occupied",
                "spot_id": spot_id,
                "plate": _plate_or_absent(plate),
                "confidence": confidence if confidence is not None else 0.0,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )

    def notify_spot_released(self, spot_id: str, plate: str | None):
        self._send(
            {
                "event": "spot.released",
                "spot_id": spot_id,
                "plate": _plate_or_absent(plate),
                "timestamp": datetime.now(timezone.utc).isoformat(),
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
