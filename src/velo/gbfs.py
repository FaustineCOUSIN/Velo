import json
import logging
from datetime import datetime
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

logger = logging.getLogger(__name__)

TARGET_FEEDS = ("system_information", "station_information", "vehicle_types")


class GBFSError(Exception):
    """Erreur levée lors de la récupération ou validation des données GBFS."""


def fetch_json(url: str, timeout: int = 10) -> dict:
    """Télécharge et parse un fichier JSON depuis une URL."""
    logger.debug("Téléchargement de %s", url)
    try:
        with urlopen(url, timeout=timeout) as response:
            raw_data = response.read().decode("utf-8")
            return json.loads(raw_data)
    except (URLError, TimeoutError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        logger.error("Échec de récupération sur %s : %s", url, exc)
        raise GBFSError(f"Impossible de récupérer des données valides depuis {url}") from exc


def discover_feed_urls(gbfs_url: str) -> dict[str, str]:
    """Découvre les URLs des flux requis à partir de l'index gbfs.json."""
    index_data = fetch_json(gbfs_url)
    data_section = index_data.get("data", {})
    
    # Gestion de la structure GBFS (langue 'fr' prioritaire, sinon première langue disponible)
    lang_block = data_section.get("fr") or next(iter(data_section.values()), None)
    if not isinstance(lang_block, dict) or "feeds" not in lang_block:
        raise GBFSError("Format de gbfs.json invalide : section 'feeds' introuvable.")

    feeds_map = {feed["name"]: feed["url"] for feed in lang_block["feeds"] if "name" in feed and "url" in feed}
    
    missing = [name for name in TARGET_FEEDS if name not in feeds_map]
    if missing:
        raise GBFSError(f"Flux manquants dans gbfs.json : {', '.join(missing)}")

    return {name: feeds_map[name] for name in TARGET_FEEDS}


def refresh_reference_data(gbfs_url: str, network_dir: Path) -> tuple[datetime, int]:
    """Met à jour les 3 fichiers de référence et retourne (date_maj, nb_stations)."""
    if not network_dir.exists():
        raise GBFSError(f"Dossier réseau introuvable ({network_dir}). Lancez 'velo init' d'abord.")

    feed_urls = discover_feed_urls(gbfs_url)
    downloaded_payloads: dict[str, dict] = {}

    # 1. Téléchargement et validation en mémoire avant toute écriture disque
    for feed_name, url in feed_urls.items():
        payload = fetch_json(url)
        if "data" not in payload or "last_updated" not in payload:
            raise GBFSError(f"Le flux {feed_name} ne contient pas les clés GBFS attendues.")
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