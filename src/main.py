import os
from pathlib import Path

from dotenv import load_dotenv

from .api import AircraftAPI, APIError, OpenSkyAircraftAPI
from .models import Aircraft
from .storage import AircraftStorage, JsonAircraftStorage


def top_by_altitude(aircraft: list[Aircraft], count: int) -> list[Aircraft]:
    if count <= 0:
        raise ValueError("N должно быть положительным целым числом")
    measured = [(item.altitude, item) for item in aircraft if item.altitude is not None and not item.on_ground]
    return [item for _, item in sorted(measured, key=lambda pair: pair[0], reverse=True)[:count]]


def show(aircraft: list[Aircraft]) -> None:
    if not aircraft:
        print("Самолёты не найдены.")
    for item in aircraft:
        speed = "—" if item.velocity is None else f"{item.velocity:g} м/с"
        altitude = "—" if item.altitude is None else f"{item.altitude:g} м"
        state = "земля" if item.on_ground else "воздух"
        print(f"{item.icao24} | {item.callsign or '—'} | {item.origin_country} | {speed} | {altitude} | {state}")


def interact(api: AircraftAPI, storage: AircraftStorage) -> None:
    current: list[Aircraft] | None = None
    while True:
        try:
            command = input("\n1 — загрузить по стране, 2 — топ по высоте, 3 — фильтр по регистрации, 0 — выход: ").strip()
            if command == "0":
                return
            if command == "1":
                country = input("Название страны: ")
                aircraft = api.get_aircraft(country)
                storage.add(aircraft)
                current = aircraft
                print(f"Получено записей: {len(aircraft)}")
            elif command == "2":
                count = int(input("Сколько самолётов показать? "))
                show(top_by_altitude(current if current is not None else storage.find(), count))
            elif command == "3":
                country = input("Страна регистрации (как в OpenSky, например France): ").strip()
                if not country:
                    raise ValueError("Введите страну регистрации")
                show(storage.find(origin_country=country))
            else:
                print("Выберите пункт меню.")
        except (EOFError, KeyboardInterrupt):
            return
        except (APIError, OSError, ValueError) as exc:
            print(f"Ошибка: {exc}")


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    load_dotenv(root / ".env")
    try:
        api = OpenSkyAircraftAPI(
            os.getenv("OPENSKY_CLIENT_ID", ""),
            os.getenv("OPENSKY_CLIENT_SECRET", ""),
            os.getenv("NOMINATIM_USER_AGENT", "skypro-aircraft-tracker/1.0"),
        )
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    interact(api, JsonAircraftStorage(root / "data" / "aircraft.json"))


if __name__ == "__main__":
    main()
