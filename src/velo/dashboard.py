"""Tableau de bord : un relevé partagé, actualisation et reprise sur erreur."""

import logging
import time
from dataclasses import dataclass
from datetime import datetime
from math import ceil

from rich.console import Console, Group
from rich.live import Live
from rich.text import Text

from velo.alerts import AlertsSummary, StationStatus, compute_alerts
from velo.display import build_alerts, build_favorites_table, build_status_table
from velo.favorites import get_favorite_stations
from velo.gbfs import GBFSClient, GBFSError
from velo.status import NetworkStatistics, compute_statistics

logger = logging.getLogger(__name__)


@dataclass
class DashboardFrame:
    """Données du dernier cycle réussi, indépendantes du rendu."""

    updated: datetime
    stats: NetworkStatistics
    favorites: list[StationStatus]
    previous: dict[str, StationStatus]
    alerts: AlertsSummary
    warnings: list[str]


def fetch_frame(
    client: GBFSClient,
    previous: DashboardFrame | None,
    low_bikes: int,
    low_docks: int,
    max_age_days: int,
) -> DashboardFrame:
    """Calcule toutes les sections à partir du même relevé."""
    updated, stations = client.fetch_live_stations()
    favorites, warnings = get_favorite_stations(stations)
    old = {s.station_id: s for s in previous.favorites} if previous else {}
    if previous and updated == previous.updated:
        old = previous.previous
    return DashboardFrame(
        updated,
        compute_statistics(stations),
        favorites,
        old,
        compute_alerts(stations, low_bikes, low_docks),
        client.warnings + client.reference_warnings(max_age_days) + warnings,
    )


def render_dashboard(
    name: str, frame: DashboardFrame | None, seconds: int, error: str | None = None
) -> Group:
    """Construit l'écran sans effectuer d'appel réseau."""
    parts = [Text(f"{name} — Tableau de bord", style="bold cyan")]
    if frame:
        parts.append(Text(f"Données du {frame.updated:%d/%m/%Y à %H:%M:%S}"))
    parts.append(Text(f"Prochaine actualisation : {seconds} s | Ctrl+C pour quitter"))
    if error:
        message = "Dernières données conservées" if frame else "Aucune donnée reçue"
        parts.append(Text(f"{message} — {error}", style="bold red"))
    if frame:
        parts.extend(
            Text(f"Avertissement : {w}", style="yellow") for w in frame.warnings
        )
        parts.extend(
            (
                build_status_table(frame.stats),
                build_favorites_table(frame.favorites, frame.previous),
                Text("Alertes", style="bold"),
                build_alerts(frame.alerts),
            )
        )
    return Group(*parts)


def run_dashboard(
    console: Console,
    client: GBFSClient,
    name: str,
    interval: int,
    low_bikes: int,
    low_docks: int,
    max_age_days: int,
) -> int:
    """Actualise les données toutes les interval secondes, sans perdre l'écran."""
    if interval < 60:
        raise ValueError("L'intervalle du dashboard doit être d'au moins 60 secondes.")
    frame = None
    try:
        with Live(
            console=console,
            auto_refresh=False,
            screen=console.is_terminal,
            vertical_overflow="ellipsis",
        ) as live:
            while True:
                deadline = time.monotonic() + interval
                error = None
                try:
                    frame = fetch_frame(
                        client, frame, low_bikes, low_docks, max_age_days
                    )
                    for warning in frame.warnings:
                        logger.warning(warning)
                except GBFSError as exc:
                    error = str(exc)
                    logger.warning("Actualisation impossible : %s", exc)
                while True:
                    remaining = max(0, ceil(deadline - time.monotonic()))
                    if not remaining:
                        break
                    live.update(
                        render_dashboard(name, frame, remaining, error), refresh=True
                    )
                    time.sleep(min(1, max(0, deadline - time.monotonic())))
    except KeyboardInterrupt:
        console.print("Tableau de bord arrêté.")
        return 0
