"""Tests unitaires et d'intégration de la commande ``velo alerts``."""

from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pytest
import requests
import yaml
from rich.console import Console

from velo import cli
from velo.alerts import AlertsSummary, StationStatus, compute_alerts, resolve_threshold
from velo.display import render_alerts


class FakeResponse:
    """Réponse HTTP simulée compatible avec ``requests.get``."""

    def __init__(self, payload: dict) -> None:
        self.content = json.dumps(payload).encode("utf-8")

    def raise_for_status(self) -> None:
        """Simule un statut HTTP 200 OK."""


def test_station_out_of_service_logic() -> None:
    assert not StationStatus("1", "OK", 5, 5, True, True, True).is_out_of_service
    assert StationStatus("2", "Not installed", 0, 0, False, True, True).is_out_of_service
    assert StationStatus("3", "Not renting", 5, 5, True, False, True).is_out_of_service
    assert StationStatus("4", "Not returning", 5, 5, True, True, False).is_out_of_service


def test_resolve_threshold_priority_and_validation() -> None:
    # Priorité CLI > config.yaml > défaut
    assert resolve_threshold(5, 3, default=2, setting_name="alerts.low_bikes") == 5
    assert resolve_threshold(0, 3, default=2, setting_name="alerts.low_bikes") == 0
    assert resolve_threshold(None, 4, default=2, setting_name="alerts.low_bikes") == 4
    assert resolve_threshold(None, None, default=2, setting_name="alerts.low_bikes") == 2

    # Valeurs invalides dans config.yaml
    with pytest.raises(ValueError, match="alerts.low_bikes"):
        resolve_threshold(None, -1, default=2, setting_name="alerts.low_bikes")
    with pytest.raises(ValueError, match="alerts.low_docks"):
        resolve_threshold(None, "abc", default=2, setting_name="alerts.low_docks")
    with pytest.raises(ValueError, match="alerts.low_bikes"):
        resolve_threshold(None, True, default=2, setting_name="alerts.low_bikes")


def test_compute_alerts_classification_and_exclusion() -> None:
    stations = [
        StationStatus("27", "Cormontaigne", bikes=0, docks=0, is_installed=True, is_renting=False, is_returning=True),
        StationStatus("43", "Gare Lille Flandres", bikes=0, docks=40, is_installed=True, is_renting=True, is_returning=True),
        StationStatus("61", "Gambetta", bikes=2, docks=10, is_installed=True, is_renting=True, is_returning=True),
        StationStatus("18", "Rihour", bikes=15, docks=1, is_installed=True, is_renting=True, is_returning=True),
        StationStatus("42", "Vauban", bikes=8, docks=12, is_installed=True, is_renting=True, is_returning=True),
    ]

    summary = compute_alerts(stations, low_bikes_threshold=2, low_docks_threshold=2)

    # Cormontaigne est hors service uniquement (pas comptée comme vide ou pleine)
    assert [s.station_id for s in summary.out_of_service] == ["27"]
    assert [s.station_id for s in summary.low_bikes] == ["43", "61"]
    assert [s.station_id for s in summary.low_docks] == ["18"]
    assert not summary.is_empty


def test_compute_alerts_empty() -> None:
    stations = [
        StationStatus("42", "Vauban", bikes=5, docks=10, is_installed=True, is_renting=True, is_returning=True),
    ]
    summary = compute_alerts(stations, low_bikes_threshold=2, low_docks_threshold=2)
    assert summary.is_empty


def test_render_alerts_outputs() -> None:
    console = Console(record=True, width=100)
    dt = datetime(2026, 11, 16, 12, 5)
    summary = AlertsSummary(
        out_of_service=[StationStatus("27", "Cormontaigne", 0, 0, True, False, True)],
        low_bikes=[StationStatus("43", "Gare Lille Flandres", 0, 40, True, True, True)],
        low_docks=[StationStatus("18", "Rihour", 12, 0, True, True, True)],
    )

    render_alerts(console, "V'Lille", dt, summary, warning="Données anciennes")
    output = console.export_text()

    assert "V'Lille - alertes du 16/11/2026 à 12:05" in output
    assert "Avertissement : Données anciennes" in output
    assert "Hors service (1)" in output
    assert "27 Cormontaigne" in output
    assert "Vide ou presque (1)" in output
    assert "43 Gare Lille Flandres (0)" in output
    assert "Pleine ou presque (1)" in output
    assert "18 Rihour (0 place)" in output


def test_render_alerts_no_alert() -> None:
    console = Console(record=True, width=100)
    render_alerts(
        console,
        "V'Lille",
        datetime(2026, 11, 16, 12, 5),
        AlertsSummary([], [], []),
    )
    assert "Aucune alerte sur le réseau." in console.export_text()


def _setup_workspace_config(tmp_path: Path, alerts_cfg: dict | None = None) -> Path:
    data_dir = tmp_path / "data"
    network_dir = data_dir / "vlille"
    network_dir.mkdir(parents=True, exist_ok=True)
    (network_dir / "station_information.json").write_text(
        json.dumps(
            {
                "last_updated": int(time.time()),
                "data": {
                    "stations": [
                        {"station_id": "27", "name": "Cormontaigne"},
                        {"station_id": "43", "name": "Gare Lille Flandres"},
                        {"station_id": "61", "name": "Gambetta"},
                        {"station_id": "18", "name": "Rihour"},
                    ]
                },
            }
        ),
        encoding="utf-8",
    )
    cfg = {
        "network": {
            "name": "V'Lille",
            "gbfs_url": "https://example.test/gbfs/gbfs.json",
        },
        "data": {"folder": str(data_dir)},
        "refresh": {"max_age_days": 7},
        "alerts": alerts_cfg if alerts_cfg is not None else {"low_bikes": 2, "low_docks": 1},
    }
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    return cfg_path


def test_cli_alerts_end_to_end_with_overrides(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg_path = _setup_workspace_config(tmp_path)
    base = "https://example.test/gbfs"
    responses = {
        f"{base}/gbfs.json": {
            "last_updated": 1795512360,
            "data": {
                "fr": {
                    "feeds": [
                        {"name": "station_status", "url": f"{base}/station_status.json"},
                    ]
                }
            },
        },
        f"{base}/station_status.json": {
            "last_updated": 1795512400,
            "data": {
                "stations": [
                    {
                        "station_id": "27",
                        "num_bikes_available": 0,
                        "num_docks_available": 0,
                        "is_installed": 1,
                        "is_renting": 0,
                        "is_returning": 1,
                    },
                    {
                        "station_id": "43",
                        "num_bikes_available": 0,
                        "num_docks_available": 20,
                        "is_installed": 1,
                        "is_renting": 1,
                        "is_returning": 1,
                    },
                    {
                        "station_id": "61",
                        "num_bikes_available": 4,
                        "num_docks_available": 10,
                        "is_installed": 1,
                        "is_renting": 1,
                        "is_returning": 1,
                    },
                    {
                        "station_id": "18",
                        "num_bikes_available": 10,
                        "num_docks_available": 2,
                        "is_installed": 1,
                        "is_renting": 1,
                        "is_returning": 1,
                    },
                ]
            },
        },
    }

    with patch(
        "velo.gbfs.requests.get",
        side_effect=lambda url, timeout=10: FakeResponse(responses[url]),
    ):
        # Avec config (low_bikes=2, low_docks=1) : Gambetta (4) et Rihour (2) ne sont pas signalées
        assert cli.main(["--config", str(cfg_path), "alerts"]) == 0
        out_default = capsys.readouterr().out
        assert "43 Gare Lille Flandres (0)" in out_default
        assert "61 Gambetta" not in out_default
        assert "18 Rihour" not in out_default

        # Avec surcharge CLI (--low-bikes 5 --low-docks 2) : les deux apparaissent
        assert (
            cli.main(
                ["--config", str(cfg_path), "alerts", "--low-bikes", "5", "--low-docks", "2"]
            )
            == 0
        )
        out_override = capsys.readouterr().out
        assert "61 Gambetta (4)" in out_override
        assert "18 Rihour (2 places)" in out_override


def test_cli_alerts_error_handling(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Config absente -> code 1
    assert cli.main(["--config", str(tmp_path / "absent.yaml"), "alerts"]) == 1
    assert "Erreur :" in capsys.readouterr().err

    # Seuil invalide dans config.yaml -> code 1 et message nommant le réglage
    bad_cfg = _setup_workspace_config(tmp_path, alerts_cfg={"low_bikes": -2, "low_docks": 2})
    with patch("velo.gbfs.requests.get") as mock_get:
        assert cli.main(["--config", str(bad_cfg), "alerts"]) == 1
        mock_get.assert_not_called()
    assert "alerts.low_bikes" in capsys.readouterr().err

    # Option CLI négative -> SystemExit(2) par argparse
    good_cfg = _setup_workspace_config(tmp_path)
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["--config", str(good_cfg), "alerts", "--low-bikes", "-1"])
    assert exc_info.value.code == 2

    # Erreur réseau -> code 1 sans traceback
    with patch("velo.gbfs.requests.get", side_effect=requests.ConnectionError("network down")):
        assert cli.main(["--config", str(good_cfg), "alerts"]) == 1
    assert "Erreur :" in capsys.readouterr().err
