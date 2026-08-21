from dataclasses import dataclass, field

import pytest

from domain.parking_monitor import ParkingMonitor
from domain.recognition_gateway import FramePresence, SpotRecognition
from domain.spot_state import SpotState
from settings import SpotRegion, settings


@dataclass
class RecognitionStub:
    """Devolve leituras roteirizadas, uma por ciclo de captura.

    O ciclo avanca em `detect_frame_presence`, que o monitor chama sempre —
    `detect_spot` nao roda quando o ciclo termina cedo por vaga vazia.
    """

    readings: list[SpotRecognition]
    cycle: int = -1

    def _current(self) -> SpotRecognition:
        return self.readings[min(self.cycle, len(self.readings) - 1)]

    def detect_frame_presence(self, frame_image) -> FramePresence:
        self.cycle += 1
        return FramePresence(vehicle_detected=self._current().vehicle_detected, confidence=0.9)

    def detect_spot(self, spot_id: str, spot_image) -> SpotRecognition:
        return self._current()


@dataclass
class NotifierSpy:
    sent: list[tuple[str, str | None]] = field(default_factory=list)

    def notify_vehicle_entered(self, plate):
        self.sent.append(("vehicle.entered", plate))

    def notify_vehicle_exited(self, plate):
        self.sent.append(("vehicle.exited", plate))

    def notify_spot_occupied(self, spot_id, plate, confidence):
        self.sent.append(("spot.occupied", plate))

    def notify_spot_released(self, spot_id, plate):
        self.sent.append(("spot.released", plate))


@dataclass
class CameraStub:
    def capture(self):
        from infrastructure.camera_picamera2 import CapturedFrame

        import numpy as np

        return CapturedFrame(image=np.zeros((10, 10), dtype="uint8"), width=10, height=10)


def detected(plate: str | None) -> SpotRecognition:
    return SpotRecognition(vehicle_detected=True, plate=plate, confidence=0.95)


def empty() -> SpotRecognition:
    return SpotRecognition(vehicle_detected=False, plate=None, confidence=0.0)


def make_monitor(readings: list[SpotRecognition]) -> tuple[ParkingMonitor, NotifierSpy]:
    notifier = NotifierSpy()
    spot = SpotState(spot_id="A", region=SpotRegion(x=0, y=0, width=10, height=10))
    monitor = ParkingMonitor(
        camera=CameraStub(),
        recognition_gateway=RecognitionStub(readings=readings),
        notifier=notifier,
        spots=[spot],
    )
    return monitor, notifier


def run(monitor: ParkingMonitor, cycles: int) -> None:
    for _ in range(cycles):
        monitor.process_capture_cycle()


def events_of(notifier: NotifierSpy, name: str) -> list[str | None]:
    return [plate for event, plate in notifier.sent if event == name]


@pytest.fixture(autouse=True)
def confirmation_cycles():
    original_occupation = settings.occupation_confirmation_cycles
    original_transit = settings.transit_confirmation_cycles
    settings.occupation_confirmation_cycles = 2
    settings.transit_confirmation_cycles = 3
    yield
    settings.occupation_confirmation_cycles = original_occupation
    settings.transit_confirmation_cycles = original_transit


class TestOccupationDebounce:
    def test_does_not_occupy_on_a_single_positive_reading(self):
        monitor, notifier = make_monitor([detected("FVQ3G17"), empty()])

        run(monitor, 1)

        assert events_of(notifier, "spot.occupied") == []

    def test_occupies_after_the_confirmation_window(self):
        monitor, notifier = make_monitor([detected("FVQ3G17")])

        run(monitor, 2)

        assert events_of(notifier, "spot.occupied") == ["FVQ3G17"]

    def test_a_single_flap_does_not_reset_an_established_occupation(self):
        monitor, notifier = make_monitor(
            [detected("FVQ3G17"), detected("FVQ3G17"), empty(), detected("FVQ3G17")]
        )

        run(monitor, 4)

        assert events_of(notifier, "spot.released") == []

    def test_releases_only_after_consecutive_absences(self):
        monitor, notifier = make_monitor(
            [detected("FVQ3G17"), detected("FVQ3G17"), empty(), empty(), empty()]
        )

        run(monitor, 5)

        assert events_of(notifier, "spot.released") == ["FVQ3G17"]

    def test_absence_streak_restarts_when_the_vehicle_reappears(self):
        monitor, notifier = make_monitor(
            [
                detected("FVQ3G17"),
                detected("FVQ3G17"),
                empty(),
                empty(),
                detected("FVQ3G17"),
                empty(),
                empty(),
            ]
        )

        run(monitor, 7)

        assert events_of(notifier, "spot.released") == []


class TestPlateVoting:
    def test_reports_the_most_voted_plate_instead_of_the_last_frame(self):
        # O OCR confunde 6 com G; a maioria decide qual leitura vale.
        monitor, notifier = make_monitor(
            [detected("FVQ3G17"), detected("FVQ3617"), detected("FVQ3G17")]
        )
        settings.occupation_confirmation_cycles = 3

        run(monitor, 3)

        assert events_of(notifier, "spot.occupied") == ["FVQ3G17"]

    def test_occupies_without_a_plate_when_no_reading_succeeded(self):
        monitor, notifier = make_monitor([detected(None)])

        run(monitor, 2)

        assert events_of(notifier, "spot.occupied") == [None]

    def test_forgets_votes_after_the_vehicle_leaves(self):
        monitor, notifier = make_monitor(
            [
                detected("FVQ3G17"),
                detected("FVQ3G17"),
                empty(),
                empty(),
                empty(),
                detected("ABC1D23"),
                detected("ABC1D23"),
            ]
        )

        run(monitor, 7)

        assert events_of(notifier, "spot.occupied") == ["FVQ3G17", "ABC1D23"]
