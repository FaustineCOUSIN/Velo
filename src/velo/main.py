
import argparse

from velo.initialisation import init
from velo.favorites import ajouterFavori, supprimerFavori, listeFavori
from velo.loggingConfiguration import loggingConfiguration
import logging
from pathlib import Path

import yaml
import os


def main():
  """
  Fonction principale du programme
  """
  parser = argparse.ArgumentParser(description="Gestion des données de vélos VLille")

  parser.add_argument("--init", action="store_true", help="Initialise le projet et télécharge les fichiers nécessaires")
  parser.add_argument("--favoris", action="store_true", help="Affiche la liste des favoris")
  parser.add_argument("--ajouter", type=str, help="Ajout le favori à la liste des favoris")
  parser.add_argument("--supprimer", type=str, help="Supprime le favori à la liste des favoris")

  
  if parser.parse_args().init:
    init()

  if parser.parse_args().favoris:
    if parser.parse_args().ajouter:
      ajouterFavori(parser.parse_args().ajouter)
    elif parser.parse_args().supprimer:
      supprimerFavori(parser.parse_args().supprimer)
    else:
      listeFavori()


if __name__ == "__main__":
  loggingConfiguration()
  main()