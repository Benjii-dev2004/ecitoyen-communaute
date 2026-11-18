# eCitoyen Niger — communauté

Notre quartier, notre affaire. Nouveau projet indépendant de l'application PHP/MySQL.
La [spécification v2.0](docs/SPEC.md) fait foi. L'étape 0 a été validée ; l'étape 1 est en cours
sur `codex/etape-1-socle`. Les fonctions métier arrivent selon B22, après validation de chaque étape.

## Préparer le poste

Python 3.13, uv 0.13.9, Node 24.22.3, npm 11, Docker Engine + Compose, GDAL/GEOS/PROJ et gettext.
Sous Windows, les processus tournent dans Ubuntu WSL ; le code reste dans ce dossier Windows.
Le poste actuel dispose des outils dans Ubuntu. Le script utilise son environnement Python
dans `~/.cache/ecitoyen/venv` pour éviter les lenteurs d'import sur `/mnt/c`.
Node est isolé dans `~/.local/share/ecitoyen-tools/node-v24.22.3-linux-x64/bin`.
Les commandes suivantes se lancent depuis la racine du nouveau projet dans PowerShell.

```powershell
.\scripts\dev.ps1 setup
.\scripts\dev.ps1 infra
.\scripts\dev.ps1 init
```

`setup` génère `.env` seulement s'il n'existe pas ; il ne montre aucun secret. `infra` crée des
volumes Docker dédiés. La première compilation de MinIO peut prendre plusieurs minutes.
PostgreSQL/PostGIS est exposé sur **5433**, Redis sur 6379, MinIO sur 9000/9001, tous sur 127.0.0.1.
Aucune base MySQL existante n'est modifiée. `init` applique les migrations et prépare un espace
de stockage privé pour les originaux et un espace public pour les futurs médias publiés.

Dans **quatre terminaux** séparés :

```powershell
.\scripts\dev.ps1 backend
.\scripts\dev.ps1 worker
.\scripts\dev.ps1 beat
.\scripts\dev.ps1 frontend
```

- Application : <http://localhost:4200>
- API et contrat local : <http://localhost:8000/api/v1/docs>
- Processus : <http://localhost:8000/api/v1/health/live>
- Services : <http://localhost:8000/api/v1/health/ready> (503 si base, Redis, stockage ou worker absent)
- MinIO : <http://localhost:9001> ; identifiants uniquement dans le `.env` local.

Arrêter les terminaux avec Ctrl+C. Pour arrêter l'infrastructure sans effacer les volumes :
`.\scripts\dev.ps1 stop-infra`.

Sous Linux, remplacer `.\scripts\dev.ps1 ACTION` par `bash scripts/dev.sh ACTION`.
Docker doit être accessible à l'utilisateur ; les dépendances géographiques sont fournies par le système.

## Vérifier et régénérer

```powershell
.\scripts\dev.ps1 test-backend
.\scripts\dev.ps1 contract
.\scripts\dev.ps1 test-frontend
.\scripts\dev.ps1 e2e
```

Avant le premier test Playwright, dans Ubuntu avec le Node du projet :
`cd frontend && npx playwright install --with-deps chromium`.
Le test démarre automatiquement l'application si aucun serveur n'écoute sur 4200.
Le client dans `frontend/src/app/api/` est généré par ng-openapi-gen ; ne pas le modifier à la main.
Le contrat source est `docs/openapi.json`, exporté depuis Django Ninja.

### Aperçu sur un téléphone du même Wi-Fi

Le serveur de développement tourne dans WSL et n'est joignable que depuis le PC. Pour un aperçu
sur téléphone, compiler puis servir la version compilée depuis Windows (Node pour Windows requis) :

```powershell
.\scripts\dev.ps1 test-frontend
node frontend\scripts\preview-lan.mjs
```

Le script affiche les adresses à ouvrir sur le téléphone (par exemple `http://192.168.1.x:4300`).
Si Windows demande l'autorisation du pare-feu pour Node, l'accepter pour le réseau utilisé.
Après une modification, recompiler puis recharger la page du téléphone.

Pour vérifier l'audit historique : `python scripts/migrate_legacy/verify_audit.py`.
Les données de démonstration (`uv run python manage.py seed_demo`) ne sont pas encore disponibles :
cette commande appartient à l'étape 2 et sera documentée après son implémentation.

## Ce que contient le socle

- Django 6.1, Ninja, Celery et Beat, PostgreSQL 17/PostGIS 3.5, Redis 7 et MinIO local.
- 17 modules métier préparés. Seul le compte utilisateur minimal est migré dès maintenant,
  car Django exige le modèle personnalisé dans sa première migration.
- Erreurs JSON homogènes, vérifications de santé et journaux à champs autorisés.
- Ionic 8 / Angular standalone : Accueil, Carte, Agir, Classement, Moi ; thème A11.1 et langue mémorisée.
- Catalogues Transloco fr/ha/dje. **Haoussa et zarma : textes français de repli**, traduction native à fournir et relire.

Les pages métiers sont des états de préparation, sans chiffres fictifs ni collecte d'argent.
Le back-office est uniquement activé en développement ; la double authentification arrive à l'étape 3.
Le socle n'est pas un déploiement de production. Voir [les décisions](docs/decisions.md)
et [la revue de l'étape](docs/revue-etape-1.md) pour les limites et résultats de vérification.
