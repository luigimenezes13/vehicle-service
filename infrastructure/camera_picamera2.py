import logging
from dataclasses import dataclass

import numpy as np

from settings import settings

logger = logging.getLogger(__name__)


@dataclass
class CapturedFrame:
    image: np.ndarray
    width: int
    height: int


class PiCameraGateway:
    """Wrapper sobre picamera2 com dois streams: main (still alta) + lores (encode video)."""

    def __init__(self):
        self._picamera = None
        self._encoder = None
        self._output = None
        self._streaming = False

    def start(self):
        from picamera2 import Picamera2

        self._picamera = Picamera2()
        capture_config = self._picamera.create_video_configuration(
            main={
                "size": (
                    settings.camera_resolution_width,
                    settings.camera_resolution_height,
                ),
                "format": "YUV420",
            },
            lores={
                "size": (settings.stream_lores_width, settings.stream_lores_height),
                "format": "YUV420",
            },
            encode="lores",
        )
        self._picamera.configure(capture_config)
        self._picamera.start()
        logger.info(
            "Camera iniciada main=%dx%d lores=%dx%d",
            settings.camera_resolution_width,
            settings.camera_resolution_height,
            settings.stream_lores_width,
            settings.stream_lores_height,
        )

    def capture(self) -> CapturedFrame:
        image = self._picamera.capture_array("main")
        height, width = image.shape[:2]
        return CapturedFrame(image=image, width=width, height=height)

    def start_streaming(self, rtsp_target: str):
        if self._streaming:
            return
        if self._picamera is None:
            raise RuntimeError("Camera nao iniciada — chame start() antes de start_streaming()")

        from picamera2.encoders import H264Encoder
        from picamera2.outputs import PyavOutput

        self._encoder = H264Encoder(bitrate=settings.stream_h264_bitrate)
        self._output = PyavOutput(rtsp_target, format="rtsp")
        self._picamera.start_encoder(self._encoder, self._output, name="lores")
        self._streaming = True
        logger.info("Stream RTSP publicando em %s", rtsp_target)

    def stop_streaming(self):
        if not self._streaming:
            return
        try:
            if self._picamera is not None and self._encoder is not None:
                self._picamera.stop_encoder(self._encoder)
        finally:
            self._encoder = None
            self._output = None
            self._streaming = False
            logger.info("Stream RTSP encerrado")

    def is_streaming(self) -> bool:
        return self._streaming

    def stop(self):
        self.stop_streaming()
        if self._picamera:
            self._picamera.stop()
            logger.info("Camera parada")
