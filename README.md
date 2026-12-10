# Velo

Depuis la racine du dépôt, avec uv et Python 3.14 :

```powershell
uv sync
uv run velo status
uv run velo dashboard --refresh 60
```

`status` affiche un relevé du réseau. `dashboard` l'actualise toutes les
60 secondes par défaut et affiche aussi les favoris et les alertes.
Appuyez sur Ctrl+C pour quitter. En cas d'échec de l'actualisation,
le dernier relevé disponible reste affiché.

La configuration se trouve dans `.config/config.yaml`. Pour remplacer un
réglage le temps d'une exécution, consultez `uv run velo dashboard --help` ou
`uv run velo status --help`. `uv run velo refresh` met à jour les fichiers
de référence lorsque leur ancienneté est signalée.
