import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

import yaml
from rich.console import Console
from rich.text import Text

from velo.alerts import StationStatus, compute_alerts, resolve_threshold
from velo.dashboard import run_dashboard
from velo.display import build_status_table, render_alerts
from velo.gbfs import GBFSClient, GBFSError, refresh_reference_data
from velo.status import compute_statistics

logger = logging.getLogger(__name__)


def validate_non_negative(value: str) -> int:
    """Valide que l'option passée en CLI est un entier positif ou nul."""
    try:
        ivalue = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Valeur entière attendue, reçu : '{value}'"
        ) from exc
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


def handle_alerts(
    args: argparse.Namespace, config: dict, gbfs_client: GBFSClient
) -> int:
    """Point d'entrée exécuté lors de l'appel à `velo alerts`."""
    console = Console()

    try:
        # 1. Résolution des seuils (CLI > config.yaml > défaut)
        alerts_cfg = config.get("alerts", {})
        low_bikes_limit = resolve_threshold(
            args.low_bikes, alerts_cfg.get("low_bikes"), default=2
        )
        low_docks_limit = resolve_threshold(
            args.low_docks, alerts_cfg.get("low_docks"), default=2
        )

        # 2. Récupération des données en temps réel via ton module GBFS
        network_name: str = config.get("network", {}).get("name", "V'Lille")
        last_updated: datetime
        stations: list[StationStatus]
        last_updated, stations = gbfs_client.fetch_live_stations()

        # 3. Calcul et affichage
        summary = compute_alerts(stations, low_bikes_limit, low_docks_limit)
        render_alerts(console, network_name, last_updated, summary)
        return 0

    except (GBFSError, ValueError, OSError) as exc:
        logger.error("Échec de la récupération des alertes : %s", exc)
        console.print(Text(f"Erreur : {exc}", style="bold red"))
        return 1


def validate_refresh(value: str) -> int:
    """Vérifie l'intervalle minimal imposé au dashboard."""
    interval = validate_non_negative(value)
    if interval < 60:
        raise argparse.ArgumentTypeError("Intervalle minimum : 60 secondes.")
    return interval


def register_status_subparser(subparsers: argparse._SubParsersAction) -> None:
    """Enregistre velo status."""
    parser = subparsers.add_parser("status", help="État du réseau en temps réel")
    parser.set_defaults(func=handle_status)
    parser.add_argument(
        "--max-age-days",
        type=validate_non_negative,
        default=None,
        help="Âge maximal des références avant avertissement",
    )


def register_dashboard_subparser(subparsers: argparse._SubParsersAction) -> None:
    """Enregistre velo dashboard."""
    parser = subparsers.add_parser("dashboard", help="Tableau de bord en temps réel")
    parser.add_argument(
        "--refresh", type=validate_refresh, default=None, metavar="SECONDES"
    )
    parser.add_argument("--low-bikes", type=validate_non_negative, default=None)
    parser.add_argument("--low-docks", type=validate_non_negative, default=None)
    parser.add_argument("--max-age-days", type=validate_non_negative, default=None)
    parser.set_defaults(func=handle_dashboard)


def handle_status(
    args: argparse.Namespace, config: dict, gbfs_client: GBFSClient
) -> int:
    """Télécharge un relevé et affiche ses statistiques."""
    console = Console()
    updated, stations = gbfs_client.fetch_live_stations()
    name = config["network"]["name"]
    console.print(Text(f"{name} — données du {updated:%d/%m/%Y à %H:%M:%S}"))
    console.print(build_status_table(compute_statistics(stations)))
    age = resolve_threshold(args.max_age_days, config["refresh"].get("max_age_days"), 7)
    for warning in gbfs_client.warnings + gbfs_client.reference_warnings(age):
        logger.warning(warning)
        console.print(Text(f"Avertissement : {warning}", style="yellow"))
    return 0


def handle_dashboard(
    args: argparse.Namespace, config: dict, gbfs_client: GBFSClient
) -> int:
    """Résout les paramètres avant le lancement de la boucle."""
    interval = resolve_threshold(
        args.refresh, config["dashboard"].get("refresh_seconds"), 60
    )
    low_bikes = resolve_threshold(args.low_bikes, config["alerts"].get("low_bikes"), 2)
    low_docks = resolve_threshold(args.low_docks, config["alerts"].get("low_docks"), 2)
    age = resolve_threshold(args.max_age_days, config["refresh"].get("max_age_days"), 7)
    return run_dashboard(
        Console(),
        gbfs_client,
        config["network"]["name"],
        interval,
        low_bikes,
        low_docks,
        age,
    )


def load_config(path: Path = Path(".config") / "config.yaml") -> dict:
    """Charge et valide les réglages nécessaires aux commandes intégrées."""
    try:
        with path.open(encoding="utf-8") as file:
            config = yaml.safe_load(file)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        raise ValueError(
            f"Configuration illisible : {path}. Lancez velo --init."
        ) from exc
    if not isinstance(config, dict):
        raise TypeError("Configuration YAML invalide.")
    for section in ("network", "data", "alerts", "dashboard", "refresh", "logging"):
        config.setdefault(section, {})
        if not isinstance(config[section], dict):
            raise TypeError(f"Section de configuration invalide : {section}.")
    for section, key, default in (
        ("network", "name", "V'Lille"),
        ("data", "folder", "dataVLille"),
    ):
        value = config[section].setdefault(key, default)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Réglage invalide : {section}.{key}.")
    url = config["network"].get("gbfs_url")
    if not isinstance(url, str) or not url.startswith(("https://", "http://")):
        raise ValueError("Réglage invalide : network.gbfs_url.")
    for section, key, minimum in (
        ("alerts", "low_bikes", 0),
        ("alerts", "low_docks", 0),
        ("dashboard", "refresh_seconds", 60),
        ("refresh", "max_age_days", 0),
    ):
        if key in config[section]:
            value = config[section][key]
            if type(value) is not int or value < minimum:
                raise ValueError(
                    f"Réglage invalide : {section}.{key} (minimum {minimum})."
                )
    level = config["logging"].get("level", "INFO")
    if not isinstance(level, str) or level.upper() not in (
        "DEBUG",
        "INFO",
        "WARNING",
        "ERROR",
        "CRITICAL",
    ):
        raise ValueError("Réglage invalide : logging.level.")
    return config


def handle_refresh(
    args: argparse.Namespace, config: dict, gbfs_client: GBFSClient
) -> int:
    """Raccorde la fonction refresh déjà présente dans le dépôt."""
    updated, count = refresh_reference_data(
        gbfs_client.gbfs_url, gbfs_client.network_dir
    )
    Console().print(
        f"Références mises à jour : {updated:%d/%m/%Y %H:%M} — {count} stations"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    """Point d'entrée partagé des commandes disponibles."""
    parser = argparse.ArgumentParser(
        prog="velo",
        description="Gestion du réseau V’Lille",
        epilog="Options historiques : --init, --favoris --ajouter STATION.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    register_status_subparser(subparsers)
    register_dashboard_subparser(subparsers)
    register_alerts_subparser(subparsers)
    refresh = subparsers.add_parser("refresh", help="Actualiser les références")
    refresh.set_defaults(func=handle_refresh)
    # Conserve l'interface historique de main.py, sans importer initialisation pour status.
    raw = sys.argv[1:] if argv is None else argv
    if raw and raw[0].partition("=")[0] in ("--init", "--favoris", "--ajouter"):
        from velo.main import main as legacy_main

        legacy_main(raw)
        return 0
    args = parser.parse_args(raw)
    try:
        config = load_config()
        logging.basicConfig(
            level=config["logging"].get("level", "INFO").upper(),
            format="%(asctime)s [%(levelname)s] %(message)s",
            handlers=[logging.FileHandler("app.log", encoding="utf-8")],
        )
        client = GBFSClient(
            config["network"]["gbfs_url"], Path(config["data"]["folder"])
        )
        return args.func(args, config, client)
    except (GBFSError, TypeError, ValueError, OSError) as exc:
        logger.error("%s", exc)
        Console(stderr=True).print(Text(f"Erreur : {exc}", style="red"))
        return 1
