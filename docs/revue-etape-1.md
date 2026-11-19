# Revue proposée — étape 1 : socle [B22.1]

Branche locale : `codex/etape-1-socle`. Ce fichier prépare la description de la PR ; aucun dépôt
distant n'est configuré.

## Résultat

**Serveur** (commité par Codex) : Django 6.1, Django Ninja et OpenAPI, Celery et Beat,
PostgreSQL 17/PostGIS 3.5, Redis 7, MinIO local, 17 applications métier vides, modèle `User`
minimal dès la première migration, erreurs JSON homogènes, journaux à champs autorisés, santé
`/health/live` et `/health/ready`, configuration publique `/config/public` (B10).

**Application citoyenne** (Ionic 8, Angular standalone, signals) :

- Barre d'onglets A11.3 (Accueil · Carte · Agir · Classement · Moi), chaque onglet chargé à la
  demande ; bouton central « Agir » surélevé.
- Thème A11.1 décliné en jetons (`src/styles/_tokens.scss`), contrastes AA (DEC-017), Inter,
  chiffres tabulaires, zones tactiles de 44 px.
- Cinq écrans de préparation honnêtes (DEC-014) : aucun quartier, solde, don ni score fictif.
  L'accueil explique le coffre, les séances, la transparence et l'équité du classement ; Agir
  montre les futures actions verrouillées et les 3 gestes du don ; Classement montre les cinq
  indicateurs sans pondération chiffrée (paramétrable) ; Moi permet de choisir la langue.
- Langue proposée dès le premier écran (sélecteur dans l'en-tête) et mémorisée ; catalogues
  Transloco fr/ha/dje (ha/dje en repli français, DEC-011).
- Animations légères en CSS et SVG uniquement, coupées par « réduire les animations » (DEC-016),
  jouées une seule fois par onglet (DEC-026).
- Confort d'usage : en-tête en verre dépoli au défilement, retour en haut en touchant l'onglet
  ouvert, retour tactile, confirmation du choix de langue, carrousel de l'artisanat, liste compacte
  des actions à venir (DEC-025 à DEC-030).
- Logo officiel vectorisé dans l'en-tête et écran de chargement animé (bonhomme qui saute et salue,
  DEC-020, DEC-021).
- Illustration de l'accueil : fleuve Niger, pont Kennedy, girafes de Kouré, maison haoussa, habitants
  qui nettoient, artisans ; section « Fait au Niger » avec six objets d'artisanat (DEC-022, DEC-023).
- Client API généré par ng-openapi-gen depuis `docs/openapi.json`.

**Intégration continue** : `.github/workflows/ci.yml` (Ruff, mypy, pytest + PostGIS, pip-audit,
contrat OpenAPI, client généré, tests unitaires, build, budget JavaScript, Playwright, npm audit).

## Comment tester

```powershell
.\scripts\dev.ps1 infra
.\scripts\dev.ps1 init
.\scripts\dev.ps1 test-backend
.\scripts\dev.ps1 test-frontend
.\scripts\dev.ps1 e2e
.\scripts\dev.ps1 frontend
```

Puis ouvrir <http://localhost:4200> sur un téléphone ou en mode mobile du navigateur (360 px de
large) : parcourir les cinq onglets, changer la langue dans « Moi », recharger.

## Vérifications faites le 18 novembre 2026

| Contrôle | Résultat |
| --- | --- |
| Ruff, format, mypy, `makemigrations --check`, pytest | 22 tests réussis, couverture 99,7 % |
| Contrat OpenAPI et client généré | Régénérés, alignés sur `/config/public` |
| Tests unitaires de l'application (Vitest) | 12 réussis : parité des clés fr/ha/dje, typographie, écran de chargement, langue et sa confirmation, contrat |
| Compilation de production | Sans avertissement de budget |
| Budget B14 | JavaScript complet compressé 211 Kio (limite 500) ; chargement initial ≈ 173 Ko transférés ; `index.html` avec l'écran de chargement ≈ 9 Ko compressés ; illustration 5 Ko |
| Playwright (Pixel 5) | 5 réussis : écran de chargement, navigation, langue mémorisée et confirmée, retour en haut par l'onglet, aucun défilement horizontal à 360 px |
| Rendu visuel | Contrôlé à 375 px et 1 280 px de large |

## Points ouverts

- Taille minimale de police ENF-11 pour les libellés courts : voir `docs/decisions.md`.
- Valider la représentation des monuments et de l'artisanat dans l'illustration.
- Traductions haoussa et zarma à produire et relire (A20.8).
- GDAL 3.8.4 sous Ubuntu : avertissement `gis.W001`, à mettre à jour avant l'étape 4.
- Alerte npm picomatch (outils de compilation uniquement), sans correctif publié.
- CI jamais exécutée sur GitHub tant qu'aucun dépôt distant n'est raccordé.
- Points de spécification SPEC-01 à SPEC-06 à arbitrer avant les modules concernés.
