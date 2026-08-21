import logging
from dataclasses import dataclass

import numpy as np

from settings import settings

logger = logging.getLogger(__name__)


def _is_plausible_focus(dioptres: float) -> bool:
    """LensPosition vem em dioptrias (1/metro); 0 é infinito e sempre serve."""
    if dioptres <= 0:
        return True

    return (1 / dioptres) >= settings.lens_position_min_distance_meters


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
        self._lock_focus()

    def _lock_focus(self):
        """Trava o foco: a camera vigia uma vaga fixa, a distancia nao muda.

        Sem isso a lente fica onde o driver a deixou e a nitidez deriva ao longo
        das horas — foi a causa da deteccao instavel e da confusao 6/G no OCR.
        """
        from libcamera import controls

        if settings.lens_position is not None:
            self._apply_manual_focus(controls, settings.lens_position, source="configurada")
            return

        # Sem posicao configurada: uma varredura de autofoco e depois trava no
        # valor encontrado, o que dispensa medir a distancia com trena.
        #
        # A varredura e metrada na regiao da vaga. Medindo o quadro inteiro, o
        # autofoco trava na parede que fica colada na camera — e foi o que
        # aconteceu quando o servico subiu com a vaga vazia.
        try:
            self._picamera.set_controls(
                {
                    "AfMode": controls.AfModeEnum.Auto,
                    "AfMetering": controls.AfMeteringEnum.Windows,
                    "AfWindows": [self._focus_window()],
                }
            )
            if not self._picamera.autofocus_cycle():
                logger.warning("Autofoco nao convergiu; lente segue no padrao do driver")
                return
            measured = self._picamera.capture_metadata().get("LensPosition")
        except Exception as error:
            logger.warning("Autofoco indisponivel (%s); lente segue no padrao", error)
            return

        if measured is None:
            logger.warning("Autofoco sem LensPosition no metadata; lente nao travada")
            return

        if not _is_plausible_focus(float(measured)):
            logger.warning(
                "Autofoco convergiu em %.3f dioptrias (~%.2f m), perto demais para uma "
                "vaga — provavelmente travou em obstaculo ou a vaga estava vazia. "
                "Lente nao travada; defina VEHICLE_LENS_POSITION com o carro estacionado.",
                measured,
                1 / float(measured) if measured else 0.0,
            )
            return

        self._apply_manual_focus(controls, float(measured), source="medida no boot")

    def _focus_window(self) -> tuple[int, int, int, int]:
        """Janela de autofoco = a vaga monitorada, no espaco do ScalerCrop."""
        _, region = settings.configured_spots()[0]
        scale_x = self._picamera.camera_properties["PixelArraySize"][0] / (
            settings.camera_resolution_width
        )
        scale_y = self._picamera.camera_properties["PixelArraySize"][1] / (
            settings.camera_resolution_height
        )
        return (
            int(region.x * scale_x),
            int(region.y * scale_y),
            int(region.width * scale_x),
            int(region.height * scale_y),
        )

    def _apply_manual_focus(self, controls, position: float, source: str):
        self._picamera.set_controls(
            {"AfMode": controls.AfModeEnum.Manual, "LensPosition": position}
        )
        distance = "infinito" if position == 0 else f"~{1 / position:.2f} m"
        logger.info(
            "Foco travado em LensPosition=%.3f (%s) — distancia %s",
            position,
            source,
            distance,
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
