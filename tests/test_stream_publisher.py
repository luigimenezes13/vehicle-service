from dataclasses import dataclass, field

import pytest

from infrastructure.stream_publisher_picamera2 import PiCameraStreamPublisher
from settings import settings


@dataclass
class CameraSpy:
    streaming: bool = False
    starts: list[str] = field(default_factory=list)
    stops: int = 0
    fail_next_start: bool = False

    def start_streaming(self, target: str) -> None:
        if self.fail_next_start:
            self.fail_next_start = False
            raise RuntimeError("encoder indisponivel")
        self.starts.append(target)
        self.streaming = True

    def stop_streaming(self) -> None:
        self.stops += 1
        self.streaming = False

    def is_streaming(self) -> bool:
        return self.streaming


class Clock:
    def __init__(self):
        self.value = 1000.0

    def __call__(self) -> float:
        return self.value

    def advance(self, seconds: float) -> None:
        self.value += seconds


TARGET = "rtsp://127.0.0.1:8554/cam-default"


def make_publisher(publishing: bool):
    camera = CameraSpy()
    clock = Clock()
    probes: list[str] = []

    def probe(url: str, timeout: float) -> bool:
        probes.append(url)
        return publishing

    publisher = PiCameraStreamPublisher(camera, TARGET, probe=probe, now=clock)
    publisher.start()
    return publisher, camera, clock, probes


@pytest.fixture(autouse=True)
def check_interval():
    original = (
        settings.stream_health_check_interval_seconds,
        settings.stream_health_failures_before_restart,
    )
    settings.stream_health_check_interval_seconds = 60
    settings.stream_health_failures_before_restart = 2
    yield
    (
        settings.stream_health_check_interval_seconds,
        settings.stream_health_failures_before_restart,
    ) = original


class TestStreamSupervision:
    def test_does_not_probe_before_the_check_interval(self):
        publisher, _, clock, probes = make_publisher(publishing=False)

        clock.advance(30)
        publisher.ensure_active()

        assert probes == []

    def test_a_single_failed_probe_does_not_restart_anything(self):
        # A primeira sonda expira com o stream saudavel enquanto o HLS de baixa
        # latencia monta o muxer — foi o que causou uma religacao falsa em campo.
        publisher, camera, clock, _ = make_publisher(publishing=False)

        clock.advance(61)
        publisher.ensure_active()

        assert camera.starts == [TARGET]

    def test_restarts_after_consecutive_failed_probes(self):
        publisher, camera, clock, _ = make_publisher(publishing=False)

        clock.advance(61)
        publisher.ensure_active()
        clock.advance(61)
        publisher.ensure_active()

        assert camera.stops == 1
        assert camera.starts == [TARGET, TARGET]

    def test_leaves_a_healthy_stream_alone(self):
        publisher, camera, clock, _ = make_publisher(publishing=True)

        clock.advance(61)
        publisher.ensure_active()

        assert camera.stops == 0
        assert camera.starts == [TARGET]

    def test_probes_the_hls_path_derived_from_the_rtsp_target(self):
        publisher, _, clock, probes = make_publisher(publishing=True)

        clock.advance(61)
        publisher.ensure_active()

        assert probes == ["http://127.0.0.1:8888/cam-default/index.m3u8"]

    def test_retries_on_the_next_confirmed_failure(self):
        publisher, camera, clock, _ = make_publisher(publishing=False)

        for _ in range(4):
            clock.advance(61)
            publisher.ensure_active()

        # Duas falhas confirmam uma queda: 4 checagens = 2 religamentos.
        assert camera.starts == [TARGET, TARGET, TARGET]
        assert camera.stops == 2

    def test_skips_supervision_while_streaming_is_off(self):
        camera = CameraSpy()
        clock = Clock()
        publisher = PiCameraStreamPublisher(
            camera, TARGET, probe=lambda url, timeout: False, now=clock
        )

        clock.advance(600)
        publisher.ensure_active()

        assert camera.starts == []

    def test_survives_a_failed_restart(self):
        publisher, camera, clock, _ = make_publisher(publishing=False)
        camera.fail_next_start = True

        clock.advance(61)
        publisher.ensure_active()
        clock.advance(61)
        publisher.ensure_active()

        assert camera.is_streaming() is False
