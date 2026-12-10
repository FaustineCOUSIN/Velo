"""Module GBFS responsable de la découverte, validation et lecture des flux du réseau."""

from __future__ import annotations
from urllib.request import Request, urlopen
import json
import logging
import math
import re
import sys
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta
from http.client import HTTPException
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import urlopen

import yaml

from velo.alerts import StationStatus

logger = logging.getLogger(__name__)

TARGET_FEEDS: tuple[str, ...] = (
    "system_information",
    "station_information",
    "vehicle_types",
)
DEFAULT_CONFIG_PATH: Path = Path(".config") / "config.yaml"
DEFAULT_TIMEOUT_SECONDS: int = 10
DEFAULT_MAX_AGE_DAYS: int = 7


class GBFSError(Exception):
    """Erreur levée lors de la récupération ou de la validation des données GBFS."""


class ConfigError(Exception):
    """Erreur levée lorsque le fichier de configuration est absent ou invalide."""


@dataclass(frozen=True)
class RefreshConfig:
    """Paramètres validés nécessaires aux commandes ``velo refresh`` et ``velo alerts``."""

    network_name: str
    gbfs_url: str
    data_folder: Path
    max_age_days: int = DEFAULT_MAX_AGE_DAYS

    @property
    def network_dir(self) -> Path:
        """Retourne le dossier dédié au réseau dans le dossier de données."""
        return self.data_folder / build_network_slug(self.network_name)


def _is_valid_http_url(url: object) -> bool:
    """Vérifie qu'une valeur est une URL HTTP ou HTTPS syntaxiquement valide."""
    if not isinstance(url, str) or not url.strip():
        return False
    parsed = urlparse(url.strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _is_positive_int(value: object) -> bool:
    """Vérifie qu'une valeur est un entier strictement positif (hors booléen)."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


def build_network_slug(network_name: str) -> str:
    """Normalise le nom d'un réseau en nom de dossier portable (ex. ``V'Lille`` -> ``vlille``)."""
    normalized = unicodedata.normalize("NFKD", network_name)
    ascii_only = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "", ascii_only)
    return slug or "network"


def load_config(config_path: Path = DEFAULT_CONFIG_PATH) -> tuple[RefreshConfig, dict]:
    """Charge et valide la configuration complète du réseau."""
    if not config_path.is_file():
        raise ConfigError(
            f"Configuration introuvable ({config_path}). Lancez 'velo --init' d'abord."
        )

    try:
        with config_path.open("r", encoding="utf-8") as handle:
            raw_config = yaml.safe_load(handle)
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"Impossible de lire {config_path} : {exc}") from exc

    if not isinstance(raw_config, dict):
        raise ConfigError(
            f"Configuration invalide dans {config_path} : un mapping YAML est attendu."
        )

    network_cfg = raw_config.get("network")
    if not isinstance(network_cfg, dict):
        raise ConfigError("Réglage 'network' manquant ou invalide dans config.yaml.")

    network_name = network_cfg.get("name")
    if not isinstance(network_name, str) or not network_name.strip():
        raise ConfigError("Réglage 'network.name' manquant ou invalide dans config.yaml.")

    gbfs_url = network_cfg.get("gbfs_url")
    if not _is_valid_http_url(gbfs_url):
        raise ConfigError(
            "Réglage 'network.gbfs_url' invalide dans config.yaml (URL http/https attendue)."
        )

    data_cfg = raw_config.get("data")
    if not isinstance(data_cfg, dict):
        raise ConfigError("Réglage 'data' manquant ou invalide dans config.yaml.")

    raw_folder = data_cfg.get("folder")
    if not isinstance(raw_folder, str) or not raw_folder.strip():
        raise ConfigError("Réglage 'data.folder' manquant ou invalide dans config.yaml.")

    refresh_cfg = raw_config.get("refresh")
    max_age_days = DEFAULT_MAX_AGE_DAYS
    if refresh_cfg is not None:
        if not isinstance(refresh_cfg, dict):
            raise ConfigError("Réglage 'refresh' invalide dans config.yaml.")
        if "max_age_days" in refresh_cfg:
            raw_max_age = refresh_cfg["max_age_days"]
            if not _is_positive_int(raw_max_age):
                raise ConfigError(
                    "Réglage 'refresh.max_age_days' invalide dans config.yaml (entier >= 1 attendu)."
                )
            max_age_days = raw_max_age

    validated = RefreshConfig(
        network_name=network_name.strip(),
        gbfs_url=gbfs_url.strip(),
        data_folder=Path(raw_folder.strip()),
        max_age_days=max_age_days,
    )
    return validated, raw_config


def load_refresh_config(config_path: Path = DEFAULT_CONFIG_PATH) -> RefreshConfig:
    """Charge et valide la configuration requise pour rafraîchir les données du réseau."""
    validated, _ = load_config(config_path)
    return validated


def fetch_json(url: str, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> dict:
    """Télécharge et décode un objet JSON depuis une URL HTTP/HTTPS."""
    if not _is_valid_http_url(url):
        raise GBFSError(f"URL GBFS invalide : {url!r}")

    logger.debug("Téléchargement de %s", url)
    req = Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; VeloCLI/0.1; +https://github.com)",
            "Accept": "application/json",
        },
    )
    try:
        with urlopen(req, timeout=timeout) as response:
            raw_data = response.read().decode("utf-8")
            data = json.loads(raw_data)
    except (
        URLError,
        HTTPException,
        TimeoutError,
        OSError,
        ValueError,
        json.JSONDecodeError,
        UnicodeDecodeError,
    ) as exc:
        logger.error("Échec de récupération sur %s : %s", url, exc)
        raise GBFSError(f"Impossible de récupérer des données valides depuis {url}") from exc

    if not isinstance(data, dict):
        raise GBFSError(f"Format JSON inattendu depuis {url} (objet JSON attendu).")
    return data


    """Télécharge et décode un objet JSON depuis une URL HTTP/HTTPS."""
    if not _is_valid_http_url(url):
        raise GBFSError(f"URL GBFS invalide : {url!r}")

    logger.debug("Téléchargement de %s", url)
    try:
        with urlopen(url, timeout=timeout) as response:
            raw_data = response.read().decode("utf-8")
            data = json.loads(raw_data)
    except (
        URLError,
        HTTPException,
        TimeoutError,
        OSError,
        ValueError,
        json.JSONDecodeError,
        UnicodeDecodeError,
    ) as exc:
        logger.error("Échec de récupération sur %s : %s", url, exc)
        raise GBFSError(f"Impossible de récupérer des données valides depuis {url}") from exc

    if not isinstance(data, dict):
        raise GBFSError(f"Format JSON inattendu depuis {url} (objet JSON attendu).")
    return data


def _extract_feeds_list(index_data: dict) -> list:
    """Extrait la liste des flux depuis gbfs.json (compatible GBFS v2.x et v3.0)."""
    data_section = index_data.get("data")
    if not isinstance(data_section, dict) or not data_section:
        raise GBFSError("Format de gbfs.json invalide : section 'data' introuvable.")

    if isinstance(data_section.get("feeds"), list):
        return data_section["feeds"]

    lang_block = (
        data_section.get("fr")
        or data_section.get("en")
        or next((val for val in data_section.values() if isinstance(val, dict)), None)
    )
    if not isinstance(lang_block, dict) or not isinstance(lang_block.get("feeds"), list):
        raise GBFSError("Format de gbfs.json invalide : section 'feeds' introuvable.")

    return lang_block["feeds"]


def _discover_all_feeds(gbfs_url: str) -> dict[str, str]:
    """Découvre l'ensemble des URLs de flux déclarés dans ``gbfs.json``."""
    index_data = fetch_json(gbfs_url)
    feeds_list = _extract_feeds_list(index_data)

    feeds_map: dict[str, str] = {}
    for feed in feeds_list:
        if not isinstance(feed, dict):
            continue
        name = feed.get("name")
        url = feed.get("url")
        if isinstance(name, str) and name and _is_valid_http_url(url):
            feeds_map[name] = url.strip()

    return feeds_map


def discover_feed_urls(gbfs_url: str) -> dict[str, str]:
    """Découvre les URLs des 3 flux de référence à partir de l'index ``gbfs.json``."""
    feeds_map = _discover_all_feeds(gbfs_url)
    missing = [name for name in TARGET_FEEDS if name not in feeds_map]
    if missing:
        raise GBFSError(f"Flux manquants dans gbfs.json : {', '.join(missing)}")

    return {name: feeds_map[name] for name in TARGET_FEEDS}


def _parse_last_updated(raw_value: object, feed_name: str) -> datetime:
    """Valide et convertit le champ ``last_updated`` (timestamp POSIX ou ISO 8601)."""
    if isinstance(raw_value, (int, float)) and not isinstance(raw_value, bool):
        if not math.isfinite(raw_value) or raw_value < 0:
            raise GBFSError(f"Champ 'last_updated' invalide dans {feed_name}.")
        try:
            return datetime.fromtimestamp(raw_value).astimezone()
        except (OSError, OverflowError, ValueError) as exc:
            raise GBFSError(f"Champ 'last_updated' hors plage dans {feed_name}.") from exc

    if isinstance(raw_value, str) and raw_value.strip():
        try:
            parsed = datetime.fromisoformat(raw_value.strip())
        except ValueError as exc:
            raise GBFSError(f"Champ 'last_updated' ISO 8601 invalide dans {feed_name}.") from exc
        return parsed.astimezone()

    raise GBFSError(f"Champ 'last_updated' invalide ou manquant dans {feed_name}.")


def _validate_feed_payload(feed_name: str, payload: dict) -> datetime:
    """Valide la structure d'un flux GBFS et retourne son horodatage ``last_updated``."""
    if "data" not in payload or "last_updated" not in payload:
        raise GBFSError(f"Le flux {feed_name} ne contient pas les clés GBFS attendues.")

    last_updated = _parse_last_updated(payload["last_updated"], feed_name)
    data = payload["data"]
    if not isinstance(data, dict):
        raise GBFSError(f"Section 'data' invalide dans le flux {feed_name}.")

    if feed_name == "system_information":
        if not isinstance(data.get("name"), str) and not isinstance(data.get("system_id"), str):
            raise GBFSError(
                "Le flux system_information ne contient ni 'name' ni 'system_id' valide."
            )
    elif feed_name == "station_information":
        stations = data.get("stations")
        if not isinstance(stations, list):
            raise GBFSError("Le flux station_information doit contenir une liste 'stations'.")
        for station in stations:
            if not isinstance(station, dict):
                raise GBFSError("Entrée de station invalide dans station_information.")
            station_id = station.get("station_id")
            valid_id = (
                isinstance(station_id, (str, int))
                and not isinstance(station_id, bool)
                and str(station_id) != ""
            )
            if not valid_id or not isinstance(station.get("name"), str):
                raise GBFSError(
                    "Station invalide dans station_information ('station_id' ou 'name' manquant)."
                )
    elif feed_name == "vehicle_types":
        vehicle_types = data.get("vehicle_types")
        if not isinstance(vehicle_types, list):
            raise GBFSError("Le flux vehicle_types doit contenir une liste 'vehicle_types'.")
        for vtype in vehicle_types:
            if not isinstance(vtype, dict) or not isinstance(vtype.get("vehicle_type_id"), str):
                raise GBFSError("Entrée invalide dans vehicle_types ('vehicle_type_id' attendu).")

    return last_updated


def _write_json_atomic(target_file: Path, payload: dict) -> None:
    """Écrit un fichier JSON en UTF-8 via un fichier temporaire pour éviter toute corruption."""
    temp_file = target_file.with_name(f".{target_file.name}.tmp")
    try:
        with temp_file.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
        temp_file.replace(target_file)
    except OSError as exc:
        if temp_file.exists():
            temp_file.unlink(missing_ok=True)
        raise GBFSError(f"Impossible d'écrire le fichier {target_file} : {exc}") from exc


def refresh_reference_data(gbfs_url: str, network_dir: Path) -> tuple[datetime, int]:
    """Télécharge, valide et enregistre les 3 fichiers de référence dans ``network_dir``."""
    logger.info("Découverte des flux GBFS depuis %s", gbfs_url)
    feed_urls = discover_feed_urls(gbfs_url)
    downloaded_payloads: dict[str, dict] = {}
    feed_timestamps: dict[str, datetime] = {}

    for feed_name, url in feed_urls.items():
        payload = fetch_json(url)
        feed_timestamps[feed_name] = _validate_feed_payload(feed_name, payload)
        downloaded_payloads[feed_name] = payload

    try:
        network_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise GBFSError(f"Impossible de créer le dossier {network_dir} : {exc}") from exc

    for feed_name, payload in downloaded_payloads.items():
        _write_json_atomic(network_dir / f"{feed_name}.json", payload)

    station_count = len(downloaded_payloads["station_information"]["data"]["stations"])
    last_updated = feed_timestamps["station_information"]
    logger.info("Mise à jour enregistrée dans %s (%d stations)", network_dir, station_count)

    return last_updated, station_count


def _parse_bool_flag(raw_value: object, default: bool = True) -> bool:
    """Convertit les drapeaux GBFS (booléen ou entier 0/1) en booléen Python."""
    if isinstance(raw_value, bool):
        return raw_value
    if isinstance(raw_value, int):
        return raw_value != 0
    return default


class GBFSClient:
    """Client combinant les données de référence locales et le flux temps réel GBFS."""

    def __init__(
        self,
        gbfs_url: str,
        network_dir: Path,
        max_age_days: int = DEFAULT_MAX_AGE_DAYS,
    ) -> None:
        self.gbfs_url = gbfs_url
        self.network_dir = network_dir
        self.max_age_days = max_age_days
        self.last_warning: str | None = None

    def _load_station_names(self) -> dict[str, str]:
        """Charge la correspondance ``station_id -> nom`` depuis le cache local."""
        info_file = self.network_dir / "station_information.json"
        if not info_file.is_file():
            raise GBFSError(
                f"Fichier de référence introuvable ({info_file}). Lancez 'velo refresh' d'abord."
            )

        try:
            with info_file.open("r", encoding="utf-8") as handle:
                payload = json.load(handle)
        except (OSError, json.JSONDecodeError) as exc:
            raise GBFSError(f"Impossible de lire {info_file} : {exc}") from exc

        last_updated = _validate_feed_payload("station_information", payload)
        age = datetime.now().astimezone() - last_updated
        if age > timedelta(days=self.max_age_days):
            self.last_warning = (
                f"Les données de référence datent de {age.days} jours "
                f"(> {self.max_age_days} jours). Pensez à exécuter 'velo refresh'."
            )

        names: dict[str, str] = {}
        for station in payload["data"]["stations"]:
            names[str(station["station_id"])] = station["name"]
        return names

    def fetch_live_stations(self) -> tuple[datetime, list[StationStatus]]:
        """Récupère l'état en temps réel de toutes les stations du réseau."""
        self.last_warning = None
        station_names = self._load_station_names()

        feeds_map = _discover_all_feeds(self.gbfs_url)
        status_url = feeds_map.get("station_status")
        if not status_url:
            raise GBFSError("Flux 'station_status' introuvable dans gbfs.json.")

        payload = fetch_json(status_url)
        if "data" not in payload or "last_updated" not in payload:
            raise GBFSError("Le flux station_status ne contient pas les clés GBFS attendues.")

        last_updated = _parse_last_updated(payload["last_updated"], "station_status")
        data = payload["data"]
        if not isinstance(data, dict) or not isinstance(data.get("stations"), list):
            raise GBFSError("Section 'data.stations' invalide dans station_status.")

        results: list[StationStatus] = []
        for raw_st in data["stations"]:
            if not isinstance(raw_st, dict) or "station_id" not in raw_st:
                continue

            station_id = str(raw_st["station_id"])
            name = station_names.get(station_id, f"Station {station_id}")

            raw_bikes = raw_st.get("num_bikes_available", raw_st.get("num_vehicles_available", 0))
            raw_docks = raw_st.get("num_docks_available", 0)
            bikes = int(raw_bikes) if isinstance(raw_bikes, (int, float)) else 0
            docks = int(raw_docks) if isinstance(raw_docks, (int, float)) else 0

            is_installed = _parse_bool_flag(raw_st.get("is_installed"), default=True)
            is_renting = _parse_bool_flag(raw_st.get("is_renting"), default=True)
            is_returning = _parse_bool_flag(raw_st.get("is_returning"), default=True)

            results.append(
                StationStatus(
                    station_id=station_id,
                    name=name,
                    bikes=bikes,
                    docks=docks,
                    is_installed=is_installed,
                    is_renting=is_renting,
                    is_returning=is_returning,
                )
            )

        return last_updated, results


def cmd_refresh(config_path: Path = DEFAULT_CONFIG_PATH) -> int:
    """Point d'entrée de la commande ``velo refresh``. Retourne un code de sortie (0 ou 1)."""
    try:
        config = load_refresh_config(config_path)
        last_updated, station_count = refresh_reference_data(config.gbfs_url, config.network_dir)
    except (ConfigError, GBFSError) as exc:
        logger.error("%s", exc)
        print(f"Erreur : {exc}", file=sys.stderr)
        return 1

    date_str = last_updated.strftime("%d/%m/%Y à %H:%M")
    print(f"Mise à jour de {config.network_name} effectuée ({date_str}) : {station_count} stations.")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s : %(message)s")
    raise SystemExit(cmd_refresh())