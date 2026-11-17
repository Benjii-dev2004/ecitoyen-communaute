# Décisions et arbitrages

Date : 17 novembre 2026. Référence : SPEC v2.0, partie 0, B18, B22, B23.

## Choix de préparation appliqués

| ID | Sujet | Choix et raison |
| --- | --- | --- |
| DEC-001 | Nouveau projet | Dossier frère `ecitoyen-communaute`, dépôt Git indépendant. Demande explicite de repartir dans un nouveau dossier ; l’ancien projet reste intact. |
| DEC-002 | Instructions | SPEC copiée dans docs/SPEC.md ; B23 repris dans AGENTS.md, avec la règle de langue de la partie 0. L’ancien AGENTS.md PHP n’est pas recopié. |
| DEC-003 | Première étape | Branche codex/etape-0-audit. L’audit antérieur est complété avec la base réelle et le mapping exhaustif demandé par B18 ; pas de saut du point de validation B22. |
| DEC-004 | Extraction | Petit script PHP CLI utilisant le pilote MySQL de WAMP uniquement pour extraire structure et agrégats en lecture seule. Aucun code PHP dans le backend cible. pgloader reste l’outil de copie brute prévu pour la migration. |
| DEC-005 | Données exportées | Structure et compteurs uniquement dans Git ; aucun export des lignes, des mots de passe ou des pièces. Le rapport individuel d’import futur reste privé. |

## Arbitrages de migration à valider — aucune transformation appliquée

| ID | Décision nécessaire | Proposition / motif |
| --- | --- | --- |
| MIG-01 | Devenir des doléances anonymes/incomplètes | Archive privée tant que l’auteur, les coordonnées et les preuves exigés par le nouveau modèle ne sont pas qualifiés. Ne pas créer de comptes fictifs ni de positions approximatives. |
| MIG-02 | Correspondance des statuts | Valider la reprise dossier par dossier ou une règle documentée. Un ancien traitement administratif ne vaut pas validation communautaire. |
| MIG-03 | Reprise des comptes et droits | Aucun rôle staff ou mandat local automatique ; traiter les deux téléphones invalides et les futurs doublons avec le porteur ; conserver les restrictions des comptes inactifs. |
| MIG-04 | Ancien projet | Recueillir un budget détaillé et confirmer sa reprise. Le budget estimé ne devient jamais un encaissement. |
| MIG-05 | Identité et archive | Définir l’accès et la conservation des pièces KYC et archives personnelles avant toute copie de données brutes. Elles ne sont pas nécessaires à la simple adhésion citoyenne. |
| MIG-06 | Données de démonstration ou réelles | Faire confirmer la nature des 111 lignes avant l’étape 14. L’outil n’a pas présumé que ces comptes ou dossiers étaient réels. |

## Points de spécification à clarifier avant les modules concernés

| ID | Références | Point ouvert |
| --- | --- | --- |
| SPEC-01 | A7, DEP-02, RG-DEP-02 | Deux trésoriers suffisent à ouvrir le quartier, mais la demande d’un trésorier exige deux autres validateurs. Prévoir soit trois trésoriers pour ce parcours, soit une règle explicite de demande ; ne pas diminuer silencieusement le contrôle. |
| SPEC-02 | B6.3, CA-DEP-02 | Le solde est contrôlé avant l’appel externe mais débité après confirmation. Définir une réservation atomique ou un autre mécanisme couvrant les paiements en vol et les réponses incertaines ; le verrou du registre seul ne couvre pas cette période. |
| SPEC-03 | RG-AUTH-04, B4.13, B7 | SmsMessage prévoit un corps persistant alors que l’OTP ne doit pas être stocké en clair. Spécifier l’exclusion/masquage du corps des SMS OTP et la gestion du contenu sensible dans les tâches. |
| SPEC-04 | RG-SEA-07, B14 | Les photos peuvent être envoyées hors ligne, mais seules celles reçues dans la fenêtre serveur comptent pour clôturer. Préciser l’expérience et le traitement d’un envoi tardif, sans affaiblir les preuves implicitement. |
| SPEC-05 | A3, B16 | Les factures sont publiques au MVP alors que le masquage manuel est indiqué V2. Définir le contrôle qui empêche la publication de données personnelles au MVP. |
| SPEC-06 | RG-DEP-04, A8.17, B12 | « Vote ouvert 48 h après les 2 validations » peut désigner un délai ou une durée, tandis que les autres passages décrivent une ouverture après validation et une durée de 48 h. Clarifier avant les votes. |

Ces points ne sont pas des changements décidés à la place du porteur. Le socle et les modules ne doivent pas inventer une réponse métier.

## Dépôt distant

La spec demande une PR par étape. Aucun dépôt distant n’a été indiqué ou créé. Une description de revue est préparée dans `docs/revue-etape-0.md`. La publication du dépôt et la création de la PR pourront être faites une fois la destination définie ; aucune publication n’a été supposée.
