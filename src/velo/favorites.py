import json
from pathlib import Path
import logging
import os


logger = logging.getLogger(__name__)

def listeFavori():
  """
  Affiche la liste des favoris
  """

  nomFichierFavoris = Path("dataUtilisateur") / "favoris.json"
  nomFichierFavoris = nomFichierFavoris
  if nomFichierFavoris.exists():
    with open(nomFichierFavoris, "r") as fichierFavoris:
      favoris = json.load(fichierFavoris)

      print("ID     Station     Vélos     Places")
      

def ajouterFavori(favori):
  """
  Ajoute un favori à la liste des favoris.

  Args:
    favori (str): Le favori à ajouter.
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

    if favori not in favoris and len(favoris) < 10:
      favoris.append(favori)
    elif favori in favoris:
      logger.info(f"La station {favori} est déjà dans la liste des favoris")
      print(f"La station {favori} est déjà dans la liste des favoris")
      
    elif len(favoris) >= 10:
      logger.info(f"Il y a trop de stations dans les favoris. Veuillez en retirer un.")
      print("Il y a trop de stations dans les favoris. Veuillez en retirer un")

  #Écrit la liste mise à jour dans le fichier de favoris
  with open(nomFichierFavoris, "w") as fichierFavoris:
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
