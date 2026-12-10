# Vélo — Suivi en temps réel des stations V'Lille (GBFS)

Outil en ligne de commande (CLI) développé en Python permettant de récupérer, valider et analyser les données ouvertes des réseaux de vélos en libre-service, configuré par défaut sur le réseau V'Lille.

---

## Prérequis

* **Python 3.11+**
* **[uv](https://docs.astral.sh/uv/)** (gestionnaire d'environnements et de paquets Python)

---

## Installation

1. Cloner le dépôt et se placer dans le dossier du projet :
   ```bash
   git clone <https://github.com/FaustineCOUSIN/Velo.git>
   cd Velo
   ```

2. Installer les dépendances et synchroniser l'environnement virtuel :
   ```bash
   uv sync
   ```

---

## Guide de démarrage rapide

### 1. Initialiser le projet et récupérer les données de référence
Avant toute consultation, initialisez la configuration et téléchargez les fichiers statiques du réseau (`system_information`, `station_information`, `vehicle_types`) :

```bash
uv run velo --init
```

Pour mettre à jour manuellement ces données de référence par la suite :
```bash
uv run velo refresh
```

### 2. Consulter les alertes du réseau en temps réel
Affiche les stations **hors service**, **vides ou presque**, et **pleines ou presque** :

```bash
uv run velo alerts
```

Il est possible de personnaliser les seuils d'alerte directement en ligne de commande (prioritaires sur `config.yaml`) :
```bash
# Exemple : alerter dès qu'il reste 5 vélos ou moins, ou 3 places libres ou moins
uv run velo alerts --low-bikes 5 --low-docks 3
```

### 3. Consulter, ajouter ou supprimer des favoris

Affiche les stations ajoutées en favoris,

```bash
uv run velo favoris
```

Ajoute une stations en favoris,

```bash
uv run velo favoris ajouter "nom de la station"
```

Supprime une stations en favoris,

```bash
uv run velo favoris supprimer "nom de la station"
```

---

## Configuration

Le comportement de l'outil est paramétrable via le fichier `.config/config.yaml` (un fichier alternatif peut être spécifié avec l'option globale `--config <chemin>`).

Exemple de structure :
```yaml
network:
  name: "V'Lille"
  gbfs_url: "https://media.ilevia.fr/opendata/gbfs.json"

data:
  folder: "data"

refresh:
  max_age_days: 7

alerts:
  low_bikes: 2
  low_docks: 2

logging:
  level: "WARNING"
```

---

## Architecture du projet

```text
src/velo/
├── main.py                  # Point d'entrée principal et routage des commandes
├── cli.py                   # Définition du parseur d'arguments (argparse) et validation CLI
├── gbfs.py                  # Découverte, validation des schémas et sauvegarde atomique des flux GBFS
├── alerts.py                # Logique métier de filtrage des stations et résolution des seuils
├── display.py               # Formatage et affichage coloré dans le terminal (Rich)
├── initialisation.py        # Initialisation de l'arborescence et de la configuration
├── favorites.py             # Gestion de la persistance des stations favorites
└── loggingConfiguration.py  # Configuration des logs de l'application
```

---

## Aide complète

Pour afficher l'ensemble des options disponibles :
```bash
uv run velo --help
uv run velo alerts --help
```
