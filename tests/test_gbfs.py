"""Tests unitaires du module GBFS (refresh et lecture temps réel simulée)."""

from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pytest
import requests
import yaml

from velo import gbfs
from velo.alerts import StationStatus


class FakeResponse:
    """Réponse HTTP simulée compatible avec ``requests.get``."""

    def __init__(self, payload: object, encoding: str = "utf-8") -> None:
        if isinstance(payload, (dict, list)):
            self.content = json.dumps(payload).encode(encoding)
        elif isinstance(payload, str):
            self.content = payload.encode(encoding)
        else:
            self.content = payload

    def raise_for_status(self) -> None:
        """Simule un statut HTTP 200 OK."""


def _sample_feeds(base_url: str = "https://example.test/gbfs") -> dict[str, dict]:
    index_v2 = {
        "last_updated": 1795512360,
        "data": {
            "en": {
                "feeds": [
                    {"name": "system_information", "url": f"{base_url}/system_information.json"},
                    {"name": "station_information", "url": f"{base_url}/station_information.json"},
                    {"name": "vehicle_types", "url": f"{base_url}/vehicle_types.json"},
                    {"name": "station_status", "url": f"{base_url}/station_status.json"},
                ]
            }
        },
    }
    sys_info = {
        "last_updated": 1795512364,
        "data": {"system_id": "v_lille", "name": "V'lille", "timezone": "Europe/Paris"},
    }
    station_info = {
        "last_updated": int(time.time()),
        "data": {
            "stations": [
                {"station_id": "1", "name": "Rihour", "capacity": 32},
                {"station_id": "43", "name": "Gare Lille Flandres", "capacity": 40},
                {"station_id": "27", "name": "Cormontaigne", "capacity": 20},
            ]
        },
    }
    vehicle_types = {
        "last_updated": 1795512362,
        "data": {"vehicle_types": [{"vehicle_type_id": "bike", "form_factor": "bicycle"}]},
    }
    station_status = {
        "last_updated": 1795512400,
        "data": {
            "stations": [
                {
                    "station_id": "1",
                    "num_bikes_available": 12,
                    "num_docks_available": 0,
                    "is_installed": 1,
                    "is_renting": 1,
                    "is_returning": 1,
                },
                {
                    "station_id": "43",
                    "num_bikes_available": 0,
                    "num_docks_available": 40,
                    "is_installed": True,
                    "is_renting": True,
                    "is_returning": True,
                },
                {
                    "station_id": "27",
                    "num_bikes_available": 0,
                    "num_docks_available": 0,
                    "is_installed": 1,
                    "is_renting": 0,
                    "is_returning": 0,
                },
            ]
        },
    }
    return {
        f"{base_url}/gbfs.json": index_v2,
        f"{base_url}/system_information.json": sys_info,
        f"{base_url}/station_information.json": station_info,
        f"{base_url}/vehicle_types.json": vehicle_types,
        f"{base_url}/station_status.json": station_status,
    }


def test_build_network_slug() -> None:
    assert gbfs.build_network_slug("V'Lille") == "vlille"
    assert gbfs.build_network_slug("V’ Lille") == "vlille"
    assert gbfs.build_network_slug("Vélib' Métropole") == "velibmetropole"
    assert gbfs.build_network_slug("!!!") == "network"


def test_load_refresh_config_valid(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(
        yaml.safe_dump(
            {
                "network": {
                    "name": "V’ Lille",
                    "gbfs_url": "https://media.ilevia.fr/opendata/gbfs.json",
                },
                "data": {"folder": str(tmp_path / "data")},
                "refresh": {"max_age_days": 7},
            }
        ),
        encoding="utf-8",
    )
    cfg = gbfs.load_refresh_config(cfg_path)
    assert cfg.network_name == "V’ Lille"
    assert cfg.gbfs_url == "https://media.ilevia.fr/opendata/gbfs.json"
    assert cfg.network_dir == tmp_path / "data" / "vlille"
    assert cfg.max_age_days == 7


@pytest.mark.parametrize(
    ("content", "expected_field"),
    [
        ({}, "network"),
        (
            {
                "network": {"name": "", "gbfs_url": "https://a.test/gbfs.json"},
                "data": {"folder": "d"},
            },
            "network.name",
        ),
        (
            {
                "network": {"name": "V'Lille", "gbfs_url": "ftp://bad"},
                "data": {"folder": "d"},
            },
            "network.gbfs_url",
        ),
        (
            {
                "network": {"name": "V'Lille", "gbfs_url": "https://a.test/gbfs.json"},
                "data": {"folder": ""},
            },
            "data.folder",
        ),
        (
            {
                "network": {"name": "V'Lille", "gbfs_url": "https://a.test/gbfs.json"},
                "data": {"folder": "d"},
                "refresh": {"max_age_days": 0},
            },
            "refresh.max_age_days",
        ),
        (
            {
                "network": {"name": "V'Lille", "gbfs_url": "https://a.test/gbfs.json"},
                "data": {"folder": "d"},
                "refresh": {"max_age_days": True},
            },
            "refresh.max_age_days",
        ),
    ],
)
def test_load_refresh_config_invalid_names_field(
    tmp_path: Path, content: dict, expected_field: str
) -> None:
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(content), encoding="utf-8")
    with pytest.raises(gbfs.ConfigError) as exc_info:
        gbfs.load_refresh_config(cfg_path)
    assert expected_field in str(exc_info.value)


def test_refresh_reference_data_success_v2(tmp_path: Path) -> None:
    responses = _sample_feeds()
    network_dir = tmp_path / "data" / "vlille"

    with patch(
        "velo.gbfs.requests.get",
        side_effect=lambda url, timeout=10: FakeResponse(responses[url]),
    ):
        last_updated, count = gbfs.refresh_reference_data(
            "https://example.test/gbfs/gbfs.json", network_dir
        )

    assert isinstance(last_updated, datetime)
    assert count == 3
    for fname in ("system_information.json", "station_information.json", "vehicle_types.json"):
        assert (network_dir / fname).is_file()
        assert not (network_dir / f".{fname}.tmp").exists()


def test_refresh_reference_data_success_v3(tmp_path: Path) -> None:
    base = "https://example.test/v3"
    responses = _sample_feeds(base)
    responses[f"{base}/gbfs.json"] = {
        "last_updated": "2026-11-16T12:05:00+01:00",
        "data": {
            "feeds": [
                {"name": "system_information", "url": f"{base}/system_information.json"},
                {"name": "station_information", "url": f"{base}/station_information.json"},
                {"name": "vehicle_types", "url": f"{base}/vehicle_types.json"},
            ]
        },
    }
    responses[f"{base}/station_information.json"]["last_updated"] = "2026-11-16T12:05:00+01:00"
    network_dir = tmp_path / "vlille"

    with patch(
        "velo.gbfs.requests.get",
        side_effect=lambda url, timeout=10: FakeResponse(responses[url]),
    ):
        last_updated, count = gbfs.refresh_reference_data(f"{base}/gbfs.json", network_dir)

    assert last_updated.year == 2026
    assert count == 3


def test_refresh_does_not_overwrite_on_validation_failure(tmp_path: Path) -> None:
    responses = _sample_feeds()
    responses["https://example.test/gbfs/vehicle_types.json"] = {
        "last_updated": 1795512362,
        "data": {"vehicle_types": "not-a-list"},
    }
    network_dir = tmp_path / "vlille"
    network_dir.mkdir(parents=True)
    sentinel = network_dir / "system_information.json"
    sentinel.write_text('{"sentinel": true}', encoding="utf-8")

    with (
        patch(
            "velo.gbfs.requests.get",
            side_effect=lambda url, timeout=10: FakeResponse(responses[url]),
        ),
        pytest.raises(gbfs.GBFSError),
    ):
        gbfs.refresh_reference_data("https://example.test/gbfs/gbfs.json", network_dir)

    assert sentinel.read_text(encoding="utf-8") == '{"sentinel": true}'


def test_cmd_refresh_cli_exit_codes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert gbfs.cmd_refresh(tmp_path / "missing.yaml") == 1
    assert "Erreur :" in capsys.readouterr().err

    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(
        yaml.safe_dump(
            {
                "network": {
                    "name": "V'Lille",
                    "gbfs_url": "https://example.test/gbfs/gbfs.json",
                },
                "data": {"folder": str(tmp_path / "data")},
            }
        ),
        encoding="utf-8",
    )
    with patch("velo.gbfs.requests.get", side_effect=requests.ConnectionError("offline")):
        assert gbfs.cmd_refresh(cfg_path) == 1
    assert "Erreur :" in capsys.readouterr().err

    responses = _sample_feeds()
    with patch(
        "velo.gbfs.requests.get",
        side_effect=lambda url, timeout=10: FakeResponse(responses[url]),
    ):
        assert gbfs.cmd_refresh(cfg_path) == 0
    captured = capsys.readouterr()
    assert "Mise à jour de V'Lille effectuée" in captured.out
    assert "3 stations" in captured.out


def test_fetch_live_stations_joins_names_and_parses_flags(tmp_path: Path) -> None:
    responses = _sample_feeds()
    network_dir = tmp_path / "vlille"

    with patch(
        "velo.gbfs.requests.get",
        side_effect=lambda url, timeout=10: FakeResponse(responses[url]),
    ):
        gbfs.refresh_reference_data("https://example.test/gbfs/gbfs.json", network_dir)
        client = gbfs.GBFSClient(
            gbfs_url="https://example.test/gbfs/gbfs.json",
            network_dir=network_dir,
            max_age_days=7,
        )
        last_updated, stations = client.fetch_live_stations()

    assert isinstance(last_updated, datetime)
    assert client.last_warning is None
    assert stations == [
        StationStatus("1", "Rihour", 12, 0, True, True, True),
        StationStatus("43", "Gare Lille Flandres", 0, 40, True, True, True),
        StationStatus("27", "Cormontaigne", 0, 0, True, False, False),
    ]


def test_fetch_live_stations_v3_and_stale_warning(tmp_path: Path) -> None:
    base = "https://example.test/v3"
    responses = _sample_feeds(base)
    stale_ts = int(time.time()) - 10 * 86400
    network_dir = tmp_path / "vlille"
    network_dir.mkdir(parents=True)
    (network_dir / "station_information.json").write_text(
        json.dumps(
            {
                "last_updated": stale_ts,
                "data": {"stations": [{"station_id": "10", "name": "Vauban"}]},
            }
        ),
        encoding="utf-8",
    )
    responses[f"{base}/station_status.json"] = {
        "last_updated": "2026-12-10T09:00:00+01:00",
        "data": {
            "stations": [
                {
                    "station_id": "10",
                    "num_vehicles_available": 2,
                    "num_docks_available": 15,
                    "is_installed": True,
                    "is_renting": True,
                    "is_returning": True,
                },
                {
                    "station_id": "999",
                    "num_vehicles_available": 1,
                    "num_docks_available": 5,
                    "is_installed": 1,
                    "is_renting": 1,
                    "is_returning": 1,
                },
            ]
        },
    }

    client = gbfs.GBFSClient(
        gbfs_url=f"{base}/gbfs.json",
        network_dir=network_dir,
        max_age_days=7,
    )
    with patch(
        "velo.gbfs.requests.get",
        side_effect=lambda url, timeout=10: FakeResponse(responses[url]),
    ):
        _, stations = client.fetch_live_stations()

    assert client.last_warning is not None
    assert "velo refresh" in client.last_warning
    assert stations[0] == StationStatus("10", "Vauban", 2, 15, True, True, True)
    assert stations[1].name == "Station 999"


def test_fetch_live_stations_errors(tmp_path: Path) -> None:
    network_dir = tmp_path / "vlille"
    client = gbfs.GBFSClient("https://example.test/gbfs/gbfs.json", network_dir)

    # Cache station_information manquant
    with pytest.raises(gbfs.GBFSError, match="velo refresh"):
        client.fetch_live_stations()

    # Cache présent mais station_status invalide
    network_dir.mkdir(parents=True)
    (network_dir / "station_information.json").write_text(
        json.dumps({"last_updated": int(time.time()), "data": {"stations": []}}),
        encoding="utf-8",
    )
    responses = _sample_feeds()
    responses["https://example.test/gbfs/station_status.json"] = {
        "last_updated": 1795512400,
        "data": {
            "stations": [
                {
                    "station_id": "1",
                    "num_bikes_available": -5,
                    "num_docks_available": 2,
                    "is_installed": 1,
                    "is_renting": 1,
                    "is_returning": 1,
                }
            ]
        },
    }

    with (
        patch(
            "velo.gbfs.requests.get",
            side_effect=lambda url, timeout=10: FakeResponse(responses[url]),
        ),
        pytest.raises(gbfs.GBFSError, match="num_bikes_available"),
    ):
        client.fetch_live_stations()
