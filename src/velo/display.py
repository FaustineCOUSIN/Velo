"""Fonctions d'affichage terminal avec Rich."""

from __future__ import annotations

from datetime import datetime

from rich.console import Console

from velo.alerts import AlertsSummary


def render_alerts(
    console: Console,
    network_name: str,
    last_updated: datetime,
    summary: AlertsSummary,
    warning: str | None = None,
) -> None:
    """Affiche le résumé des alertes dans le terminal."""
    date_str = last_updated.strftime("%d/%m/%Y à %H:%M")
    console.print(f"[bold]{network_name}[/bold] - alertes du {date_str}\n")

    if warning:
        console.print(f"[yellow]Avertissement : {warning}[/yellow]\n")

    if summary.is_empty:
        console.print("[green]Aucune alerte sur le réseau.[/green]")
        return

    if summary.out_of_service:
        items = ", ".join(
            f"[bold]{s.station_id}[/bold] {s.name}" for s in summary.out_of_service
        )
        console.print(
            f"[red bold]Hors service ({len(summary.out_of_service)})[/red bold]\n{items}\n"
        )

    if summary.low_bikes:
        items = ", ".join(
            f"[bold]{s.station_id}[/bold] {s.name} ({s.bikes})" for s in summary.low_bikes
        )
        console.print(
            f"[yellow bold]Vide ou presque ({len(summary.low_bikes)})[/yellow bold]\n{items}\n"
        )

    if summary.low_docks:
        items = ", ".join(
            f"[bold]{s.station_id}[/bold] {s.name} ({s.docks} place{'s' if s.docks > 1 else ''})"
            for s in summary.low_docks
        )
        console.print(
            f"[blue bold]Pleine ou presque ({len(summary.low_docks)})[/blue bold]\n{items}\n"
        )
