import logging

from infrastructure.camera_picamera2 import PiCameraGateway

logger = logging.getLogger(__name__)


class PiCameraStreamPublisher:
    """Adapter que delega a publicacao do stream ao PiCameraGateway."""

    def __init__(self, camera: PiCameraGateway, rtsp_target: str):
        self._camera = camera
        self._rtsp_target = rtsp_target

    def start(self) -> None:
        try:
            self._camera.start_streaming(self._rtsp_target)
        except Exception as error:
            logger.error(
                "Falha ao iniciar stream RTSP em %s: %s", self._rtsp_target, error
            )

    def stop(self) -> None:
        self._camera.stop_streaming()

    def is_active(self) -> bool:
        return self._camera.is_streaming()
