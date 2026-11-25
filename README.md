# eCitoyen Niger — communauté

Notre quartier, notre affaire. Nouveau projet indépendant de l'application PHP/MySQL.
La [spécification v2.0](docs/SPEC.md) fait foi. Étapes 0 à 4 livrées ; l'étape 5 (registre) est
sur `claude/etape-5-registre`. Les fonctions métier arrivent selon B22, après validation de chaque
étape.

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
Les appels `/api/` sont relayés vers Django (`backend` et `worker` lancés) : la connexion par code
fonctionne aussi depuis le téléphone, en mode démonstration.
Après une modification, recompiler puis recharger la page du téléphone.

Pour vérifier l'audit historique : `python scripts/migrate_legacy/verify_audit.py`.

## Se connecter à l'application

La connexion se fait par numéro de téléphone et code reçu par SMS (P1). En développement, les SMS
sont **simulés** : rien n'est envoyé. Le code est préparé par le **worker**, qui doit donc tourner
(`.\scripts\dev.ps1 worker`). Sur l'écran du code, l'encadré « Mode démonstration » propose
« Utiliser le code reçu » : il lit les derniers SMS simulés (route `/api/v1/dev/sms-outbox`, active
seulement si `DEBUG` est vrai). Les numéros de démonstration fonctionnent aussi, à saisir **avec
l'indicatif** (par exemple `+227 00 00 00 03`) : sans lui, « 00 » est lu comme un préfixe international.

Au premier lancement, l'application montre une page d'accueil avec le choix de la langue, puis
trois écrans de présentation. Pour les revoir sans compte connecté : <http://localhost:4200/welcome>.

## Faire un don simulé

Les paiements sont **simulés** en développement (`PAYMENT_PROVIDER=mock`) : aucune somme n'est
débitée. Il faut `backend`, `worker` et `beat` lancés. Sur la page d'un quartier ouvert, « Donner au
coffre » ouvre le parcours P2 : montant, opérateur et numéro, options et récapitulatif, puis
« Payer ». Après `PAYMENT_MOCK_DELAY_SECONDS` secondes (5 par défaut), le worker envoie la
notification signée du simulateur ; le serveur vérifie le statut auprès du simulateur, inscrit le
don au registre et envoie le reçu par SMS simulé. Pour essayer les autres cas :

- un total débité qui se termine par **13** échoue ;
- un total débité qui se termine par **99** ne reçoit jamais de réponse : le don passe « expiré »
  au bout de 30 minutes (tâche `check_pending_donations`).

Le coffre et son registre public sont sur `/q/<quartier>/coffre`, les totaux et les empreintes
quotidiennes sur `/transparence`, le reçu sur `/recu/<référence>`. Le remboursement est une action
du back-office (administrateurs seulement, motif obligatoire) ; la réconciliation tourne chaque
nuit et ses rapports y sont consultables.

## Projets et photos

Un animateur crée un projet depuis la page de son quartier (« Nouveau projet ») ou l'onglet Agir :
titre, catégorie, description, dates et budget ligne par ligne ; l'objectif est la somme des lignes.
Le brouillon est soumis : au-delà de 100 000 FCFA il passe « en vote » (les votes arrivent à
l'étape 11), sinon « en collecte ». Un trésorier demande une allocation du coffre, un second
trésorier la valide avec le code reçu par SMS. Le projet se termine avec au moins deux photos
« après » ; le reste des fonds retourne alors au coffre, comme lors d'une annulation.

Les photos partent directement vers l'espace privé MinIO, puis le **worker** les vérifie : type
réel, métadonnées retirées, version WebP et miniature publiées. Une photo déjà utilisée sur la
plateforme (même réduite ou réenregistrée) est refusée. Le worker doit donc tourner pour qu'une
photo passe « prête ». Les tests utilisent un stockage en mémoire (`MEDIA_STORAGE=memory`).

## Organiser une séance

Un animateur propose une séance depuis l'onglet Agir ou la page de son quartier : type, date, durée,
point sur la carte. Le jour J (de 30 minutes avant à 1 heure après), il affiche le **QR de présence**,
renouvelé toutes les 30 secondes. Chaque participant le scanne (Agir, « Pointer ma présence ») ou
saisit le code, sur place : la position doit être à moins de 300 m.

Pour clôturer, il faut 5 présences, 2 photos « avant » et 2 photos « après » reçues pendant la séance.
La séance part alors en revue chez un évaluateur d'un autre quartier de la commune (membre vérifié
depuis 30 jours). Les cas litigieux (pas de revue sous 72 h, avis contradictoires, photos en retard)
se tranchent au back-office : **Séances**, filtre « à modérer », action « Trancher la modération ».

Sans réseau, la présence et les photos attendent sur le téléphone et partent au retour de la
connexion. L'ouverture de l'application sans réseau passe par le service worker, actif uniquement
dans la version de production (`npm run build`). La caméra exige HTTPS ou `localhost` : sur un
téléphone en Wi-Fi local, utilisez la saisie du code. `backend`, `worker` et `beat` doivent tourner.

## Signaler un problème

Agir, « Signaler un problème » : une photo (obligatoire), la catégorie, la position (proposée
automatiquement, ajustable sur la carte) et, si on veut, quelques mots. Le signalement devient
public quand le worker a vérifié sa photo. Les voisins le confirment sur place (« Moi aussi », à
moins de 500 m) : à 3 confirmations, il est « confirmé ». Un animateur du quartier le résout avec
une photo « après », ou le confie à une séance : il sera résolu si la séance est validée.

La carte et la page `/signalements` les montrent par état et par catégorie. Au back-office,
**Signalements** : actions « Rejeter le signalement » (abus, personne visible, hors sujet) et
« Marquer comme doublon ». Trois rejets pour abus bloquent l'auteur 30 jours. Sans réseau, le
signalement, sa photo et les confirmations attendent sur le téléphone. `backend` et `worker`
doivent tourner.

## Importer les quartiers réels

Le fichier CSV du porteur du projet (B21) contient, par ligne : région, commune, quartier, latitude
du centre, longitude du centre et, si on l'a, le polygone GeoJSON des limites. Séparateur « , » ou
« ; », virgule décimale acceptée. Contrôler d'abord, puis importer :

```powershell
.\scripts\dev.ps1 import-quartiers C:\chemin\quartiers.csv --dry-run
```
```powershell
.\scripts\dev.ps1 import-quartiers C:\chemin\quartiers.csv
```

L'import est tout ou rien : à la moindre erreur (position hors du Niger, polygone invalide…),
chaque ligne fautive est signalée et rien n'est enregistré. Il est relançable : un quartier déjà
présent est mis à jour. Les quartiers importés sont « en constitution » ; ils s'ouvrent depuis le
back-office (action « Ouvrir ») quand ils ont un animateur et deux trésoriers.

## Contrôler le registre

Chaque nuit à 00 h 05 (heure de Niamey), le worker et Beat recalculent toute la chaîne du registre
et publient l'empreinte de la veille. En cas d'anomalie, rien n'est publié et les administrateurs
sont alertés (journal d'audit et notification). Le même contrôle se lance à la demande :

```powershell
.\scripts\dev.ps1 verify-ledger
```

## Données de démonstration et back-office

Après `init` (qui applique les migrations), charger le jeu de démonstration puis créer un compte
d'administration local :

```powershell
.\scripts\dev.ps1 seed
.\scripts\dev.ps1 admin
```

`seed` crée 20 quartiers fictifs autour de Niamey, 200 habitants fictifs (numéros en +227 00, non
attribués), des rôles, des dons simulés passés par le registre, des projets, des dépenses à tous
les statuts, des séances, des signalements, des votes et deux saisons classées. La commande refuse
de s'exécuter si `DEBUG` est faux et ne recrée rien si les données sont déjà là. Le registre étant
en ajout seul, recharger la démonstration demande une base vide (supprimer le volume PostgreSQL de
développement, puis `infra`, `init` et `seed`).

`admin` demande un numéro au format international et un mot de passe, puis associe une
application d'authentification (Aegis, Google Authenticator…) : saisir dans l'application la clé
affichée, puis le code à 6 chiffres qu'elle produit. La clé n'apparaît qu'une fois, dans ce terminal.
Le back-office est ensuite sur <http://localhost:8000/admin/> pendant que `backend` tourne. On s'y
connecte avec le numéro, le mot de passe **et** le code de l'application, y compris en
développement. Pour changer de téléphone : `.\scripts\dev.ps1 totp`.
Registre, dons, dépenses, votes, journal d'audit et scores y sont consultables, jamais modifiables.

Sous Windows, si la base ne répond plus (« Connection refused » sur le port 5433) après une mise en
veille, relancer `.\scripts\dev.ps1 infra` : Ubuntu WSL s'arrête quand il est inactif et Docker
doit republier les ports.

## Ce que contient le socle

- Django 6.1, Ninja, Celery et Beat, PostgreSQL 17/PostGIS 3.5, Redis 7 et MinIO local.
- 17 modules métier et toutes les entités MVP du § B4 (étape 2) ; registre et journal d'audit
  protégés par des déclencheurs SQL (ajout seul, transactions équilibrées), vue des soldes,
  comptes système, paramètres, badges, Niamey et ses communes, tâches planifiées (désactivées
  jusqu'à leur étape).
- Erreurs JSON homogènes, vérifications de santé et journaux à champs autorisés.
- Authentification (étape 3) : code par SMS simulé, sessions avec rotation, jetons d'action,
  profil, double authentification du staff au back-office, journal d'audit chaîné.
- Quartiers et adhésion (étape 4) : recherche, détection par position, page quartier, carte
  Leaflet, adhésion et changement (une fois par saison), vérification par position ou
  parrainage, suivis, ouverture et gel, `import_quartiers`.
- Registre (étape 5) : contrôle d'intégrité complet, empreinte quotidienne publiée, alerte des
  administrateurs, écritures simultanées testées, commande `verify_ledger`.
- Dons et transparence (étape 6) : couche de paiement et simulateur, dons vérifiés auprès de
  l'agrégateur, expiration, reçus SMS et en ligne, remboursement, réconciliation ; parcours P2,
  pages Coffre, Transparence, Reçu et « Mes dons ».
- Médias et projets (étape 7) : envoi direct au stockage, traitement des images, refus d'une
  photo déjà utilisée ; projets avec budget, soumission, allocations validées par deux trésoriers,
  clôture et annulation avec retour du reliquat au coffre ; page projet et formulaire.
- Séances (étape 8) : création, inscription, QR rotatif, présence GPS en ligne et hors ligne,
  photos, clôture, revue croisée, modération et rappels ; service worker et file hors ligne.
- Ionic 8 / Angular standalone : premier lancement (P1), Accueil, Carte, Agir, Classement, Moi ;
  thème A11.1 et langue mémorisée.
- Catalogues Transloco fr/ha/dje. **Haoussa et zarma : textes français de repli**, traduction native à fournir et relire.

Les autres actions (signalements, dépenses, votes) sont annoncées sans être encore actives.
Le back-office exige la double authentification ; `ADMIN_ENABLED=false` le retire.
Le socle n'est pas un déploiement de production. Voir [les décisions](docs/decisions.md)
et [la revue de l'étape 5](docs/revue-etape-5.md) pour les limites et résultats de vérification.
