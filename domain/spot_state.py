from collections import Counter
from dataclasses import dataclass, field

from settings import SpotRegion


@dataclass
class SpotState:
    spot_id: str
    region: SpotRegion
    occupied: bool = False
    current_plate: str | None = None
    absent_cycles: int = 0
    present_cycles: int = 0
    # Leituras acumuladas na janela de confirmacao: a placa e decidida por
    # votacao, porque um frame isolado troca 6 por G e cria veiculo duplicado.
    plate_votes: Counter = field(default_factory=Counter)

    def record_presence(self, plate: str | None) -> None:
        self.absent_cycles = 0
        self.present_cycles += 1
        if plate:
            self.plate_votes[plate] += 1

    def record_absence(self) -> None:
        self.present_cycles = 0
        self.absent_cycles += 1
        self.plate_votes.clear()

    def most_voted_plate(self) -> str | None:
        if not self.plate_votes:
            return None

        return self.plate_votes.most_common(1)[0][0]

    def start_occupation(self, plate: str | None) -> None:
        self.occupied = True
        self.current_plate = plate
        self.absent_cycles = 0

    def end_occupation(self) -> None:
        self.occupied = False
        self.current_plate = None
        self.absent_cycles = 0
        self.present_cycles = 0
        self.plate_votes.clear()
