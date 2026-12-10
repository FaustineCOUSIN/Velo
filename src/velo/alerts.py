from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class StationStatus:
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
class AlertsSummary:
    """Résultat catégorisé des alertes du réseau."""

    out_of_service: list[StationStatus]
    low_bikes: list[StationStatus]
    low_docks: list[StationStatus]

    @property
    def is_empty(self) -> bool:
        """Vérifie s'il n'y a aucune alerte active."""
        return not (self.out_of_service or self.low_bikes or self.low_docks)


def resolve_threshold(cli_value: int | None, config_value: int | None, default: int = 2) -> int:
    """Applique l'ordre de priorité : CLI > config.yaml > défaut."""
    if cli_value is not None:
        return cli_value
    if config_value is not None:
        return config_value
    return default


def compute_alerts(
    stations: Sequence[StationStatus],
    low_bikes_threshold: int,
    low_docks_threshold: int,
) -> AlertsSummary:
    """
    Classe les stations selon les seuils d'alerte.
    Une station hors service n'est pas signalée comme vide ou pleine.
    """
    out_of_service: list[StationStatus] = []
    low_bikes: list[StationStatus] = []
    low_docks: list[StationStatus] = []

    for station in stations:
        if station.is_out_of_service:
            out_of_service.append(station)
            continue

        if station.bikes <= low_bikes_threshold:
            low_bikes.append(station)

        if station.docks <= low_docks_threshold:
            low_docks.append(station)

    return AlertsSummary(
        out_of_service=out_of_service,
        low_bikes=low_bikes,
        low_docks=low_docks,
    )