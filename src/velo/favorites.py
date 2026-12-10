import json
import logging
import os
from velo.stations import recherche_chaine, passage_liste
from velo.donnees import donneesTempsReel, donneesStations
from collections.abc import Sequence
from pathlib import Path

from velo.alerts import StationStatus

logger = logging.getLogger(__name__)

def listeFavori():
  """
  Affiche la liste des favoris
  """

  #fichier favoris
  nomFichierFavoris = Path("dataUtilisateur") / "favoris.json"
  nomFichierFavoris = nomFichierFavoris
  if nomFichierFavoris.exists():
    with open(nomFichierFavoris, "r") as fichierFavoris:
      #Nous récupérons la liste des favoris
      favoris = json.load(fichierFavoris)
      #Nous testons que la liste ne soit pas vide
      if len(favoris) == 0:
        logger.info("Il n'y a pas de favoris dans la liste")
        print("Il n'y a pas de favoris dans la liste")
      else:
        #si la liste n'est pas vide

        #Nous récupérons les données des stations
        donneesStation = donneesStations()
        stations = passage_liste(
          donneesStation["data"]["stations"],
          ["station_id", "name", "capacity"],
        )
        
        # nous récupérons les données en temps réel et on les ajoute à la liste des stations
        reponse = donneesTempsReel()
        donnees = json.loads(reponse.decode("utf-8"))
        for station in stations:
          for stationTempsReel in donnees["data"]["stations"]:
            if station[0] == stationTempsReel["station_id"]:
              station.append(stationTempsReel["num_bikes_available"])

        #Nous parcourons les favoris
        for favori in favoris:
          #Nous recherchons la station
          station = recherche_chaine(stations, favori)
          #Si nous trouvons la station, Nous affichons ses données
          if len(station) == 0:
            logger.info(f"La station {favori} n'existe pas dans les données en temps réel")
            print(f"La station {favori} n'existe pas dans les données en temps réel")
          else:
            print(f"Station : {station[0][1]} - ID : {station[0][0]} - Vélos : {station[0][3]} - Places : {station[0][2]}")
        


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

    donneesStation = donneesStations()
    recherche = recherche_chaine(passage_liste(donneesStation["data"]["stations"], ["station_id", "name"]), favori)
    if len(recherche) > 1:
      print(recherche)
      logger.info("Trop de stations trouvées. Veuillez entrer un nom plus précis")
      print("Trop de stations trouvées. Veuillez entrer un nom plus précis")
    elif len(recherche) == 0:
      logger.info(f"La station {favori} n'existe pas.")
      print(f"La station {favori} n'existe pas.")
    elif recherche[0][1] not in favoris and len(favoris) < 10:
      favoris.append(recherche[0][1])
      logger.info(f"La station {recherche[0][1]} a été ajoutée à la liste des favoris")
      print(f"La station {recherche[0][1]} a été ajoutée à la liste des favoris")
    elif recherche[0][1] in favoris:
      logger.info(f"La station {recherche[0][1]} est déjà dans la liste des favoris")
      print(f"La station {recherche[0][1]} est déjà dans la liste des favoris")
    elif len(favoris) >= 10:
      logger.info("Il y a trop de stations dans les favoris. Veuillez en retirer un.")
      print("Il y a trop de stations dans les favoris. Veuillez en retirer un")

  #Écrit la liste mise à jour dans le fichier de favoris
  with open(nomFichierFavoris, "w", encoding="utf-8") as fichierFavoris:
    json.dump(favoris, fichierFavoris)


def supprimerFavori(favori):
  """
  Enlève un favori à la liste des favoris.

  Args:
    favori (str): Le favori à supprimer.
  """
  nomFichierFavoris = Path("dataUtilisateur") / "favoris.json"
  nomFichierFavoris = nomFichierFavoris
  if not nomFichierFavoris.exists():
    nomFichierFavoris.parent.mkdir(parents=True, exist_ok=True)

    if not nomFichierFavoris.exists():
      nomFichierFavoris.write_text("{}", encoding="utf-8")

  #Récupère le fichier de favoris et ajoute le favori à la liste
  with open(nomFichierFavoris, "r") as fichierFavoris:
    favoris = json.load(fichierFavoris)

    if favori in favoris:
      favoris.remove(favori)
    elif favori not in favoris:
      logger.info(f"La station {favori} n'est pas dans la liste des favoris")
      print(f"La station {favori} n'est pas dans la liste des favoris")

  #Écrit la liste mise à jour dans le fichier de favoris
  with open(nomFichierFavoris, "w") as fichierFavoris:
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
