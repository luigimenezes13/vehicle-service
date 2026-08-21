import logging
import time
from typing import Callable
from urllib.parse import urlparse

import requests

from infrastructure.camera_picamera2 import PiCameraGateway
from settings import settings

logger = logging.getLogger(__name__)


def _probe_hls(url: str, timeout: float) -> bool:
    """O servidor devolve 404 no path quando ninguem esta publicando nele."""
    try:
        return requests.get(url, timeout=timeout).status_code == 200
    except requests.RequestException:
        return False


class PiCameraStreamPublisher:
    """Adapter que delega a publicacao do stream ao PiCameraGateway.

    O encoder morre em silencio quando a escrita RTSP falha: a excecao fica na
    thread do encoder, o servico segue capturando e o video nunca volta. Por isso
    o adapter nao confia no proprio estado — ele pergunta ao servidor de midia se
    o stream ainda esta chegando.
    """

    def __init__(
        self,
        camera: PiCameraGateway,
        rtsp_target: str,
        probe: Callable[[str, float], bool] = _probe_hls,
        now: Callable[[], float] = time.monotonic,
    ):
        self._camera = camera
        self._rtsp_target = rtsp_target
        self._probe = probe
        self._now = now
        self._last_check = 0.0
        self._consecutive_failures = 0

    def start(self) -> None:
        try:
            self._camera.start_streaming(self._rtsp_target)
            self._last_check = self._now()
        except Exception as error:
            logger.error("Falha ao iniciar stream RTSP em %s: %s", self._rtsp_target, error)

    def stop(self) -> None:
        self._camera.stop_streaming()

    def is_active(self) -> bool:
        return self._camera.is_streaming()

    def ensure_active(self) -> None:
        if not self._camera.is_streaming():
            return
        if not self._due(self._last_check, settings.stream_health_check_interval_seconds):
            return

        self._last_check = self._now()
        if self._probe(self._health_url(), settings.stream_health_timeout_seconds):
            self._consecutive_failures = 0
            return

        self._consecutive_failures += 1
        if self._consecutive_failures < settings.stream_health_failures_before_restart:
            logger.warning(
                "Sonda do stream falhou (%d de %d) — aguardando confirmacao",
                self._consecutive_failures,
                settings.stream_health_failures_before_restart,
            )
            return

        logger.error(
            "Stream RTSP caiu sem aviso — %s nao esta mais publicando",
            self._rtsp_target,
        )
        self._consecutive_failures = 0
        self._restart()

    def _restart(self) -> None:
        # O proprio intervalo de checagem espaca as tentativas: se religar
        # falhar, a proxima checagem tenta de novo.
        try:
            self._camera.stop_streaming()
            self._camera.start_streaming(self._rtsp_target)
            logger.info("Stream RTSP religado em %s", self._rtsp_target)
        except Exception as error:
            logger.error("Falha ao religar o stream RTSP: %s", error)

    def _due(self, last: float, interval: float) -> bool:
        return (self._now() - last) >= interval

    def _health_url(self) -> str:
        path = urlparse(self._rtsp_target).path.strip("/") or "cam-default"
        return f"{settings.stream_hls_probe_base_url.rstrip('/')}/{path}/index.m3u8"
