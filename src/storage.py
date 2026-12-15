from abc import ABC, abstractmethod
from dataclasses import asdict
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from .models import Aircraft


class AircraftStorage(ABC):
    @abstractmethod
    def add(self, aircraft: list[Aircraft]) -> None:
        """Сохранить сведения о воздушных судах."""

    @abstractmethod
    def find(self, *, origin_country: str | None = None) -> list[Aircraft]:
        """Найти суда по стране регистрации."""

    @abstractmethod
    def delete(self, icao24: str) -> bool:
        """Удалить воздушное судно по ICAO24."""


class JsonAircraftStorage(AircraftStorage):
    def __init__(self, path: str | Path):
        self._path = Path(path)

    def find(self, *, origin_country: str | None = None) -> list[Aircraft]:
        try:
            payload = json.loads(self._path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []
        try:
            if not isinstance(payload, list):
                raise TypeError("Expected JSON array")
            aircraft = [Aircraft(**row) for row in payload]
        except (TypeError, ValueError) as exc:
            raise ValueError("Файл содержит некорректные записи о самолётах") from exc
        if origin_country is None:
            return aircraft
        key = origin_country.strip().casefold()
        return [item for item in aircraft if item.origin_country.casefold() == key]

    def add(self, aircraft: list[Aircraft]) -> None:
        by_id = {item.icao24: item for item in self.find()}
        by_id.update((item.icao24, item) for item in aircraft)
        self._write(list(by_id.values()))

    def delete(self, icao24: str) -> bool:
        previous = self.find()
        remaining = [item for item in previous if item.icao24 != icao24.strip().lower()]
        if len(remaining) == len(previous):
            return False
        self._write(remaining)
        return True

    def _write(self, aircraft: list[Aircraft]) -> None:
        payload = json.dumps([asdict(item) for item in aircraft], ensure_ascii=False, indent=2)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=self._path.parent, delete=False,
        ) as file:
            temp_path = Path(file.name)
        try:
            temp_path.write_text(payload + "\n", encoding="utf-8")
            temp_path.replace(self._path)
        finally:
            temp_path.unlink(missing_ok=True)
