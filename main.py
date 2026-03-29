import logging
import sys

from fastapi import FastAPI

from api.routes import build_router
from application.process_capture_cycle import ProcessCaptureCycle
from domain.parking_monitor import ParkingMonitor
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


def create_app() -> FastAPI:
    _configure_recognition_logger()
    monitor = ParkingMonitor()
    process_capture_cycle = ProcessCaptureCycle(monitor)

    app = FastAPI(title="LPR Vehicle Service", version="1.0.0")
    app.include_router(build_router(process_capture_cycle))
    return app


app = create_app()


def run_monitor_forever():
    _configure_recognition_logger()
    logger.info("Iniciando Vehicle Monitor (modo continuo)...")
    ParkingMonitor().start()
