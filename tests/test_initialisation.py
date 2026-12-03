from velo.initialisation import init
from velo.initialisation import telechargerFichier
from pathlib import Path

def testInit():
  """
  Teste la fonction init() version fonctionnelle
  """
  # Appel de la fonction init()
  init()

  # Vérification que les fichiers ont été créés
  assert Path(".config/config.yaml").exists(), "Le fichier config.yaml n'a pas été créé."
  assert Path("dataVLille/station_information.json").exists(), "Le fichier station_information.json n'a pas été créé."
  assert Path("dataVLille/system_information.json").exists(), "Le fichier system_information.json n'a pas été créé."
  assert Path("dataVLille/vehicle_types.json").exists(), "Le fichier vehicle_types.json n'a pas été créé."

def testTelechargerFichiers():
  """
  Teste la fonction telechargerFichier() version fonctionnelle
  """
  # Appel de la fonction telechargerFichier()
  telechargerFichier(Path(".data"))

  # Vérification que les fichiers ont été téléchargés
  assert Path("dataVLille/station_information.json").exists(), "Le fichier station_information.json n'a pas été téléchargé."
  assert Path("dataVLille/system_information.json").exists(), "Le fichier system_information.json n'a pas été téléchargé."
  assert Path("dataVLille/vehicle_types.json").exists(), "Le fichier vehicle_types.json n'a pas été téléchargé."