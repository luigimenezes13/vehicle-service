from domain.parking_session_gateway import ParkingSessionGateway, SessionCorrelation


class ParkingSessionNullGateway(ParkingSessionGateway):
    def synchronize_vehicle_entered(self, correlation: SessionCorrelation):
        return None

    def synchronize_spot_occupied(self, spot_id: str, correlation: SessionCorrelation):
        return None

    def synchronize_spot_released(self, spot_id: str, correlation: SessionCorrelation):
        return None

    def synchronize_vehicle_exited(self, correlation: SessionCorrelation):
        return None
