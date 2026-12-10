"""Point d'entrée principal de l'application Vélo."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from velo.initialisation import init
from velo.favorites import ajouterFavori, supprimerFavori, listeFavori
from velo.loggingConfiguration import loggingConfiguration
import logging
from pathlib import Path

import yaml
import os

from rich.console import Console

from velo.cli import build_parser, handle_alerts
from velo.gbfs import ConfigError, GBFSClient, cmd_refresh, load_config
from velo.initialisation import init
from velo.loggingConfiguration import loggingConfiguration


logger = logging.getLogger(__name__)


def main(argv: Sequence[str] | None = None) -> int:
    """Fonction principale du programme."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.init:
        init()
        return 0

    if args.command == "refresh":
        return cmd_refresh(args.config)

    if args.command == "alerts":
        err_console = Console(stderr=True)
        try:
            refresh_cfg, raw_config = load_config(args.config)
        except ConfigError as exc:
            logger.error("%s", exc)
            err_console.print(f"[red bold]Erreur :[/red bold] {exc}")
            return 1

        client = GBFSClient(
            gbfs_url=refresh_cfg.gbfs_url,
            network_dir=refresh_cfg.network_dir,
            max_age_days=refresh_cfg.max_age_days,
        )
        return handle_alerts(args, raw_config, client)
      
    if args.command == "favoris":
      if args.commande == "ajouter":
        ajouterFavori(args.ajouter)


    parser.print_help()
    return 1


if __name__ == "__main__":
    loggingConfiguration()
    raise SystemExit(main())
