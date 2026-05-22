import logging
import threading
import time

import requests

logger = logging.getLogger(__name__)


class HeartbeatPublisher:
    """Envia heartbeat HTTP periodico do vehicle-service para o parking-manager."""

    def __init__(
        self,
        base_url: str,
        camera_id: str,
        interval_seconds: int,
        request_timeout_seconds: int,
    ):
        self._base_url = base_url.rstrip("/")
        self._camera_id = camera_id
        self._interval_seconds = max(1, int(interval_seconds))
        self._request_timeout_seconds = max(1, int(request_timeout_seconds))
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._loop, name="vehicle-heartbeat", daemon=True
        )
        self._thread.start()
        logger.info(
            "Heartbeat publisher iniciado (camera_id=%s, interval=%ds)",
            self._camera_id,
            self._interval_seconds,
        )

    def stop(self) -> None:
        if self._thread is None:
            return
        self._stop_event.set()
        self._thread.join(timeout=self._interval_seconds + 2)
        self._thread = None
        logger.info("Heartbeat publisher parado")

    def _loop(self) -> None:
        url = f"{self._base_url}/cameras/{self._camera_id}/heartbeat"
        backoff_seconds = self._interval_seconds
        while not self._stop_event.is_set():
            try:
                response = requests.post(url, timeout=self._request_timeout_seconds)
                if response.ok:
                    backoff_seconds = self._interval_seconds
                else:
                    logger.warning(
                        "Heartbeat respondeu status=%d body=%s",
                        response.status_code,
                        response.text[:200],
                    )
                    backoff_seconds = min(backoff_seconds * 2, 60)
            except requests.RequestException as error:
                logger.warning("Heartbeat falhou: %s", error)
                backoff_seconds = min(backoff_seconds * 2, 60)
            self._stop_event.wait(backoff_seconds)
