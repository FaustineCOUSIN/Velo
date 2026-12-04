import argparse
import logging
import sys
from datetime import datetime
from rich.console import Console

from velo.alerts import StationStatus, compute_alerts, resolve_threshold
from velo.display import render_alerts

logger = logging.getLogger(__name__)


def validate_non_negative(value: str) -> int:
    """Valide que l'option passée en CLI est un entier positif ou nul."""
    try:
        ivalue = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"Valeur entière attendue, reçu : '{value}'") from exc
    if ivalue < 0:
        raise argparse.ArgumentTypeError("Le seuil ne peut pas être négatif.")
    return ivalue


def register_alerts_subparser(subparsers: argparse._SubParsersAction) -> None:
    """Enregistre la sous-commande `velo alerts`."""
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
    parser.set_defaults(func=handle_alerts)


def handle_alerts(args: argparse.Namespace, config: dict, gbfs_client) -> int:
    """Point d'entrée exécuté lors de l'appel à `velo alerts`."""
    console = Console()

    try:
        # 1. Résolution des seuils (CLI > config.yaml > défaut)
        alerts_cfg = config.get("alerts", {})
        low_bikes_limit = resolve_threshold(args.low_bikes, alerts_cfg.get("low_bikes"), default=2)
        low_docks_limit = resolve_threshold(args.low_docks, alerts_cfg.get("low_docks"), default=2)

        # 2. Récupération des données en temps réel via ton module GBFS
        network_name: str = config.get("network", {}).get("name", "V'Lille")
        last_updated: datetime
        stations: list[StationStatus]
        last_updated, stations = gbfs_client.fetch_live_stations()

        # 3. Calcul et affichage
        summary = compute_alerts(stations, low_bikes_limit, low_docks_limit)
        render_alerts(console, network_name, last_updated, summary)
        return 0

    except Exception as exc:
        logger.error("Échec de la récupération des alertes : %s", exc)
        console.print(f"[red bold]Erreur :[/red bold] {exc}")
        return 1