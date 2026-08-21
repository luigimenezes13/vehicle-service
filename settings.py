from typing import Literal

from pydantic import BaseModel
from pydantic_settings import BaseSettings


class SpotRegion(BaseModel):
    x: int
    y: int
    width: int
    height: int


class VehicleSettings(BaseSettings):
    camera_resolution_width: int = 4608
    camera_resolution_height: int = 2592
    capture_interval_seconds: int = 5

    # Lores stream (encode-friendly) usado pelo MediaMTX/RTSP publish.
    stream_lores_width: int = 1280
    stream_lores_height: int = 720
    stream_h264_bitrate: int = 2_000_000

    # Coordenadas calibradas para a vaga unica com base na imagem de referencia
    # (proporcao 16:9, equivalente a captura 4608x2592).
    spot_a: SpotRegion = SpotRegion(x=1350, y=315, width=2790, height=2277)
    spot_b: SpotRegion = SpotRegion(x=2304, y=0, width=2304, height=2592)
    spot_b_enabled: bool = False

    api_base_url: str = "http://localhost:8000"
    api_timeout_seconds: int = 10
    transit_confirmation_cycles: int = 2
    occupation_confirmation_cycles: int = 2
    lens_position: float | None = None
    recognition_heartbeat_enabled: bool = True
    recognition_log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = (
        "INFO"
    )
    recognition_service_base_url: str = "http://localhost:9000"
    recognition_request_timeout_seconds: int = 8

    # Camera registration in parking-manager + stream/heartbeat config.
    camera_id: str | None = None
    parking_manager_base_url: str = "http://localhost:3000"
    parking_manager_timeout_seconds: int = 5
    stream_enabled: bool = True
    stream_rtsp_target: str = "rtsp://127.0.0.1:8554/cam-default"
    # Sonda de saude do stream: o HLS local devolve 404 quando o path
    # perdeu o publisher, que e o sintoma da camera cinza no dashboard.
    stream_hls_probe_base_url: str = "http://127.0.0.1:8888"
    stream_health_check_interval_seconds: int = 60
    stream_health_timeout_seconds: float = 5.0
    # O HLS de baixa latencia demora a montar o muxer e a primeira sonda
    # pode expirar com o stream saudavel: exige falhas consecutivas.
    stream_health_failures_before_restart: int = 2
    # Uma camera de vaga nunca foca a 24 cm; recusa a medida absurda em
    # vez de travar a lente no objeto errado.
    lens_position_min_distance_meters: float = 0.8
    heartbeat_enabled: bool = True
    heartbeat_interval_seconds: int = 10

    model_config = {"env_prefix": "VEHICLE_"}

    def configured_spots(self) -> list[tuple[str, SpotRegion]]:
        spots = [("A", self.spot_a)]
        if self.spot_b_enabled:
            spots.append(("B", self.spot_b))
        return spots


settings = VehicleSettings()
