# Audit de l’existant — SPEC B18 / étape 0

Date du document : 17 novembre 2026. État : audit réalisé, propositions de reprise à valider.

## Périmètre et preuves

Application source : `C:/wamp64/www/ecitoyen-niger - Copie`. Le travail en cours et ses fichiers non suivis ont été lus sans modification. Le dépôt communautaire est indépendant, dans `C:/wamp64/www/ecitoyen-communaute`.

La connexion MySQL a réussi en lecture seule hors du périmètre réseau restreint de la session. Les anciens échecs de connexion ne permettent donc pas de conclure à une base arrêtée. Aucun service Windows n’a été démarré et aucune donnée métier n’a été modifiée.

- Export réel de structure, sans données : `docs/legacy/mysql-schema.sql` (SHOW CREATE TABLE).
- Colonnes, clés étrangères, volumes et agrégats : `docs/legacy/mysql-audit.json`.
- Outil de reproduction : `scripts/migrate_legacy/audit_mysql.php` ; connexion et transaction en lecture seule, terminée par rollback.
- Les exports n’incluent aucun nom d’utilisateur, numéro de téléphone, hash de mot de passe, contenu de dossier ou fichier personnel. Le fichier de configuration source est lu uniquement en mémoire, jamais copié.
- Serveur observé : MySQL 8.4.7. L’heure UTC exacte de l’extraction est dans le rapport JSON.

## Inventaire réel

| Table | Lignes | Colonnes |
| --- | ---: | ---: |
| categories | 21 | 8 |
| commentaires | 5 | 7 |
| doleances | 15 | 3 |
| historique_statuts | 17 | 7 |
| notifications | 0 | 7 |
| pieces_jointes | 9 | 7 |
| projets | 1 | 8 |
| services | 5 | 7 |
| soumissions | 16 | 22 |
| soutiens | 6 | 4 |
| users | 12 | 13 |
| verifications_kyc | 4 | 12 |
| Total | 111 | 105 |

Ces nombres sont un instantané, à recalculer avant migration. La copie du schéma livré avec l’ancien code n’est pas utilisée comme substitut à l’export réel.

## Fonctionnalités et réutilisation

| Existant | Observation | Traitement pour la nouvelle application |
| --- | --- | --- |
| PHP MVC / PDO / MySQL | Application de doléances et projets, routes dans public/index.php | Conserver comme référence et archive ; aucun transfert du framework PHP dans le nouveau backend. |
| Comptes email / mot de passe | Rôles porteur_projet, agent, responsable, admin | Reprise des données qualifiées vers User ; nouvelle authentification téléphone + OTP ; aucun rôle staff déduit. |
| Doléances anonymes | Nom et contact, compte facultatif | Incompatibilité avec Report.author obligatoire ; arbitrage avant import actif. |
| Projets avec KYC | Budget estimé global, circuit administratif | Qualifier budget, auteur, territoire et reprise ; ne pas confondre budget estimé et collecte. |
| Soutiens et commentaires | Participation sociale | Aucun don ni vote secret ; pas de module Comment MVP dans B4. |
| Carte et statistiques | Déjà présentes dans la copie actuelle | Parcours et logique générale utiles ; nouveau frontend Ionic/Angular et requêtes PostGIS. |
| Historique administratif | Statuts et auteurs d’actions | Conservation privée, rapport de correspondance ; ne pas inventer une validation communautaire. |
| Pièces et KYC | Photos publiques et pièces d’identité locales | Contrôler les fichiers à l’import ; originaux privés ; aucun KYC transformé en résidence vérifiée. |
| Dons, coffres, séances, votes, classement | Absents de la base et du code audités | Nouveaux domaines suivant B22 ; aucune donnée financière à migrer depuis cette source. |

## Qualité des données observée

- 15 / 16 soumissions sans `id_user` : le modèle cible ne permet pas de les attribuer automatiquement.
- 11 / 16 sans paire latitude/longitude ; aucun dépassement des bornes parmi les coordonnées renseignées.
- 11 / 16 sans pièce jointe ; le type, le contenu et la présence sur disque des 9 fichiers n’ont pas été vérifiés.
- Aucun libellé de commune ou quartier vide ; cela ne prouve ni l’existence du quartier ni la validité de ses limites.
- Aucun titre > 140 caractères, aucune description de doléance > 280 caractères, aucun nom complet recomposé > 120 dans les contrôles effectués. Une concaténation titre + description reste à vérifier si elle est retenue.
- Téléphones : 10 formats plausibles et 2 invalides au précontrôle syntaxique ; aucune collision parmi les formats plausibles après normalisation simple. Pas encore de validation `phonenumbers`, ni de preuve de propriété OTP.
- Le projet possède un budget positif sans partie fractionnaire, mais aucun détail de lignes de budget dans le schéma historique.
- Aucun orphelin sur les quatre relations contrôlées : soumissions→users, doleances→soumissions, projets→soumissions, pieces_jointes→soumissions. Le rapport recense toutes les FK ; il ne prétend pas avoir exécuté un contrôle exhaustif de chaque relation.

## Écarts de sécurité et de conventions à ne pas reproduire

- `ServiceController::mettreAJour` et `supprimer` n’appellent ni garde d’accès ni contrôle CSRF ; retirer le menu administratif ne ferme pas ces routes.
- Les méthodes POST d’authentification et de dépôt KYC ne contrôlent pas toutes le CSRF.
- L’upload KYC utilise le MIME annoncé par le navigateur ; l’upload photo ordinaire possède déjà un contrôle du contenu avec finfo.
- La protection HTTP locale des pièces d’identité est dans un `.htaccess` ignoré par Git. Son existence ne garantit pas sa présence après déploiement.
- Des suppressions physiques subsistent dans BaseModel et Soutien ; aucune à reprendre pour le registre ou l’audit.
- Les transactions de changement d’état ne suffisent pas à garantir les décisions concurrentes : les lectures source ne sont pas verrouillées et les UPDATE ne conditionnent pas l’ancien statut.
- Les chemins `/ecitoyen-niger/public` sont fixés dans l’ancienne application ; ils n’ont pas à être repris dans le nouveau produit.

Ces observations portent sur le code. Aucun test d’exploitation HTTP ni audit de sécurité exhaustif n’a été exécuté.

## Environnement de démarrage

- Python disponible : 3.14.6 ; la spec exige 3.13. Préparer une installation de projet adaptée à l’étape 1, sans remplacer silencieusement la version demandée.
- Node : 24.14.0 ; npm : 11.9.0. Compatibilité avec la version Angular sélectionnée à vérifier lors du socle.
- `uv` et `docker` ne sont pas trouvés dans le PATH inspecté ; disponibilité/installation à traiter à l’étape 1.
- PHP WAMP 8.4.15 sert uniquement à l’outil d’extraction de l’ancienne base ; il ne devient pas une dépendance de production du nouveau backend.
- Aucun dépôt distant configuré pour ce nouveau projet. La branche et les commits sont locaux ; aucune PR hébergée n’est créée.

## Validation demandée en fin d’étape

Examiner `docs/migration-mapping.md` et les arbitrages de `docs/decisions.md`. L’audit matériel est réalisé ; le choix de conservation/reprise des dossiers incomplets et la correspondance métier restent à valider.

Aucune installation du socle Django/Ionic, aucune base PostgreSQL créée et aucun import n’ont été exécutés pendant cette étape. Le passage à l’étape 1 suit le point de validation imposé par B22.
