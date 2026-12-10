
import argparse

from velo.favorites import ajouterFavori
from velo.initialisation import init
from velo.loggingConfiguration import loggingConfiguration


def main(argv: list[str] | None = None):
  """
  Fonction principale du programme
  """
  parser = argparse.ArgumentParser(description="Gestion des données de vélos VLille")

  parser.add_argument("--init", action="store_true", help="Initialise le projet et télécharge les fichiers nécessaires")
  parser.add_argument("--favoris", action="store_true", help="Affiche la liste des favoris")
  parser.add_argument("--ajouter", type=str, help="Ajout le favori à la liste des favoris")

  args = parser.parse_args(argv)
  if args.init:
    init()

  if args.favoris and args.ajouter:
    ajouterFavori(args.ajouter)


if __name__ == "__main__":
  loggingConfiguration()
  main()