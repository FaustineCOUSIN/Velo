import json
from logging import INFO
from pathlib import Path
import yaml
import requests

def init():
  nomFichierConfig = Path(".config") / "config.yaml"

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
      "level" : INFO
    }
  }

  nomFichierConfig.parent.mkdir(parents=True, exist_ok=True)
  with open(nomFichierConfig, 'w') as fichierConfig:
    yaml.dump(informationParDefaut, fichierConfig)
  
  with open(nomFichierConfig, 'r') as fichierConfig:
    informationConfig = yaml.safe_load(fichierConfig)
  
  dossierData = Path(informationConfig["data"]["folder"])
  dossierData.mkdir(parents=True, exist_ok=True)

  telechargerFichier(dossierData)

  # telechargerFichier(informationConfig["network"]["gbfs_url"], Path(dossierData) / )

def telechargerFichier(destinatation):
  fichierATelecharger = ["station_information", "system_information", "vehicle_types"]
  nomFichierConfig = Path(".config") / "config.yaml"

  with open(nomFichierConfig, 'r') as fichierConfig:
    informationConfig = yaml.safe_load(fichierConfig)
    response = requests.get(informationConfig["network"]["gbfs_url"])
    if response.status_code == 200:
      gbfs = response.content.decode("utf-8")
      gbfs = json.loads(gbfs)
      gbfsFeeds = gbfs.get("data").get("en").get("feeds")

      for i in gbfsFeeds:
        if i.get("name") in fichierATelecharger:
          response = requests.get(i.get("url"))
          if response.status_code == 200:
            contenu = response.content

            nomFichier = destinatation / f"{i.get('name')}.json"
            nomFichier.write_bytes(contenu)

init()