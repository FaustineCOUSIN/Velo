from datetime import datetime

from rich.console import Console, Group
from rich.table import Table
from rich.text import Text

from velo.alerts import AlertsSummary, StationStatus
from velo.status import NetworkStatistics


def build_alerts(summary: AlertsSummary) -> Group:
    """Produit le même contenu pour alerts et dashboard."""
    if summary.is_empty:
        return Group(Text("Aucune alerte sur le réseau.", style="green"))
    lines = []
    for title, stations, style, quantity in (
        ("Hors service", summary.out_of_service, "red", None),
        ("Vide ou presque", summary.low_bikes, "yellow", "bikes"),
        ("Pleine ou presque", summary.low_docks, "blue", "docks"),
    ):
        if stations:
            lines.append(Text(f"{title} ({len(stations)})", style=f"bold {style}"))
            labels = Text()
            for index, station in enumerate(stations):
                if index:
                    labels.append(", ")
                labels.append(station.station_id, style="bold")
                labels.append(f" {station.name}")
                if quantity == "bikes":
                    labels.append(f" ({station.bikes})")
                elif quantity == "docks":
                    unit = "places" if station.docks > 1 else "place"
                    labels.append(f" ({station.docks} {unit})")
            lines.append(labels)
    return Group(*lines)


def render_alerts(
    console: Console, network_name: str, last_updated: datetime, summary: AlertsSummary
) -> None:
    """Affiche les alertes dans le terminal."""
    console.print(Text(f"{network_name} — alertes du {last_updated:%d/%m/%Y à %H:%M}"))
    console.print(build_alerts(summary))


def build_status_table(stats: NetworkStatistics) -> Table:
    """Construit un affichage réutilisable par status et dashboard."""
    table = Table(title="État du réseau", expand=True)
    table.add_column("Indicateur")
    table.add_column("Valeur", justify="right")
    rows = [
        ("Stations en service", f"{stats.operational} / {stats.total}"),
        ("Hors service", str(stats.out_of_service)),
        ("Stations vides", str(stats.empty)),
        ("Stations pleines", str(stats.full)),
        ("Vélos disponibles", str(stats.bikes)),
        ("Places libres", str(stats.docks)),
        (
            "Taux de remplissage",
            f"{stats.fill_rate:.0f} %" if stats.fill_rate is not None else "N/A",
        ),
    ]
    for label, value in rows:
        table.add_row(label, value)
    return table


def build_favorites_table(
    stations: list[StationStatus],
    previous: dict[str, StationStatus],
) -> Table:
    """Affiche les favoris et les variations depuis le précédent relevé."""
    table = Table(title="Favoris", expand=True)
    for column in ("ID", "Station", "Vélos (Δ)", "Places (Δ)", "État"):
        table.add_column(column)

    def variation(current: int, old: int | None) -> str:
        return str(current) if old is None else f"{current} ({current - old:+d})"

    for station in stations:
        old = previous.get(station.station_id)
        table.add_row(
            station.station_id,
            Text(station.name),
            variation(station.bikes, old.bikes if old else None),
            variation(station.docks, old.docks if old else None),
            "Hors service" if station.is_out_of_service else "En service",
        )
    if not stations:
        table.add_row("—", "Aucun favori disponible", "—", "—", "—")
    return table
