import json
import logging
from datetime import UTC, datetime, timedelta
from http.client import HTTPException
from pathlib import Path
from urllib.request import Request, urlopen

from velo.alerts import StationStatus

logger = logging.getLogger(__name__)

TARGET_FEEDS = ("system_information", "station_information", "vehicle_types")


class GBFSError(Exception):
    """Erreur levée lors de la récupération ou validation des données GBFS."""


def fetch_json(url: str, timeout: int = 10) -> dict:
    """Télécharge et parse un fichier JSON depuis une URL."""
    logger.debug("Téléchargement de %s", url)
    try:
        # Le serveur V'Lille refuse le User-Agent par défaut d'urllib.
        request = Request(
            url, headers={"User-Agent": "velo/0.1.0", "Accept": "application/json"}
        )
        with urlopen(request, timeout=timeout) as response:
            raw_data = response.read().decode("utf-8")
            payload = json.loads(raw_data)
            if not isinstance(payload, dict):
                raise GBFSError("Le document GBFS doit être un objet JSON.")
            return payload
    except (OSError, ValueError, HTTPException) as exc:
        logger.error("Échec de récupération sur %s : %s", url, exc)
        raise GBFSError(f"Impossible de lire le flux GBFS : {exc}") from exc


def discover_feed_urls(
    gbfs_url: str,
    required: tuple[str, ...] = TARGET_FEEDS,
) -> dict[str, str]:
    """Découvre les URLs des flux requis à partir de l'index gbfs.json."""
    index_data = fetch_json(gbfs_url)
    data_section = index_data.get("data")
    if not isinstance(data_section, dict):
        raise GBFSError("Format de gbfs.json invalide : section data absente.")
    lang_block = data_section.get("fr") or next(iter(data_section.values()), None)
    if not isinstance(lang_block, dict) or not isinstance(
        lang_block.get("feeds"), list
    ):
        raise GBFSError("Format de gbfs.json invalide : section feeds absente.")
    feeds_map = {}
    for feed in lang_block["feeds"]:
        if not isinstance(feed, dict):
            raise GBFSError("Entrée de flux GBFS invalide.")
        name, url = feed.get("name"), feed.get("url")
        if not isinstance(name, str) or not isinstance(url, str):
            raise GBFSError("Nom ou URL de flux GBFS invalide.")
        feeds_map[name] = url
    missing = [name for name in required if name not in feeds_map]
    if missing:
        raise GBFSError(f"Flux manquants dans gbfs.json : {', '.join(missing)}")
    return {name: feeds_map[name] for name in required}


def refresh_reference_data(gbfs_url: str, network_dir: Path) -> tuple[datetime, int]:
    """Met à jour les 3 fichiers de référence et retourne (date_maj, nb_stations)."""
    if not network_dir.exists():
        raise GBFSError(
            f"Dossier réseau introuvable ({network_dir}). Lancez 'velo init' d'abord."
        )

    feed_urls = discover_feed_urls(gbfs_url)
    downloaded_payloads: dict[str, dict] = {}

    # 1. Téléchargement et validation en mémoire avant toute écriture disque
    for feed_name, url in feed_urls.items():
        payload = fetch_json(url)
        if "data" not in payload or "last_updated" not in payload:
            raise GBFSError(
                f"Le flux {feed_name} ne contient pas les clés GBFS attendues."
            )
        downloaded_payloads[feed_name] = payload

    # 2. Écriture sur disque en UTF-8
    for feed_name, payload in downloaded_payloads.items():
        target_file = network_dir / f"{feed_name}.json"
        with target_file.open("w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    station_info = downloaded_payloads["station_information"]
    last_updated = datetime.fromtimestamp(station_info["last_updated"]).astimezone()
    station_count = len(station_info["data"].get("stations", []))

    return last_updated, station_count


def _timestamp(value: object) -> datetime:
    """Convertit un timestamp GBFS 2.3 en date locale avec fuseau."""
    if type(value) is not int or value < 0:
        raise GBFSError("Timestamp GBFS invalide.")
    try:
        return datetime.fromtimestamp(value, tz=UTC).astimezone()
    except (ValueError, OverflowError, OSError) as exc:
        raise GBFSError("Timestamp GBFS hors limites.") from exc


def _read_reference(path: Path) -> dict:
    """Lit un fichier de référence local."""
    try:
        with path.open(encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, ValueError) as exc:
        raise GBFSError(f"Référence illisible : {path}. Lancez velo refresh.") from exc
    if not isinstance(data, dict):
        raise GBFSError(f"Référence invalide : {path}.")
    return data


def _station_rows(payload: dict) -> list:
    """Vérifie la structure data.stations."""
    data = payload.get("data")
    if not isinstance(data, dict) or not isinstance(data.get("stations"), list):
        raise GBFSError("Liste GBFS data.stations invalide.")
    return data["stations"]


def _station_id(row: dict) -> str:
    value = row.get("station_id")
    if not isinstance(value, str) or not value.strip():
        raise GBFSError("station_id GBFS invalide.")
    return value


def _count(row: dict, key: str) -> int:
    value = row.get(key)
    if type(value) is not int or value < 0:
        raise GBFSError(f"Nombre invalide : {key} (station {row.get('station_id')}).")
    return value


def _flag(row: dict, key: str) -> bool:
    value = row.get(key)
    if type(value) not in (bool, int) or value not in (0, 1):
        raise GBFSError(
            f"Indicateur invalide : {key} (station {row.get('station_id')})."
        )
    return bool(value)


class GBFSClient:
    """Adaptateur partagé entre status, alerts et dashboard."""

    def __init__(self, gbfs_url: str, network_dir: Path):
        self.gbfs_url = gbfs_url
        self.network_dir = network_dir
        self.warnings: list[str] = []

    def reference_warnings(self, max_age_days: int) -> list[str]:
        """Détecte les références absentes, invalides ou trop anciennes."""
        now = datetime.now(UTC)
        warnings = []
        for name in TARGET_FEEDS:
            try:
                payload = _read_reference(self.network_dir / f"{name}.json")
                updated = _timestamp(payload.get("last_updated"))
                if now - updated > timedelta(days=max_age_days):
                    warnings.append(f"{name}.json ancien : lancez velo refresh.")
            except GBFSError:
                warnings.append(
                    f"{name}.json absent ou invalide : lancez velo refresh."
                )
        return warnings

    def fetch_live_stations(self) -> tuple[datetime, list[StationStatus]]:
        """Télécharge l'état courant et associe chaque ID à son nom local."""
        self.warnings = []
        info = _read_reference(self.network_dir / "station_information.json")
        names = {}
        for row in _station_rows(info):
            if not isinstance(row, dict):
                raise GBFSError("Station de référence invalide.")
            sid = _station_id(row)
            name = row.get("name")
            if not isinstance(name, str) or not name.strip() or sid in names:
                raise GBFSError(f"Nom manquant ou ID de référence dupliqué : {sid}.")
            names[sid] = name
        urls = discover_feed_urls(self.gbfs_url, ("station_status",))
        payload = fetch_json(urls["station_status"])
        updated = _timestamp(payload.get("last_updated"))
        stations = []
        seen = set()
        for row in _station_rows(payload):
            if not isinstance(row, dict):
                raise GBFSError("État de station invalide.")
            sid = _station_id(row)
            if sid in seen:
                raise GBFSError(f"ID dupliqué dans station_status : {sid}.")
            seen.add(sid)
            stations.append(
                StationStatus(
                    station_id=sid,
                    name=names.get(sid, f"Station {sid}"),
                    bikes=_count(row, "num_bikes_available"),
                    docks=_count(row, "num_docks_available"),
                    is_installed=_flag(row, "is_installed"),
                    is_renting=_flag(row, "is_renting"),
                    is_returning=_flag(row, "is_returning"),
                )
            )
        if seen != set(names):
            self.warnings.append(
                "IDs des références et du relevé différents : lancez velo refresh."
            )
        if not stations:
            self.warnings.append("Le flux ne contient aucune station.")
        return updated, stations
