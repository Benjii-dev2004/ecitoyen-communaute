# Application citoyenne

Consulter le README à la racine pour l'installation complète. Ionic 8 / Angular standalone,
navigation paresseuse, Transloco et client API généré. Les traductions ha/dje sont des catalogues
de repli français en attente de traduction et de relecture native (A20.8).

## Organisation (B3)

| Dossier | Contenu |
| --- | --- |
| `src/app/core/` | Langue mémorisée, chargement des traductions |
| `src/app/api/` | Client généré par `npm run api:generate` — ne jamais le modifier à la main |
| `src/app/shared/` | En-tête, sélecteurs de langue |
| `src/app/features/` | Un dossier par onglet, chargé à la demande |
| `src/styles/` | Jetons de la charte, base typographique, composants, barre d'onglets |
| `public/` | Logo, illustration, catalogues `i18n/*.json` |

Aucune phrase en dur : chaque texte est une clé de `public/i18n/fr.json`, recopiée dans `ha.json`
et `dje.json` (un test vérifie la parité des clés). Les animations sont uniquement en CSS/SVG et
respectent la préférence « réduire les animations ». Origine des éléments tiers :
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
