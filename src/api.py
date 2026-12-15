from abc import ABC, abstractmethod
from time import monotonic, sleep

import requests

from .models import Aircraft


class AircraftAPI(ABC):
    @abstractmethod
    def country_bounds(self, country: str) -> tuple[float, float, float, float]:
        """Вернуть южную, северную, западную и восточную границы."""

    @abstractmethod
    def get_aircraft(self, country: str) -> list[Aircraft]:
        """Получить воздушные суда в границах страны."""


class APIError(RuntimeError):
    pass


class OpenSkyAircraftAPI(AircraftAPI):
    def __init__(
        self, client_id: str = "", client_secret: str = "",
        user_agent: str = "skypro-aircraft-tracker/1.0",
        session: requests.Session | None = None,
    ):
        if bool(client_id) != bool(client_secret):
            raise ValueError("Укажите оба реквизита OpenSky или оставьте оба пустыми")
        self._client_id = client_id
        self._client_secret = client_secret
        self._user_agent = user_agent
        self._session = session if session is not None else requests.Session()
        self._bounds: dict[str, tuple[float, float, float, float]] = {}
        self._last_geocode = float("-inf")
        self._token: str | None = None
        self._token_expires = 0.0

    def country_bounds(self, country: str) -> tuple[float, float, float, float]:
        key = country.strip().casefold()
        if not key:
            raise ValueError("Введите название страны")
        if key in self._bounds:
            return self._bounds[key]
        sleep(max(0, 1 - (monotonic() - self._last_geocode)))
        self._last_geocode = monotonic()
        try:
            response = self._session.get(
                "https://nominatim.openstreetmap.org/search",
                params={"country": country.strip(), "format": "jsonv2",
                        "featureType": "country", "limit": 1},
                headers={"User-Agent": self._user_agent},
                timeout=15,
            )
            response.raise_for_status()
            results = response.json()
            if results == []:
                raise ValueError(f"Страна не найдена: {country}")
            south, north, west, east = map(float, results[0]["boundingbox"])
        except requests.RequestException as exc:
            code = exc.response.status_code if exc.response is not None else "сеть"
            raise APIError(f"Nominatim недоступен ({code})") from exc
        except (KeyError, TypeError, IndexError) as exc:
            raise APIError("Некорректный ответ Nominatim") from exc
        if not (-90 <= south <= north <= 90 and -180 <= west <= east <= 180):
            raise APIError("Некорректные границы страны")
        self._bounds[key] = south, north, west, east
        return self._bounds[key]

    def _authorization(self) -> dict[str, str]:
        if not self._client_id:
            return {}
        if self._token is None or monotonic() >= self._token_expires:
            response = self._session.post(
                "https://auth.opensky-network.org/auth/realms/opensky-network/protocol/openid-connect/token",
                data={"grant_type": "client_credentials", "client_id": self._client_id,
                      "client_secret": self._client_secret},
                timeout=15,
            )
            response.raise_for_status()
            token = response.json()
            self._token = token["access_token"]
            self._token_expires = monotonic() + max(0, int(token["expires_in"]) - 30)
        return {"Authorization": f"Bearer {self._token}"}

    def get_aircraft(self, country: str) -> list[Aircraft]:
        south, north, west, east = self.country_bounds(country)
        try:
            response = self._session.get(
                "https://opensky-network.org/api/states/all",
                params={"lamin": south, "lamax": north, "lomin": west, "lomax": east},
                headers=self._authorization(),
                timeout=20,
            )
            response.raise_for_status()
            states = response.json()["states"]
            if states is not None and not isinstance(states, list):
                raise TypeError("Expected states array")
        except requests.RequestException as exc:
            code = exc.response.status_code if exc.response is not None else "сеть"
            raise APIError(f"OpenSky недоступен ({code})") from exc
        except (KeyError, TypeError, ValueError) as exc:
            raise APIError("Некорректный ответ OpenSky") from exc

        aircraft = []
        for state in states or []:
            try:
                aircraft.append(Aircraft.from_state(state))
            except ValueError:
                continue
        return aircraft
