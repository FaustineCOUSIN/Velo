
import argparse

from src.velo.initialisation import init


def main():
  """
  Fonction principale du programme
  """
  parser = argparse.ArgumentParser(description="Gestion des données de vélos VLille")

  parser.add_argument("--init", action="store_true", help="Initialise le projet et télécharge les fichiers nécessaires")
  
  if parser.parse_args().init:
    init()


if __name__ == "__main__":
  main()