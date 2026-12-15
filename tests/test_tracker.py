from unittest.mock import Mock

import pytest

from src.api import OpenSkyAircraftAPI
from src.main import interact, top_by_altitude
from src.models import Aircraft
from src.storage import JsonAircraftStorage


@pytest.fixture
def plane():
    return Aircraft("ABC123", " FL123 ", "France", 210, 8000, False)


@pytest.mark.parametrize("invalid", ["invalid", "123", "zzzzzz"])
def test_model_validates_icao(invalid):
    with pytest.raises(ValueError):
        Aircraft(invalid, None, "France", 100, 1000, False)


def test_comparison_and_top(plane):
    high = Aircraft("abc124", None, "Spain", 200, 9000, False)
    unknown = Aircraft("abc125", None, "Spain", None, None, False)
    landed = Aircraft("abc126", None, "Spain", 0, 10000, True)
    assert plane.callsign == "FL123"
    assert plane.compare_speed(high) == 1
    assert plane.compare_altitude(high) == -1
    assert top_by_altitude([plane, high, unknown, landed], 1) == [high]
    with pytest.raises(ValueError):
        plane.compare_altitude(unknown)


def test_json_storage_updates_filters_and_deletes(tmp_path, plane):
    path = tmp_path / "nested" / "aircraft.json"
    store = JsonAircraftStorage(path)
    assert store.find() == []
    store.add([plane, plane])
    assert store.find(origin_country=" FRANCE ") == [plane]
    assert store.find(origin_country="Spain") == []
    assert store.delete("ABC123")
    assert not store.delete("ABC123")
    assert JsonAircraftStorage(path).find() == []


def test_api_resolves_bounds_and_reads_open_sky_states(plane):
    geo = Mock()
    geo.json.return_value = [{"boundingbox": ["40", "50", "-5", "10"]}]
    states = Mock()
    states.json.return_value = {"states": [
        ["abc123", "FL123", "France", None, None, None, None, None,
         False, 210, None, None, None, 8000],
        ["invalid"],
    ]}
    token = Mock()
    token.json.return_value = {"access_token": "fixture-token", "expires_in": 1800}
    session = Mock()
    session.get.side_effect = [geo, states, states]
    session.post.return_value = token
    api = OpenSkyAircraftAPI("test-id", "test-secret", session=session)
    assert api.get_aircraft("France") == [plane]
    assert api.get_aircraft(" france ") == [plane]
    assert session.get.call_count == 3
    assert session.post.call_count == 1
    assert session.get.call_args.kwargs["params"] == {"lamin": 40, "lamax": 50, "lomin": -5, "lomax": 10}
    assert session.get.call_args.kwargs["headers"] == {"Authorization": "Bearer fixture-token"}


def test_empty_states_and_unknown_country():
    geo = Mock()
    geo.json.return_value = [{"boundingbox": ["40", "50", "-5", "10"]}]
    empty = Mock()
    empty.json.return_value = {"states": None}
    missing = Mock()
    missing.json.return_value = []
    session = Mock()
    session.get.side_effect = [geo, empty, missing]
    api = OpenSkyAircraftAPI(session=session)
    assert api.get_aircraft("France") == []
    with pytest.raises(ValueError, match="Страна не найдена"):
        api.country_bounds("Unknown")


def test_console_download_filter_and_rank(tmp_path, plane, monkeypatch, capsys):
    answers = iter(["1", "France", "2", "1", "3", "france", "0"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    api = Mock()
    api.get_aircraft.return_value = [plane]
    store = JsonAircraftStorage(tmp_path / "aircraft.json")
    interact(api, store)
    api.get_aircraft.assert_called_once_with("France")
    assert store.find() == [plane]
    assert capsys.readouterr().out.count("FL123") == 2
