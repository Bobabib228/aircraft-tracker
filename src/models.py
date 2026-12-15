from dataclasses import dataclass
from math import isfinite
import re


@dataclass(frozen=True, slots=True)
class Aircraft:
    icao24: str
    callsign: str | None
    origin_country: str
    velocity: float | None
    altitude: float | None
    on_ground: bool

    def __post_init__(self):
        if not isinstance(self.icao24, str) or not re.fullmatch(r"[a-fA-F0-9]{6}", self.icao24):
            raise ValueError("Некорректный ICAO24")
        if not isinstance(self.origin_country, str) or not self.origin_country.strip():
            raise ValueError("Укажите страну регистрации")
        if self.callsign is not None and not isinstance(self.callsign, str):
            raise ValueError("Позывной должен быть строкой")
        if not isinstance(self.on_ground, bool):
            raise ValueError("Некорректный признак нахождения на земле")
        for value in (self.velocity, self.altitude):
            if value is not None and (type(value) not in (int, float) or not isfinite(value)):
                raise ValueError("Скорость и высота должны быть конечными числами")
        if self.velocity is not None and self.velocity < 0:
            raise ValueError("Скорость не может быть отрицательной")
        object.__setattr__(self, "icao24", self.icao24.lower())
        object.__setattr__(self, "origin_country", self.origin_country.strip())
        if self.callsign is not None:
            object.__setattr__(self, "callsign", self.callsign.strip() or None)

    @classmethod
    def from_state(cls, state: list) -> "Aircraft":
        if not isinstance(state, list) or len(state) < 14:
            raise ValueError("Неполный вектор состояния OpenSky")
        altitude = state[7] if state[7] is not None else state[13]
        return cls(state[0], state[1], state[2], state[9], altitude, state[8])

    def compare_speed(self, other: "Aircraft") -> int:
        return self._compare(self.velocity, other.velocity)

    def compare_altitude(self, other: "Aircraft") -> int:
        return self._compare(self.altitude, other.altitude)

    @staticmethod
    def _compare(left: float | None, right: float | None) -> int:
        if left is None or right is None:
            raise ValueError("Для сравнения нужны оба измерения")
        return (left > right) - (left < right)
