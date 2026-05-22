import logging
import sys

from fastapi import FastAPI

from api.routes import build_router
from application.process_capture_cycle import ProcessCaptureCycle
from domain.parking_monitor import ParkingMonitor
from infrastructure.camera_picamera2 import PiCameraGateway
from infrastructure.heartbeat_http import HeartbeatPublisher
from infrastructure.stream_publisher_picamera2 import PiCameraStreamPublisher
from settings import settings

LOG_FORMAT = "%(asctime)s [service=vehicle] [%(levelname)s] %(name)s - %(message)s"

logging.basicConfig(
    level=logging.INFO,
    format=LOG_FORMAT,
    handlers=[logging.StreamHandler(sys.stdout)],
    force=True,
)

logger = logging.getLogger(__name__)


def _configure_recognition_logger():
    recognition_logger = logging.getLogger("vehicle.recognition")
    configured_level = getattr(logging, settings.recognition_log_level, logging.INFO)
    recognition_logger.setLevel(configured_level)


def _build_monitor() -> ParkingMonitor:
    camera = PiCameraGateway()
    stream_publisher = (
        PiCameraStreamPublisher(camera=camera, rtsp_target=settings.stream_rtsp_target)
        if settings.stream_enabled
        else None
    )
    heartbeat_publisher = None
    if settings.heartbeat_enabled and settings.camera_id:
        heartbeat_publisher = HeartbeatPublisher(
            base_url=settings.parking_manager_base_url,
            camera_id=settings.camera_id,
            interval_seconds=settings.heartbeat_interval_seconds,
            request_timeout_seconds=settings.parking_manager_timeout_seconds,
        )
    elif settings.heartbeat_enabled:
        logger.warning(
            "VEHICLE_HEARTBEAT_ENABLED=true porem VEHICLE_CAMERA_ID nao configurado; heartbeat desabilitado"
        )
    return ParkingMonitor(
        camera=camera,
        stream_publisher=stream_publisher,
        heartbeat_publisher=heartbeat_publisher,
    )


def create_app() -> FastAPI:
    _configure_recognition_logger()
    monitor = _build_monitor()
    process_capture_cycle = ProcessCaptureCycle(monitor)

    app = FastAPI(title="LPR Vehicle Service", version="1.0.0")
    app.include_router(build_router(process_capture_cycle))
    return app


app = create_app()


def run_monitor_forever():
    _configure_recognition_logger()
    logger.info("Iniciando Vehicle Monitor (modo continuo)...")
    _build_monitor().start()
