import json
import logging
from collections.abc import Sequence
from pathlib import Path

from velo.alerts import StationStatus

logger = logging.getLogger(__name__)

def ajouterFavori(favori):
  """
  Ajoute un favori à la liste des favoris.

  Args:
    favori (str): Le favori à ajouter.
  """
  nomFichierFavoris = Path("dataUtilisateur") / "favoris.json"
  if not nomFichierFavoris.exists():
    nomFichierFavoris.parent.mkdir(parents=True, exist_ok=True)

    if not nomFichierFavoris.exists():
      nomFichierFavoris.write_text("[]", encoding="utf-8")

  #Récupère le fichier de favoris et ajoute le favori à la liste
  with open(nomFichierFavoris, "r", encoding="utf-8") as fichierFavoris:
    favoris = json.load(fichierFavoris)

    if favori not in favoris and len(favoris) < 10:
      favoris.append(favori)
    elif favori in favoris:
      logger.info(f"La station {favori} est déjà dans la liste des favoris")
      print(f"La station {favori} est déjà dans la liste des favoris")
      
    elif len(favoris) >= 10:
      logger.info("Il y a trop de stations dans les favoris. Veuillez en retirer un.")
      print("Il y a trop de stations dans les favoris. Veuillez en retirer un")

  #Écrit la liste mise à jour dans le fichier de favoris
  with open(nomFichierFavoris, "w", encoding="utf-8") as fichierFavoris:
    json.dump(favoris, fichierFavoris)


def get_favorite_stations(
    stations: Sequence[StationStatus],
    path: Path = Path("dataUtilisateur") / "favoris.json",
) -> tuple[list[StationStatus], list[str]]:
    """Retourne les favoris du relevé et les avertissements (lecture seule).

    Le dépôt actuel enregistre des noms ; les identifiants sont aussi acceptés.
    """
    try:
        with path.open(encoding="utf-8") as file:
            favorites = json.load(file)
    except FileNotFoundError:
        return [], []
    except (OSError, ValueError):
        return [], ["Impossible de lire le fichier des favoris."]
    if not isinstance(favorites, list):
        return [], ["Format du fichier des favoris invalide."]
    selected, warnings, seen = [], [], set()
    for entry in favorites:
        if not isinstance(entry, (str, int)) or isinstance(entry, bool):
            warnings.append("Entrée de favori invalide.")
            continue
        key = str(entry)
        matches = [s for s in stations if s.station_id == key]
        if not matches:
            matches = [s for s in stations if s.name.casefold() == key.casefold()]
        if len(matches) != 1:
            warnings.append(f"Favori absent ou ambigu : {key}.")
            continue
        station = matches[0]
        if station.station_id not in seen:
            selected.append(station)
            seen.add(station.station_id)
    return selected, warnings
