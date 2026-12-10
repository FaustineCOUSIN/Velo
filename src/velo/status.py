"""Calcul des statistiques du réseau, sans accès réseau ni affichage."""

from collections.abc import Sequence
from dataclasses import dataclass

from velo.alerts import StationStatus


@dataclass(frozen=True)
class NetworkStatistics:
    """Statistiques calculées sur un relevé du réseau."""

    total: int
    operational: int
    out_of_service: int
    empty: int
    full: int
    bikes: int
    docks: int
    fill_rate: float | None


def compute_statistics(stations: Sequence[StationStatus]) -> NetworkStatistics:
    """Exclut les stations hors service des disponibilités et taux."""
    operational = [s for s in stations if not s.is_out_of_service]
    bikes = sum(s.bikes for s in operational)
    docks = sum(s.docks for s in operational)
    return NetworkStatistics(
        total=len(stations),
        operational=len(operational),
        out_of_service=len(stations) - len(operational),
        empty=sum(s.bikes == 0 for s in operational),
        full=sum(s.docks == 0 for s in operational),
        bikes=bikes,
        docks=docks,
        fill_rate=100 * bikes / (bikes + docks) if bikes + docks else None,
    )
