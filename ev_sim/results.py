from dataclasses import dataclass
SATISFIED_FRACTION = 0.99
@dataclass
class SessionResult:
    vehicle_id: str
    requested_kwh: float
    delivered_kwh: float
    @property
    def satisfied(self):
        return self.delivered_kwh >= SATISFIED_FRACTION * self.requested_kwh - 1e-6
    