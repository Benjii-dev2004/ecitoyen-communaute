# Revue proposée — étape 4 : quartiers et adhésion [B22.4]

Branche locale : `claude/etape-4-quartiers`, partie de l'étape 3 (`claude/etape-3-authentification`).
Aucune étape n'est encore fusionnée dans `main` ; aucun dépôt distant n'est configuré.

## Résultat

**Référentiel et recherche** (QRT-01, QRT-02) :
- `GET /regions` et `GET /communes`.
- `GET /quartiers` : recherche sans accents par nom du quartier ou de la commune, filtre par commune,
  pagination par curseur.

**Détection** (QRT-03, RG-QRT-01) : `GET /quartiers/locate` propose le quartier dont le polygone
contient la position, sinon le centre le plus proche à moins de 1,5 km, sinon la liste de la
commune (DEC-057, DEC-058). La position n'est jamais enregistrée.

**Page quartier et carte** (QRT-06, QRT-07) :
- `GET /quartiers/{slug}` : solde du coffre lu dans le registre, nombre de membres (jamais leurs
  noms, RG-QRT-06), équipe (animateurs et trésoriers, RG-ROL-05), état, gel, score de la saison
  s'il existe.
- `GET /quartiers/map` : limites simplifiées et palier de couleur, en cache 60 s.

**Adhésion** (QRT-04, RG-QRT-02) : `PUT /quartiers/{id}/membership` pour rejoindre ou changer de
quartier, une fois par saison. Un changement fait perdre le rôle local et la vérification. Chaque
adhésion et chaque changement sont inscrits au journal d'audit.

**Vérification de résidence** (QRT-08, RG-QRT-03) :
- `POST /membership/verify-gps` : dans le polygone, ou à moins de 1,5 km du centre sans polygone.
- `POST /membership/vouch` : deux parrainages de membres vérifiés du même quartier (DEC-060).
- La vérification par un modérateur passe par le back-office.

**Suivis** (QRT-05) : `POST` et `DELETE /quartiers/{id}/follow`. Les quartiers suivis figurent dans
`GET /me`.

**États** (RG-QRT-04, RG-QRT-05, QRT-10) :
- Actions du back-office « Ouvrir » (1 animateur et 2 trésoriers), « Geler » (motif public) et
  « Dégeler », inscrites à l'audit. L'état n'est plus modifiable à la main.
- Le refus d'un don vers un quartier en constitution (`QUARTIER_NOT_OPEN`) est prêt pour l'étape 6 ;
  l'application en explique déjà la raison (CA-QRT-03).

**`import_quartiers`** (B21, QRT-09) : CSV du porteur, tout ou rien, relançable, contrôle des
positions et des polygones (DEC-064). Depuis Windows : `.\scripts\dev.ps1 import-quartiers fichier.csv`.

**Application** :
- **P1 complété** : après le nom, « Où habitez-vous ? ». La position propose le quartier, « Rejoindre »,
  et la résidence est vérifiée dans la foulée. Sinon, recherche par nom.
- **Accueil** : « Mon quartier » en résumé (coffre, membres, rang), ou l'invitation à le choisir.
- **Carte** : Leaflet et OpenStreetMap, quartiers colorés selon leur score, pointillés en
  constitution, fiche rapide au toucher, « Me localiser ».
- **Page quartier** : coffre en grand, membres, rang, équipe, bandeau de gel, rejoindre, changer
  (avec avertissement), suivre.
- **Moi** : quartier et statut de vérification, « Vérifier ma résidence », « Parrainer un voisin »,
  « Changer de quartier », quartiers suivis.

## Comment tester

```powershell
.\scripts\dev.ps1 infra
.\scripts\dev.ps1 init
.\scripts\dev.ps1 seed
```

Puis `backend`, `worker` et `frontend` dans trois terminaux, et ouvrir <http://localhost:4200>.

1. **Carte** : les 20 quartiers de démonstration autour de Niamey, colorés selon leur score.
   Toucher un quartier, puis « Voir le quartier ».
2. **Page quartier** : le coffre, les membres, le rang et l'équipe. Sur un quartier en
   constitution, l'explication des dons fermés ; sur le quartier gelé, le bandeau.
3. **Nouveau compte** (mode démonstration) : après le nom, « Trouver mon quartier ». Le navigateur
   demande la position ; hors de Niamey, chercher un quartier par son nom, puis « Rejoindre ».
4. **Changement** : depuis une autre page quartier, « Habiter ici », confirmer, puis tenter un
   second changement : il est refusé avec la date du prochain changement possible.
5. **Moi** : statut de résidence, quartiers suivis.

Contrôles automatiques : `.\scripts\dev.ps1 test-backend`, `test-frontend`, `e2e`.

## Vérifications faites le 19 novembre 2026

| Contrôle | Résultat |
| --- | --- |
| Ruff, format, mypy strict, `makemigrations --check` | Sans erreur (`dev.ps1 test-backend`) |
| pytest | 114 réussis, couverture 98,3 % (dont 21 pour les quartiers et l'adhésion) |
| Tests unitaires de l'application | 18 réussis |
| Compilation de production | Sans avertissement ; JavaScript complet compressé : 293 Kio (limite 500), carte chargée seulement avec l'onglet Carte |
| Playwright (mobile) | 17 réussis, dont 6 pour cette étape : choix par position, second changement refusé, page quartier, suivi, carte, vérification et parrainage |
| Essai réel (données de démonstration) | Carte : 20 quartiers colorés sur le fond OpenStreetMap de Niamey, fiche rapide au toucher. Page « Cité Verte » : coffre de 129 857 FCFA, 13 membres dont 12 vérifiés, 5e au classement, équipe de 3 personnes avec fin de mandat. Import CSV contrôlé depuis Windows (`dev.ps1 import-quartiers … --dry-run`). |

Critères d'acceptation couverts par des tests automatiques (`backend/tests/test_quartiers.py`,
`frontend/e2e/quartiers.spec.ts`) :

- **CA-QRT-01** : une position dans le polygone de Lazaret propose Lazaret, même si le centre d'un
  autre quartier est proche.
- **CA-QRT-02** : un second changement dans la même saison est refusé, avec la date du prochain
  changement possible ; l'application affiche ce message.
- **CA-QRT-03** : un quartier en constitution refuse les dons (`QUARTIER_NOT_OPEN`, message
  expliquant les rôles manquants) ; la page du quartier le dit avant toute tentative.

Chaque nouvelle route a au moins un test « autorisé » et un test « interdit » (B20).

## Points ouverts

- La désignation des rôles (animateurs, trésoriers) et le verrouillage de la fiche « adhésion » du
  back-office arrivent à l'étape 13.
- Les points de parrainage (A8.9) seront attribués à l'étape 10.
- Production : droit de créer l'extension `unaccent`, et politique d'usage des tuiles
  OpenStreetMap (DEC-065).
