import json
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime
from uuid import uuid4

from domain.parking_state import ParkingState
from domain.parking_session_gateway import ParkingSessionGateway, SessionCorrelation
from domain.recognition_gateway import (
    FramePresence,
    RecognitionGateway,
    SpotRecognition,
    VehicleBoundingBox,
)
from domain.spot_state import SpotState
from domain.tracked_vehicle_state import TrackedVehicleState
from infrastructure.camera_picamera2 import CapturedFrame, PiCameraGateway
from infrastructure.event_notifier_http import EventNotifierHttp
from settings import settings

logger = logging.getLogger(__name__)
recognition_logger = logging.getLogger("vehicle.recognition")


@dataclass
class ParkingMonitor:
    camera: PiCameraGateway = field(default_factory=PiCameraGateway)
    recognition_gateway: RecognitionGateway | None = None
    notifier: EventNotifierHttp = field(default_factory=EventNotifierHttp)
    parking_session_gateway: ParkingSessionGateway | None = None
    spots: list[SpotState] = field(default_factory=list)
    state: ParkingState = field(default_factory=ParkingState)

    def __post_init__(self):
        if not self.spots:
            self.spots = [
                SpotState(spot_id=spot_id, region=region)
                for spot_id, region in settings.configured_spots()
            ]
        if self.recognition_gateway is None:
            from infrastructure.recognition_http_gateway import (
                RecognitionHttpGateway,
            )

            self.recognition_gateway = RecognitionHttpGateway()
        if self.parking_session_gateway is None:
            from infrastructure.parking_session_null_gateway import (
                ParkingSessionNullGateway,
            )

            self.parking_session_gateway = ParkingSessionNullGateway()

    def start(self):
        self.camera.start()
        logger.info("Monitor iniciado — %d vagas configuradas", len(self.spots))
        try:
            self._loop()
        except KeyboardInterrupt:
            logger.info("Monitor interrompido pelo usuario")
        finally:
            self.camera.stop()

    def _loop(self):
        while True:
            self.process_capture_cycle()
            time.sleep(settings.capture_interval_seconds)

    def process_capture_cycle(self):
        frame = self.camera.capture()
        self._process_frame(frame)

    def _process_frame(self, frame: CapturedFrame):
        frame_presence = self.recognition_gateway.detect_frame_presence(frame.image)
        self._synchronize_tracked_vehicle(frame_presence)
        self._handle_parking_presence(frame_presence)
        if not frame_presence.vehicle_detected and not self.state.vehicle_in_parking:
            return

        for spot in self.spots:
            spot_image = self._crop_spot(frame, spot)
            spot_recognition = self.recognition_gateway.detect_spot(spot.spot_id, spot_image)
            self._log_recognition_heartbeat(spot, spot_recognition)
            self._handle_spot_recognition(spot, spot_recognition)

    def _crop_spot(self, frame: CapturedFrame, spot: SpotState):
        region = spot.region
        return frame.image[
            region.y : region.y + region.height,
            region.x : region.x + region.width,
        ]

    def _handle_spot_recognition(self, spot: SpotState, recognition: SpotRecognition):
        was_occupied = spot.occupied
        if recognition.vehicle_detected and not was_occupied:
            self._on_spot_occupied(spot, recognition.plate, recognition.confidence)
            return
        if recognition.vehicle_detected and was_occupied:
            self._refresh_spot_identity(spot, recognition)
            return
        if not recognition.vehicle_detected and was_occupied:
            self._on_spot_released(spot)

    def _on_spot_occupied(self, spot: SpotState, plate: str | None, confidence: float | None):
        tracked_vehicle = self.state.tracked_vehicle
        identity_plate, identity_confidence, identification_source = self._resolve_spot_identity(
            plate,
            confidence,
        )
        tracking_id = tracked_vehicle.tracking_id if tracked_vehicle else None

        spot.occupied = True
        spot.current_plate = identity_plate
        spot.plate_confidence = identity_confidence
        spot.current_tracking_id = tracking_id

        if tracked_vehicle:
            tracked_vehicle.current_spot_id = spot.spot_id
            self._merge_spot_identity_into_tracking(
                tracked_vehicle,
                identity_plate,
                identity_confidence,
            )

        self.notifier.notify_spot_occupied(
            spot.spot_id,
            tracking_id,
            identity_plate,
            identity_confidence,
            identification_source,
            tracked_vehicle.vehicle_model if tracked_vehicle else None,
        )
        self.parking_session_gateway.synchronize_spot_occupied(
            spot.spot_id,
            SessionCorrelation(
                tracking_id=tracking_id,
                plate=identity_plate,
                plate_confidence=identity_confidence,
                vehicle_model=tracked_vehicle.vehicle_model if tracked_vehicle else None,
                identification_source=identification_source,
            ),
        )
        if identity_plate:
            logger.info(
                "Vaga %s: veiculo estacionou — placa %s (%.0f%%) fonte=%s",
                spot.spot_id,
                identity_plate,
                (identity_confidence or 0.0) * 100,
                identification_source,
            )
            return
        logger.info("Vaga %s: veiculo estacionou — placa nao reconhecida", spot.spot_id)

    def _refresh_spot_identity(self, spot: SpotState, recognition: SpotRecognition):
        identity_plate, identity_confidence, _ = self._resolve_spot_identity(
            recognition.plate,
            recognition.confidence,
        )
        if identity_plate is None:
            return
        if spot.current_plate == identity_plate:
            return
        if spot.plate_confidence is not None and identity_confidence is not None:
            if spot.plate_confidence >= identity_confidence:
                return

        spot.current_plate = identity_plate
        spot.plate_confidence = identity_confidence
        tracked_vehicle = self.state.tracked_vehicle
        if tracked_vehicle:
            self._merge_spot_identity_into_tracking(
                tracked_vehicle,
                identity_plate,
                identity_confidence,
            )
        logger.info(
            "Vaga %s: placa atualizada durante ocupacao para %s",
            spot.spot_id,
            identity_plate,
        )

    def _on_spot_released(self, spot: SpotState):
        logger.info("Vaga %s: veiculo saiu (placa era %s)", spot.spot_id, spot.current_plate)
        tracked_vehicle = self.state.tracked_vehicle
        released_plate = spot.current_plate or (tracked_vehicle.plate if tracked_vehicle else None)
        if spot.plate_confidence is not None:
            released_plate_confidence = spot.plate_confidence
        else:
            released_plate_confidence = (
                tracked_vehicle.plate_confidence if tracked_vehicle else None
            )
        released_vehicle_model = tracked_vehicle.vehicle_model if tracked_vehicle else None
        released_identification_source = "spot" if spot.current_plate else "frame_presence"
        self.notifier.notify_spot_released(
            spot.spot_id,
            spot.current_tracking_id,
            released_plate,
            released_plate_confidence,
            released_vehicle_model,
            released_identification_source,
        )
        self.parking_session_gateway.synchronize_spot_released(
            spot.spot_id,
            SessionCorrelation(
                tracking_id=spot.current_tracking_id,
                plate=released_plate,
                plate_confidence=released_plate_confidence,
                vehicle_model=released_vehicle_model,
                identification_source=released_identification_source,
            ),
        )
        if tracked_vehicle and tracked_vehicle.current_spot_id == spot.spot_id:
            tracked_vehicle.current_spot_id = None
        spot.occupied = False
        spot.current_plate = None
        spot.plate_confidence = None
        spot.current_tracking_id = None

    def _handle_parking_presence(self, frame_presence: FramePresence):
        if frame_presence.vehicle_detected:
            self.state.absent_cycles = 0
            if self.state.vehicle_in_parking:
                return
            if frame_presence.confidence < settings.vehicle_entered_confidence_threshold:
                return

            tracked_vehicle = self._require_tracked_vehicle(frame_presence)
            self.state.vehicle_in_parking = True
            logger.info("Veiculo entrou no estacionamento")
            if tracked_vehicle.entered_event_emitted:
                return
            self.notifier.notify_vehicle_entered(
                tracked_vehicle.tracking_id,
                tracked_vehicle.plate,
                tracked_vehicle.plate_confidence,
                tracked_vehicle.vehicle_model,
                "frame_presence",
            )
            self.parking_session_gateway.synchronize_vehicle_entered(
                SessionCorrelation(
                    tracking_id=tracked_vehicle.tracking_id,
                    plate=tracked_vehicle.plate,
                    plate_confidence=tracked_vehicle.plate_confidence,
                    vehicle_model=tracked_vehicle.vehicle_model,
                    identification_source="frame_presence",
                )
            )
            tracked_vehicle.entered_event_emitted = True
            return

        if not self.state.vehicle_in_parking:
            return
        self.state.absent_cycles += 1
        if self.state.absent_cycles < settings.transit_confirmation_cycles:
            return
        self._release_all_occupied_spots()
        self.state.vehicle_in_parking = False
        self.state.absent_cycles = 0
        logger.info("Veiculo saiu do estacionamento")
        tracked_vehicle = self.state.tracked_vehicle
        if tracked_vehicle:
            self.notifier.notify_vehicle_exited(
                tracked_vehicle.tracking_id,
                tracked_vehicle.plate,
                tracked_vehicle.plate_confidence,
                tracked_vehicle.vehicle_model,
                "frame_presence",
            )
            self.parking_session_gateway.synchronize_vehicle_exited(
                SessionCorrelation(
                    tracking_id=tracked_vehicle.tracking_id,
                    plate=tracked_vehicle.plate,
                    plate_confidence=tracked_vehicle.plate_confidence,
                    vehicle_model=tracked_vehicle.vehicle_model,
                    identification_source="frame_presence",
                )
            )
        self.state.tracked_vehicle = None

    def _release_all_occupied_spots(self):
        for spot in self.spots:
            if not spot.occupied:
                continue
            self._on_spot_released(spot)

    def _log_recognition_heartbeat(self, spot: SpotState, recognition: SpotRecognition):
        if not settings.recognition_heartbeat_enabled:
            return
        payload = {
            "event": "recognition_heartbeat",
            "timestamp": datetime.now().isoformat(),
            "spot_id": spot.spot_id,
            "vehicle_detected": recognition.vehicle_detected,
            "plate": recognition.plate,
            "confidence": recognition.confidence or 0.0,
            "tracking_id": (
                self.state.tracked_vehicle.tracking_id
                if self.state.tracked_vehicle is not None
                else None
            ),
        }
        recognition_logger.info("%s", json.dumps(payload, ensure_ascii=True))

    def _synchronize_tracked_vehicle(self, frame_presence: FramePresence):
        if not frame_presence.vehicle_detected:
            return

        tracked_vehicle = self.state.tracked_vehicle
        if tracked_vehicle is None:
            self.state.tracked_vehicle = self._build_tracked_vehicle(frame_presence)
            if self.state.tracked_vehicle.plate:
                self._register_plate_tracking(
                    self.state.tracked_vehicle.tracking_id,
                    self.state.tracked_vehicle.plate,
                )
            return

        if self._tracking_should_rotate(frame_presence, tracked_vehicle):
            self.state.tracked_vehicle = self._build_tracked_vehicle(frame_presence)
            if self.state.tracked_vehicle.plate:
                self._register_plate_tracking(
                    self.state.tracked_vehicle.tracking_id,
                    self.state.tracked_vehicle.plate,
                )
            return

        self._merge_frame_presence_into_tracking(tracked_vehicle, frame_presence)

    def _tracking_should_rotate(
        self,
        frame_presence: FramePresence,
        tracked_vehicle: TrackedVehicleState,
    ) -> bool:
        if self.state.vehicle_in_parking:
            return False
        if tracked_vehicle.last_bbox is None:
            return False
        if frame_presence.vehicle_bbox is None:
            return False
        overlap = self._bbox_iou(tracked_vehicle.last_bbox, frame_presence.vehicle_bbox)
        if overlap >= settings.tracking_bbox_iou_threshold:
            return False
        if frame_presence.plate and tracked_vehicle.plate and frame_presence.plate == tracked_vehicle.plate:
            return False
        return True

    def _build_tracked_vehicle(self, frame_presence: FramePresence) -> TrackedVehicleState:
        tracking_id = self._resolve_tracking_id_for_plate(frame_presence.plate)
        return TrackedVehicleState(
            tracking_id=tracking_id,
            plate=frame_presence.plate,
            plate_confidence=frame_presence.plate_confidence,
            vehicle_model=frame_presence.vehicle_model,
            last_bbox=frame_presence.vehicle_bbox,
        )

    def _merge_frame_presence_into_tracking(
        self,
        tracked_vehicle: TrackedVehicleState,
        frame_presence: FramePresence,
    ):
        if frame_presence.vehicle_bbox is not None:
            tracked_vehicle.last_bbox = frame_presence.vehicle_bbox
        if frame_presence.vehicle_model:
            tracked_vehicle.vehicle_model = frame_presence.vehicle_model
        if frame_presence.plate is None:
            return
        self._reconcile_tracking_id_by_plate(tracked_vehicle, frame_presence.plate)
        self._register_plate_tracking(tracked_vehicle.tracking_id, frame_presence.plate)
        if tracked_vehicle.plate is None:
            tracked_vehicle.plate = frame_presence.plate
            tracked_vehicle.plate_confidence = frame_presence.plate_confidence
            return
        if tracked_vehicle.plate == frame_presence.plate:
            tracked_vehicle.plate_confidence = self._best_confidence(
                tracked_vehicle.plate_confidence,
                frame_presence.plate_confidence,
            )
            return
        if not self._confidence_is_better(
            frame_presence.plate_confidence,
            tracked_vehicle.plate_confidence,
        ):
            return
        tracked_vehicle.plate = frame_presence.plate
        tracked_vehicle.plate_confidence = frame_presence.plate_confidence

    def _resolve_spot_identity(
        self,
        spot_plate: str | None,
        spot_confidence: float | None,
    ) -> tuple[str | None, float | None, str]:
        if spot_plate is not None:
            return spot_plate, spot_confidence, "spot"
        tracked_vehicle = self.state.tracked_vehicle
        if tracked_vehicle and tracked_vehicle.plate:
            return tracked_vehicle.plate, tracked_vehicle.plate_confidence, "frame_presence"
        return None, None, "unknown"

    def _merge_spot_identity_into_tracking(
        self,
        tracked_vehicle: TrackedVehicleState,
        spot_plate: str | None,
        spot_confidence: float | None,
    ):
        if spot_plate is None:
            return
        self._reconcile_tracking_id_by_plate(tracked_vehicle, spot_plate)
        self._register_plate_tracking(tracked_vehicle.tracking_id, spot_plate)
        if tracked_vehicle.plate is None:
            tracked_vehicle.plate = spot_plate
            tracked_vehicle.plate_confidence = spot_confidence
            return
        if tracked_vehicle.plate == spot_plate:
            tracked_vehicle.plate_confidence = self._best_confidence(
                tracked_vehicle.plate_confidence,
                spot_confidence,
            )
            return
        if not self._confidence_is_better(spot_confidence, tracked_vehicle.plate_confidence):
            return
        tracked_vehicle.plate = spot_plate
        tracked_vehicle.plate_confidence = spot_confidence

    def _require_tracked_vehicle(self, frame_presence: FramePresence) -> TrackedVehicleState:
        tracked_vehicle = self.state.tracked_vehicle
        if tracked_vehicle is not None:
            if tracked_vehicle.plate:
                self._register_plate_tracking(tracked_vehicle.tracking_id, tracked_vehicle.plate)
            return tracked_vehicle
        tracked_vehicle = self._build_tracked_vehicle(frame_presence)
        if tracked_vehicle.plate:
            self._register_plate_tracking(tracked_vehicle.tracking_id, tracked_vehicle.plate)
        self.state.tracked_vehicle = tracked_vehicle
        return tracked_vehicle

    def _resolve_tracking_id_for_plate(self, plate: str | None) -> str:
        if plate is None:
            return self._next_tracking_id()
        tracking_id = self.state.tracking_id_by_plate.get(plate)
        if tracking_id is not None:
            return tracking_id
        tracking_id = self._next_tracking_id()
        self.state.tracking_id_by_plate[plate] = tracking_id
        return tracking_id

    def _register_plate_tracking(self, tracking_id: str, plate: str):
        self.state.tracking_id_by_plate[plate] = tracking_id

    def _reconcile_tracking_id_by_plate(
        self,
        tracked_vehicle: TrackedVehicleState,
        plate: str,
    ):
        canonical_tracking_id = self.state.tracking_id_by_plate.get(plate)
        if canonical_tracking_id is None:
            return
        if canonical_tracking_id == tracked_vehicle.tracking_id:
            return
        previous_tracking_id = tracked_vehicle.tracking_id
        tracked_vehicle.tracking_id = canonical_tracking_id
        self._update_tracking_id_on_occupied_spots(previous_tracking_id, canonical_tracking_id)

    def _update_tracking_id_on_occupied_spots(
        self,
        previous_tracking_id: str,
        current_tracking_id: str,
    ):
        for spot in self.spots:
            if spot.current_tracking_id != previous_tracking_id:
                continue
            spot.current_tracking_id = current_tracking_id

    def _bbox_iou(
        self,
        first_bbox: VehicleBoundingBox,
        second_bbox: VehicleBoundingBox,
    ) -> float:
        first_x2 = first_bbox.x + first_bbox.width
        first_y2 = first_bbox.y + first_bbox.height
        second_x2 = second_bbox.x + second_bbox.width
        second_y2 = second_bbox.y + second_bbox.height

        intersection_x1 = max(first_bbox.x, second_bbox.x)
        intersection_y1 = max(first_bbox.y, second_bbox.y)
        intersection_x2 = min(first_x2, second_x2)
        intersection_y2 = min(first_y2, second_y2)
        if intersection_x2 <= intersection_x1 or intersection_y2 <= intersection_y1:
            return 0.0

        intersection_area = (intersection_x2 - intersection_x1) * (
            intersection_y2 - intersection_y1
        )
        first_area = first_bbox.width * first_bbox.height
        second_area = second_bbox.width * second_bbox.height
        union_area = first_area + second_area - intersection_area
        if union_area <= 0:
            return 0.0
        return intersection_area / union_area

    def _best_confidence(
        self,
        first_confidence: float | None,
        second_confidence: float | None,
    ) -> float | None:
        if first_confidence is None:
            return second_confidence
        if second_confidence is None:
            return first_confidence
        return max(first_confidence, second_confidence)

    def _confidence_is_better(
        self,
        candidate_confidence: float | None,
        current_confidence: float | None,
    ) -> bool:
        if candidate_confidence is None:
            return False
        if current_confidence is None:
            return True
        return candidate_confidence > current_confidence

    def _next_tracking_id(self) -> str:
        return f"trk-{uuid4().hex[:12]}"
