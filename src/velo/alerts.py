"""Logique métier et structures de données pour les alertes réseau."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class statutStation:
    """Représentation interne de l'état d'une station."""

    station_id: str
    name: str
    bikes: int
    docks: int
    is_installed: bool
    is_renting: bool
    is_returning: bool

    @property
    def is_out_of_service(self) -> bool:
        """Détermine si la station est hors service."""
        return not (self.is_installed and self.is_renting and self.is_returning)


@dataclass(frozen=True)
class sommaireAlerts:
    """Résultat catégorisé des alertes du réseau."""

    out_of_service: list[statutStation]
    low_bikes: list[statutStation]
    low_docks: list[statutStation]

    @property
    def is_empty(self) -> bool:
        """Vérifie s'il n'y a aucune alerte active."""
        return not (self.out_of_service or self.low_bikes or self.low_docks)


def resolve_threshold(
    cli_value: int | None,
    config_value: object,
    default: int = 2,
    setting_name: str = "seuil",
) -> int:
    """Applique l'ordre de priorité : CLI > config.yaml > défaut, avec validation."""
    if cli_value is not None:
        if isinstance(cli_value, bool) or not isinstance(cli_value, int) or cli_value < 0:
            raise ValueError(f"Option '{setting_name}' invalide (entier >= 0 attendu).")
        return cli_value

    if config_value is not None:
        if isinstance(config_value, bool) or not isinstance(config_value, int) or config_value < 0:
            raise ValueError(
                f"Réglage '{setting_name}' invalide dans config.yaml (entier >= 0 attendu)."
            )
        return config_value

    return default


def compute_alerts(
    stations: Sequence[statutStation],
    low_bikes_threshold: int,
    low_docks_threshold: int,
) -> sommaireAlerts:
    """Classe les stations selon les seuils d'alerte.

    Une station hors service n'est pas signalée une seconde fois comme vide ou pleine.
    """
    if low_bikes_threshold < 0 or low_docks_threshold < 0:
        raise ValueError("Les seuils d'alerte doivent être positifs ou nuls.")

    out_of_service: list[statutStation] = []
    low_bikes: list[statutStation] = []
    low_docks: list[statutStation] = []

    for station in stations:
        if station.is_out_of_service:
            out_of_service.append(station)
            continue

        if station.bikes <= low_bikes_threshold:
            low_bikes.append(station)

        if station.docks <= low_docks_threshold:
            low_docks.append(station)

    out_of_service.sort(key=lambda s: (s.name.casefold(), s.station_id))
    low_bikes.sort(key=lambda s: (s.bikes, s.name.casefold(), s.station_id))
    low_docks.sort(key=lambda s: (s.docks, s.name.casefold(), s.station_id))

    return sommaireAlerts(
        out_of_service=out_of_service,
        low_bikes=low_bikes,
        low_docks=low_docks,
    )
