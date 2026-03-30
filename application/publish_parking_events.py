from infrastructure.event_notifier_http import EventNotifierHttp


class PublishParkingEvents:
    def __init__(self, notifier: EventNotifierHttp):
        self._notifier = notifier

    def notify_vehicle_entered(
        self,
        tracking_id: str,
        plate: str | None,
        plate_confidence: float | None,
        vehicle_model: str | None,
        identification_source: str,
    ):
        self._notifier.notify_vehicle_entered(
            tracking_id,
            plate,
            plate_confidence,
            vehicle_model,
            identification_source,
        )

    def notify_vehicle_exited(
        self,
        tracking_id: str,
        plate: str | None,
        plate_confidence: float | None,
        vehicle_model: str | None,
        identification_source: str,
    ):
        self._notifier.notify_vehicle_exited(
            tracking_id,
            plate,
            plate_confidence,
            vehicle_model,
            identification_source,
        )

    def notify_spot_occupied(
        self,
        spot_id: str,
        tracking_id: str | None,
        plate: str | None,
        plate_confidence: float | None,
        identification_source: str,
        vehicle_model: str | None,
    ):
        self._notifier.notify_spot_occupied(
            spot_id,
            tracking_id,
            plate,
            plate_confidence,
            identification_source,
            vehicle_model,
        )

    def notify_spot_released(
        self,
        spot_id: str,
        tracking_id: str | None,
        plate: str | None,
        plate_confidence: float | None,
        vehicle_model: str | None,
        identification_source: str,
    ):
        self._notifier.notify_spot_released(
            spot_id,
            tracking_id,
            plate,
            plate_confidence,
            vehicle_model,
            identification_source,
        )
