"""Tests sans Internet pour la contribution status/dashboard."""

import json
from datetime import UTC, datetime
from io import StringIO
from unittest.mock import Mock

import pytest
from rich.console import Console

from velo import cli, dashboard, gbfs
from velo.alerts import StationStatus
from velo.favorites import get_favorite_stations
from velo.status import compute_statistics


def station(sid, bikes, docks, operational=True):
    return StationStatus(sid, f"Station {sid}", bikes, docks, True, operational, True)


def test_statistics():
    stats = compute_statistics(
        [
            station("1", 0, 20),
            station("2", 20, 0),
            station("3", 5, 15),
            station("4", 8, 12, False),
        ]
    )
    assert (stats.total, stats.operational, stats.out_of_service) == (4, 3, 1)
    assert (stats.empty, stats.full, stats.bikes, stats.docks) == (1, 1, 25, 35)
    assert stats.fill_rate == pytest.approx(100 * 25 / 60)


def test_empty_network():
    assert compute_statistics([]).fill_rate is None
    assert compute_statistics([station("1", 0, 0, False)]).empty == 0


@pytest.fixture
def fake_api(tmp_path, monkeypatch):
    stamp = 1796824622
    for name in gbfs.TARGET_FEEDS:
        (tmp_path / f"{name}.json").write_text(
            json.dumps(
                {
                    "last_updated": stamp,
                    "data": {"stations": [{"station_id": "1", "name": "Vauban"}]},
                }
            ),
            encoding="utf-8",
        )
    index = {
        "data": {
            "en": {"feeds": [{"name": "station_status", "url": "https://test/status"}]}
        }
    }
    payload = {
        "last_updated": stamp,
        "data": {
            "stations": [
                {
                    "station_id": "1",
                    "num_bikes_available": 5,
                    "num_docks_available": 15,
                    "is_installed": 1,
                    "is_renting": True,
                    "is_returning": 1,
                }
            ]
        },
    }
    fetch = Mock(side_effect=lambda url: index if url.endswith("index") else payload)
    monkeypatch.setattr(gbfs, "fetch_json", fetch)
    return gbfs.GBFSClient("https://test/index", tmp_path), payload, fetch


def test_live_adapter(fake_api):
    client, payload, fetch = fake_api
    updated, stations = client.fetch_live_stations()
    assert updated.timestamp() == payload["last_updated"]
    assert stations[0].name == "Vauban"
    assert stations[0].bikes == 5
    assert not stations[0].is_out_of_service
    assert fetch.call_count == 2


@pytest.mark.parametrize(
    "field,value",
    [
        ("num_bikes_available", -1),
        ("is_renting", "false"),
        ("station_id", None),
        ("num_docks_available", True),
    ],
)
def test_invalid_live_data(fake_api, field, value):
    client, payload, _ = fake_api
    payload["data"]["stations"][0][field] = value
    with pytest.raises(gbfs.GBFSError):
        client.fetch_live_stations()


def test_stale_reference(fake_api):
    client, _, _ = fake_api
    for name in gbfs.TARGET_FEEDS:
        path = client.network_dir / f"{name}.json"
        path.write_text('{"last_updated": 0}', encoding="utf-8")
    assert len(client.reference_warnings(7)) == 3


def test_favorites_names_and_ids(tmp_path):
    path = tmp_path / "favoris.json"
    path.write_text('["Station 1", "2", "1", "absent"]', encoding="utf-8")
    selected, warnings = get_favorite_stations(
        [station("1", 2, 8), station("2", 3, 7)], path
    )
    assert [s.station_id for s in selected] == ["1", "2"]
    assert len(warnings) == 1


def test_frame_reuses_data_and_variations(monkeypatch):
    client = Mock()
    t = datetime(2026, 12, 9, tzinfo=UTC)
    t2 = t.replace(minute=2)
    client.fetch_live_stations.side_effect = [
        (t, [station("1", 2, 8)]),
        (t2, [station("1", 5, 5)]),
    ]
    client.warnings = []
    client.reference_warnings.return_value = []
    monkeypatch.setattr(
        dashboard, "get_favorite_stations", lambda stations: (stations, [])
    )
    first = dashboard.fetch_frame(client, None, 2, 2, 7)
    second = dashboard.fetch_frame(client, first, 2, 2, 7)
    assert client.fetch_live_stations.call_count == 2
    assert len(first.alerts.low_bikes) == 1
    assert second.stats.bikes == 5
    out = StringIO()
    Console(file=out, width=100).print(
        dashboard.render_dashboard("V'Lille", second, 42)
    )
    assert "5 (+3)" in out.getvalue()
    assert "5 (-3)" in out.getvalue()
    assert "42 s" in out.getvalue()


def test_dashboard_keeps_frame_on_failure_and_stops(monkeypatch):
    client = Mock()
    client.fetch_live_stations.side_effect = [
        (datetime.now(UTC), [station("1", 2, 8)]),
        gbfs.GBFSError("panne simulée"),
    ]
    client.warnings = []
    client.reference_warnings.return_value = []
    monkeypatch.setattr(
        dashboard, "get_favorite_stations", lambda stations: (stations, [])
    )
    frames = []
    clock = [0]
    monkeypatch.setattr(dashboard.time, "monotonic", lambda: clock[0])

    def sleep(seconds):
        clock[0] += 60
        if len(frames) >= 2:
            raise KeyboardInterrupt

    monkeypatch.setattr(dashboard.time, "sleep", sleep)

    class FakeLive:
        def __init__(self, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def update(self, rendered, refresh):
            output = StringIO()
            Console(file=output, width=100).print(rendered)
            frames.append(output.getvalue())

    monkeypatch.setattr(dashboard, "Live", FakeLive)
    assert (
        dashboard.run_dashboard(
            Console(file=StringIO()), client, "V'Lille", 60, 2, 2, 7
        )
        == 0
    )
    assert "Dernières données conservées" in frames[1]
    assert "Vélos disponibles" in frames[1]
    assert "panne simulée" in frames[1]


def test_cli_interval_rejected():
    with pytest.raises(SystemExit) as exc:
        cli.main(["dashboard", "--refresh", "59"])
    assert exc.value.code == 2


def test_cli_status(fake_api, monkeypatch, capsys, tmp_path):
    monkeypatch.chdir(tmp_path)
    client, _, _ = fake_api
    monkeypatch.setattr(
        cli,
        "load_config",
        lambda: {
            "network": {"name": "V'Lille", "gbfs_url": client.gbfs_url},
            "data": {"folder": str(client.network_dir)},
            "refresh": {},
            "logging": {},
        },
    )
    assert cli.main(["status"]) == 0
    assert "Vélos disponibles" in capsys.readouterr().out
