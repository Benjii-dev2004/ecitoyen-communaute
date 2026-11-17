# Revue proposée — étape 0 [B18, B22]

## Résultat

Nouveau dépôt indépendant initialisé avec la spécification originale et ses règles. L’existant PHP a été examiné et sa base réelle consultée en lecture seule. La structure des 12 tables, leurs 105 colonnes et les volumes (111 lignes) sont relevés ; une disposition est définie pour chaque colonne.

Les principales difficultés de reprise sont explicites : 15 soumissions sans auteur inscrit, 11 sans GPS, 11 sans pièce jointe, 2 téléphones au format invalide et un budget de projet non détaillé. Aucun don ou fonds historique n’est inventé.

## Validation effectuée

- Exécution réelle du relevé de structure et d’agrégats sous transaction en lecture seule.
- Vérification automatique des 12 tables / 105 colonnes dans le mapping.
- Contrôle de syntaxe de l’outil PHP et du vérificateur Python.
- Vérification de la copie exacte de la spécification et de la présence des règles B23.
- Vérification des fichiers destinés au commit : aucun secret, donnée individuelle ou document téléversé.

## Comment relire

1. Lire `docs/audit-existant.md` pour les faits observés et leurs limites.
2. Lire `docs/migration-mapping.md` pour la disposition de chaque colonne.
3. Arbitrer MIG-01 à MIG-06 dans `docs/decisions.md` et confirmer la préparation de l’étape 1.
4. Définir le dépôt distant pour créer la PR hébergée demandée par B22.

## Limites

Pas de socle applicatif, pas de test fonctionnel web, pas de PostgreSQL créé ni de migration exécutée. Les contrôles des fichiers sur disque et la vérification complète d’import appartiennent à la suite. Les règles financières et les autres ambiguïtés listées dans `docs/decisions.md` restent à clarifier avant leurs modules.

Branche locale : `codex/etape-0-audit`. Ce fichier prépare la description de revue ; il ne constitue pas une PR publiée.
