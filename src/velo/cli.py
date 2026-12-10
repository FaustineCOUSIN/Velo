"""Interface en ligne de commande de l'outil Vélo."""

from __future__ import annotations

import argparse
import logging
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Protocol

from rich.console import Console

from velo.alerts import StationStatus, compute_alerts, resolve_threshold
from velo.display import render_alerts
from velo.gbfs import (
    DEFAULT_CONFIG_PATH,
    ConfigError,
    GBFSClient,
    GBFSError,
    cmd_refresh,
    load_config,
)

logger = logging.getLogger(__name__)


class LiveStationsProvider(Protocol):
    """Protocole minimal d'un client fournissant l'état temps réel des stations."""

    def fetch_live_stations(self) -> tuple[datetime, list[StationStatus]]:
        """Retourne l'horodatage et la liste des statuts de stations."""


def validate_non_negative(value: str) -> int:
    """Permet de vérifier si le seuil donné est correct.
    Valide que l'option passée en CLI est un entier positif ou nul.
    """
    try:
        ivalue = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"Valeur entière attendue, reçu : '{value}'") from exc
    if ivalue < 0:
        raise argparse.ArgumentTypeError("Le seuil ne peut pas être négatif.")
    return ivalue


def register_refresh_subparser(subparsers: argparse._SubParsersAction) -> None:
    """Permet d'ajouter la commande ``velo refresh`` au terminal.
    Enregistre la sous-commande et son texte d'aide dans argparse.
    """
    parser = subparsers.add_parser(
        "refresh",
        help="Mettre à jour les données de référence (stations, réseau, types de vélos)",
    )
    parser.set_defaults(command="refresh")


def register_alerts_subparser(subparsers: argparse._SubParsersAction) -> None:
    """Enregistre la sous-commande ``velo alerts``."""
    parser = subparsers.add_parser(
        "alerts",
        help="Lister les stations vides, presque vides, pleines, presque pleines ou hors service",
    )
    parser.add_argument(
        "--low-bikes",
        type=validate_non_negative,
        default=None,
        metavar="N",
        help="Seuil de vélos disponibles (remplace config.yaml)",
    )
    parser.add_argument(
        "--low-docks",
        type=validate_non_negative,
        default=None,
        metavar="N",
        help="Seuil de places libres (remplace config.yaml)",
    )
    parser.set_defaults(command="alerts", func=handle_alerts)


def handle_alerts(
    args: argparse.Namespace,
    config: dict,
    gbfs_client: LiveStationsProvider,
) -> int:
    """Point d'entrée exécuté lors de l'appel à ``velo alerts``."""
    console = Console()
    err_console = Console(stderr=True)

    try:
        alerts_cfg = config.get("alerts")
        if alerts_cfg is None:
            alerts_cfg = {}
        elif not isinstance(alerts_cfg, dict):
            raise ConfigError("Réglage 'alerts' invalide dans config.yaml.")

        # 1. Résolution des seuils (CLI > config.yaml > défaut)
        low_bikes_limit = resolve_threshold(
            args.low_bikes,
            alerts_cfg.get("low_bikes"),
            default=2,
            setting_name="alerts.low_bikes",
        )
        low_docks_limit = resolve_threshold(
            args.low_docks,
            alerts_cfg.get("low_docks"),
            default=2,
            setting_name="alerts.low_docks",
        )

        # 2. Récupération des données en temps réel via le module GBFS
        network_cfg = config.get("network", {})
        network_name = (
            network_cfg.get("name", "V'Lille")
            if isinstance(network_cfg, dict)
            else "V'Lille"
        )
        last_updated, stations = gbfs_client.fetch_live_stations()
        warning = getattr(gbfs_client, "last_warning", None)

        # 3. Calcul et affichage
        summary = compute_alerts(stations, low_bikes_limit, low_docks_limit)
        render_alerts(console, str(network_name), last_updated, summary, warning=warning)
        return 0

    except (ConfigError, GBFSError, ValueError) as exc:
        logger.error("Échec de la récupération des alertes : %s", exc)
        err_console.print(f"[red bold]Erreur :[/red bold] {exc}")
        return 1


def build_parser() -> argparse.ArgumentParser:
    """Construit le parseur principal de la ligne de commande ``velo``."""
    parser = argparse.ArgumentParser(
        prog="velo",
        description="Outil d'analyse et de suivi des réseaux de vélos en libre-service (GBFS).",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        help="Chemin vers le fichier config.yaml (défaut : .config/config.yaml)",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    register_refresh_subparser(subparsers)
    register_alerts_subparser(subparsers)
    return parser


def _configure_logging(raw_config: dict | None = None) -> None:
    """Configure la journalisation console sans lever d'exception en cas de niveau inconnu."""
    level: int | str = logging.WARNING
    if isinstance(raw_config, dict):
        logging_cfg = raw_config.get("logging")
        if isinstance(logging_cfg, dict) and "level" in logging_cfg:
            raw_level = logging_cfg["level"]
            if isinstance(raw_level, str) and raw_level.upper() in {
                "DEBUG",
                "INFO",
                "WARNING",
                "ERROR",
                "CRITICAL",
            }:
                level = raw_level.upper()
            elif isinstance(raw_level, int) and not isinstance(raw_level, bool):
                level = raw_level

    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
