from infrastructure.event_notifier_http import EventNotifierHttp


class PublishParkingEvents:
    def __init__(self, notifier: EventNotifierHttp):
        self._notifier = notifier

    def notify_vehicle_entered(self, plate: str | None):
        self._notifier.notify_vehicle_entered(plate)

    def notify_vehicle_exited(self, plate: str | None):
        self._notifier.notify_vehicle_exited(plate)

    def notify_spot_occupied(self, spot_id: str, plate: str | None, confidence: float | None):
        self._notifier.notify_spot_occupied(spot_id, plate, confidence)

    def notify_spot_released(self, spot_id: str, plate: str | None):
        self._notifier.notify_spot_released(spot_id, plate)
