import json
import logging
from pathlib import Path

import requests
import yaml

logger = logging.getLogger(__name__)


def init():
  '''
  Fonction d'initialisation du projet
  Elle crée le fichier config.yaml
  Et demande le téléchargement des fichiers qui changent rarement : "station_information", "system_information", "vehicle_types"
  '''
  try:
    nomFichierConfig = Path(".config") / "config.yaml"

    #Informations pour le fichier config.yaml
    informationParDefaut = {
      "network" : {
        "name" : "V’ Lille",
        "gbfs_url" : "https://media.ilevia.fr/opendata/gbfs.json"
      },
      "data" : {
        "folder" : "dataVLille"
      },
      "refresh" : {
        "max_age_days" : 7 # au -delà : avertissement
      },
      "collect" : {
        "interval_seconds" : 120 # minimum 60
      },
      "alerts" : {
        "low_bikes" : 2, # 2 vélos ou moins : presque vide
        "low_docks" : 2, # 2 places ou moins : presque pleine
      },
      "dashboard" : {
        "refresh_seconds" : 60, # minimum 60
      },
      "logging" : {
        "level" : "INFO"
      }
    }

    #Nous créons le fichier et y ajoute les données
    nomFichierConfig.parent.mkdir(parents=True, exist_ok=True)
    with open(nomFichierConfig, 'w') as fichierConfig:
      yaml.dump(informationParDefaut, fichierConfig)
    
    #Nous ouvrons le fichier que nous vennons de créer et on récupère ses données
    with open(nomFichierConfig, 'r') as fichierConfig:
      informationConfig = yaml.safe_load(fichierConfig)
    
    #Nous récupérons le dossier de destination des fichiers que nous allons télécharger
    dossierData = Path(informationConfig["data"]["folder"])
    dossierData.mkdir(parents=True, exist_ok=True)

    #Nous téléchargeons les fichiers "station_information", "system_information", "vehicle_types"
    telechargerFichier(dossierData)
  
  except FileNotFoundError as e:
    logger.info(f'Le chemin du fichier {e.filename} est introuvable')

  except PermissionError:
    logger.error("Permissions insuffisantes pour accéder aux fichiers.")

  except OSError as e:
    logger.info(f"Le chemin du fichier {e.filename} est introuvable.")

  except yaml.YAMLError as e:
    logger.error(f"Erreur lors de la lecture ou écriture du fichier YAML : {e}")


def telechargerFichier(destinatation):
  '''
  Télécharge les fichiers qui changent rarement : "station_information", "system_information", "vehicle_types"

  Args:
    destination : dossier de destination des fichiers que nous téléchargeons
  '''
  try:
    fichierATelecharger = ["station_information", "system_information", "vehicle_types"]
    nomFichierConfig = Path(".config") / "config.yaml"

    #Nous ouvrons le fichier de config pour récupérer le lien de l'api du v'lille
    with open(nomFichierConfig, 'r') as fichierConfig:
      informationConfig = yaml.safe_load(fichierConfig)
      response = requests.get(informationConfig["network"]["gbfs_url"])

      #Nous verrifions que nous obtenons bien le contenu du site
      if response.status_code == 200:
        #Nous rendons le contenu lisible (transformation en dictionnaire)
        gbfs = response.content.decode("utf-8")
        gbfs = json.loads(gbfs)
        gbfsFeeds = gbfs.get("data").get("en").get("feeds") #Nous récupérons le tableau avec les liens vers les fichiers que nous souhaitons télécharger

        #Nous recherchons les fichiers qui nous intérresse
        for i in gbfsFeeds:
          #Si le nom du lien est dans la liste des fichiers que nous souhaitons télécharger, Alors nous le téléchargeons
          if i.get("name") in fichierATelecharger:
            response = requests.get(i.get("url"))
            if response.status_code == 200:
              contenu = response.content

              #Nous enregistrons le fichier dans le dossier de destination
              nomFichier = destinatation / f"{i.get('name')}.json"
              nomFichier.write_bytes(contenu)
            else:
              logger.error(f"Impossible de récupérer les données du fichier {i.get('name')}.")
      else:
        logger.error("Impossible de récupérer le fichier de configuration.")
  
  except FileNotFoundError as e:
    logger.info(f'Le chemin du fichier {e.filename} est introuvable')

  except PermissionError:
    logger.error("Permissions insuffisantes pour accéder aux fichiers.")

  except OSError as e:
    logger.info(f"Le chemin du fichier {e.filename} est introuvable.")

  except yaml.YAMLError as e:
    logger.error(f"Erreur lors de la lecture ou écriture du fichier YAML : {e}")
  
  except json.JSONDecodeError:
    logger.error("Une erreur pour le fichier gbfs a été détecté")
  
  except requests.exceptions.ConnectionError:
    logger.error("Une erreur de connexion a été détecté")

if __name__ == "__main__":
  init()
