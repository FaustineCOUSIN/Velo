import json
import logging
from pathlib import Path

import requests
import yaml

logger = logging.getLogger(__name__)

def donneesTempsReel():
  """
  Nous récupérons les données en temps réel des stations de vélos
  """
  nomFichierConfig = Path(".config") / "config.yaml"
  with open(nomFichierConfig, 'r') as fichierConfig:
    #Nous récupérons le gbfs et nous recherchons le lien avec les données en temps réel
    informationConfig = yaml.safe_load(fichierConfig)
    response = requests.get(informationConfig["network"]["gbfs_url"])
    
    #Nous verrifions que nous obtenons bien le contenu du site
    if response.status_code == 200:
      #Nous rendons le contenu lisible (transformation en dictionnaire)
      gbfs = response.content.decode("utf-8")
      gbfs = json.loads(gbfs)
      gbfsFeeds = gbfs.get("data").get("en").get("feeds") #Nous récupérons le tableau avec les liens vers le fichier que nous souhaitons télécharger
      
      #Nous recherchons les fichiers qui nous intérresse
      for i in gbfsFeeds:
        #Si le nom du lien est dans la liste des fichiers que nous souhaitons télécharger, Alors nous le téléchargeons
        if i.get("name") == "station_status":
          response = requests.get(i.get("url"))
          if response.status_code == 200:
            contenu = response.content
            return contenu
          else:
            logger.error(f"Impossible de récupérer les données du fichier {i.get('name')}.")
    else:
      logger.error("Impossible de récupérer le fichier de configuration.")


def donneesStations():
  """
  Nous récupérons les données des stations de vélos
  """
  nomFichierStationInformation = Path("dataVLille") / "station_information.json"
  with open(nomFichierStationInformation, 'r') as fichierStationInformation:
    data = json.load(fichierStationInformation)
    return data