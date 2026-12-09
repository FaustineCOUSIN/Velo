import logging
from pathlib import Path

import yaml


def loggingConfiguration():
  '''
  Fonction de configuration du logging
  On récupère le niveau de logging dans le fichier config.yaml et on configure le logging
  '''
  nomFichierConfig = Path(".config") / "config.yaml"

  with open(nomFichierConfig, 'r') as fichierConfig:
    informationConfig = yaml.safe_load(fichierConfig)

    logging.basicConfig(
      filename="app.log",

      level=informationConfig.get("logging").get("level"),
      format="%(asctime)s [%(levelname)s] %(message)s",
      datefmt="%Y-%m-%d %H:%M:%S",
    )
