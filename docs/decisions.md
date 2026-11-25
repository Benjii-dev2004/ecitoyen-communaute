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
| SPEC-04 | RG-SEA-07, B14 | Les photos peuvent être envoyées hors ligne, mais seules celles reçues dans la fenêtre serveur comptent pour clôturer. Préciser l’expérience et le traitement d’un envoi tardif, sans affaiblir les preuves implicitement. **Tranché par le porteur le 22 novembre 2026 : DEC-098.** |
| SPEC-05 | A3, B16 | Les factures sont publiques au MVP alors que le masquage manuel est indiqué V2. Définir le contrôle qui empêche la publication de données personnelles au MVP. |
| SPEC-06 | RG-DEP-04, A8.17, B12 | « Vote ouvert 48 h après les 2 validations » peut désigner un délai ou une durée, tandis que les autres passages décrivent une ouverture après validation et une durée de 48 h. Clarifier avant les votes. |

Ces points ne sont pas des changements décidés à la place du porteur. Le socle et les modules ne doivent pas inventer une réponse métier.

## Dépôt distant

La spec demande une PR par étape. Aucun dépôt distant n’a été indiqué ou créé. Une description de revue est préparée dans `docs/revue-etape-0.md`. La publication du dépôt et la création de la PR pourront être faites une fois la destination définie ; aucune publication n’a été supposée.


## Socle — décisions du 18 novembre 2026

| ID | Sujet | Choix et raison |
| --- | --- | --- |
| DEC-006 | Exécution Windows | Ubuntu WSL fournit Docker et les bibliothèques GeoDjango. Le code reste dans le nouveau dossier Windows ; un environnement Python dans le cache Linux accélère les imports. Les scripts PowerShell donnent accès aux commandes. |
| DEC-007 | Versions | Python 3.13, Django 6.1.3, Ninja 1.8, Angular 22.2, Ionic 8.8, Node 24.22.3. Les fichiers uv.lock et package-lock.json verrouillent les installations. |
| DEC-008 | Celery Beat | La publication 2.9.0 impose Django < 6.1. La révision officielle 2383048cc99de40bdeb109935cf1d920f61728bf, testée en amont sur Django 6.1, est verrouillée dans uv. Aucun --no-deps, aucune modification des contraintes publiée, aucun changement de framework. Revenir à une publication compatible dès sa disponibilité. Source : https://github.com/celery/django-celery-beat/issues/1079. |
| DEC-009 | Premier utilisateur | Modèle User minimal dans users.0001_initial avant les migrations admin. Évite une migration initiale auth.User incompatible avec B4. Les autres entités, points et références Media restent en étape 2. Les citoyens n'ont jamais de mot de passe utilisable. |
| DEC-010 | MinIO local | Les images officielles sont inaccessibles. Construction de la publication officielle RELEASE.2025-10-15T17-29-55Z, sans image tierce. Ports limités à 127.0.0.1, volume dédié et utilisateur non root. Le dépôt amont est archivé : maintien ou remplacement en production à arbitrer avant l'étape 15, aucun remplacement de stack décidé. Source : https://github.com/minio/minio. |
| DEC-011 | Traductions | Infrastructure Transloco et choix persistant fr/ha/dje livrés. Le français sert de repli dans les catalogues ha/dje, explicitement annoncé dans Moi. Ne pas présenter ces textes comme des traductions natives ; A20.8 reste à réaliser. |
| DEC-012 | Santé et journaux | Santé publique limitée à ok ou une erreur générique, sans détail de connexion. Les journaux JSON n'acceptent que des événements connus, l'identifiant de requête UUID, le statut et la durée. Aucun corps, argument libre ou traceback susceptible d'exposer un secret. |
| DEC-013 | Back-office provisoire | Admin activé seulement en DEBUG tant que la double authentification obligatoire n'est pas implémentée en étape 3. Aucun déploiement distant ni compte administrateur automatiquement créé. |
| DEC-014 | Périmètre des écrans | Accueil et navigation opérationnels, autres onglets avec états de préparation honnêtes. Aucun quartier, score, don ou solde fictif présenté comme réel. Pas de collecte financière avant les étapes 5–6. |

## Points techniques ouverts du socle

- GDAL système Ubuntu 24.04 est en 3.8.4. Django émet gis.W001 ; installer GDAL >= 3.9 avant d'accepter des géométries utilisateur à l'étape 4. Le socle n'expose aucune entrée géographique. L'avertissement n'est pas masqué.
- L'audit npm complet détecte GHSA-fc5q-39xc-vjpf dans picomatch et ses dépendants de compilation (12 alertes, même cause). Aucun correctif publié au 18 novembre 2026. L'audit des dépendances de production ne détecte aucune vulnérabilité. Le contrôle complet demeure bloquant : aucune exception ni rétrogradation majeure automatique. Source : https://github.com/advisories/GHSA-fc5q-39xc-vjpf.
- Aucun dépôt distant n'est configuré : les jobs GitHub Actions seront réellement exécutés après raccordement du dépôt, aucune CI distante verte n'est présumée.

## Interface du socle — décisions du 18 novembre 2026 (reprise par Claude)

| ID | Sujet | Choix et raison |
| --- | --- | --- |
| DEC-015 | Éléments d'interface gratuits | Aucune bibliothèque d'interface ajoutée (B1 fixe Ionic, Ionicons, Inter). Deux formes CSS d'Uiverse.io, publiées sous licence MIT, sont réécrites aux couleurs de la charte : sélecteur segmenté (langue) et bouton pilule à pastille d'icône. Mentions dans `frontend/THIRD_PARTY_NOTICES.md`. Illustrations (quartier au bord du fleuve, plan, podium, logo maison + feuille) dessinées pour le projet en SVG, sans symbole religieux ni politique (A3.6). |
| DEC-016 | Animations | Uniquement CSS et SVG (opacité, transformations), sans JavaScript ni bibliothèque : apparition des blocs, soulignement dessiné, soleil, fleuve, pirogue, balai, épingles de la carte, podium. L'apparition au défilement utilise `animation-timeline: view()` quand le navigateur la connaît ; sinon le contenu reste simplement visible. Tout est coupé par la préférence système « réduire les animations ». Les sections hors écran utilisent `content-visibility: auto`. |
| DEC-017 | Contrastes AA | #0F8A3C sur blanc (4,45:1) et #E86A10 (3,2:1) n'atteignent pas 4,5:1 pour du texte courant (ENF-11). Ils restent les couleurs de marque pour surfaces, icônes et grands titres ; le texte et les boutons utilisent #0B7A34 (5,5:1) et #B9530A (4,9:1). |
| DEC-018 | Route de configuration | B10 nomme `GET /config/public` ; le socle exposait `/config`. Route, tests, contrat OpenAPI et client généré alignés sur la spécification. |
| DEC-019 | Structure de l'application | Dossiers `core/`, `shared/`, `features/` conformes à B3 (les anciens `pages/` et `shell/` sont remplacés). Chaque onglet reste chargé à la demande. |

## Points ouverts de l'interface

- ENF-11 demande une police de 16 px minimum. Le texte courant respecte 16 px. Les libellés d'onglets (12,5 px), pastilles et surtitres (13 px) et quelques mentions secondaires (14–15 px) sont plus petits, comme dans les barres d'onglets Android. À valider par le porteur ; sinon les passer à 16 px (onglets plus hauts ou libellés abrégés).
- Les noms affichés « Hausa » et « Zarma » et toutes les traductions ha/dje restent à fournir et relire par des locuteurs natifs (A20.8, DEC-011).

## Logo, écran de chargement et illustrations — 18 novembre 2026

| ID | Sujet | Choix et raison |
| --- | --- | --- |
| DEC-020 | Logo officiel | Le porteur a fourni le logo « eCitoyen » (« i » en bonhomme, soulignement orange et vert). Il remplace la proposition « maison + feuille » de A11.1. Vectorisé fidèlement (`public/logo.svg`) pour rester net à toutes les tailles ; couleurs du logo conservées telles quelles. Icône d'onglet (`public/brand.svg`) : le bonhomme seul. |
| DEC-021 | Écran de chargement | Logo animé en CSS seul, placé en ligne dans `index.html` pour s'afficher avant Angular : lettres, saut du bonhomme, tête qui rebondit, bras levés qui saluent, soulignement dessiné. Retiré quand la première page et ses textes sont prêts, au plus tôt après 2,1 s (0,5 s si « réduire les animations »), au plus tard après 8 s. Aucun texte dans l'écran : pas de phrase hors traductions. Coût : environ 9 Ko compressés. |
| DEC-022 | Illustration de l'accueil | Scène du Niger dessinée pour le projet : fleuve et pinasse, pont Kennedy, girafes de Kouré sous un acacia, maison décorée de style haoussa (cornes *zanko*, nœud *dagi*), habitants qui balaient, ramassent et plantent, hangar d'artisans (cuir touareg, couverture kaasa, croix d'Agadez, canaris, calebasses, chapeau peul). Aucun édifice religieux, conformément au principe de neutralité (A3.6), même pour les monuments célèbres comme la mosquée d'Agadez. |
| DEC-023 | Section « Fait au Niger » | Six objets d'artisanat illustrés sur l'accueil (`public/crafts.svg`, 1,3 Ko compressé), décoratifs et sans donnée. |
| DEC-024 | Tests de bout en bout | `E2E_PORT` permet de lancer Playwright sur un autre port quand un serveur occupe déjà 4200. |

Points ouverts : faire valider par le porteur la représentation des monuments et de l'artisanat ; l'écran de démarrage natif d'Android (Capacitor) affichera le logo fixe, à configurer avec la production de l'APK.

## Confort d'usage et finitions — 18 novembre 2026

| ID | Sujet | Choix et raison |
| --- | --- | --- |
| DEC-025 | En-tête au défilement | Le contenu défile sous l'en-tête (`ion-content` plein écran). Dès qu'il passe dessous, l'en-tête prend un aspect de verre dépoli avec une ombre légère et le logo se réduit à 86 % ; fond presque opaque si le navigateur ne connaît pas `backdrop-filter`. Écoute passive hors détection de changements (`shared/page-chrome.ts`) : aucun coût de rendu pendant le défilement. |
| DEC-026 | Animations au retour sur un onglet | Ionic masque les onglets en `display: none`, ce qui rejouait toutes les animations d'entrée à chaque retour. Elles ne se jouent plus qu'une fois (classe `seen` après 1,6 s) ; chaque retour garde seulement un fondu de 0,3 s. La position de lecture de chaque onglet est conservée. |
| DEC-027 | Gestes de navigation | Toucher l'onglet déjà ouvert ramène en haut de la page, comme dans les applications natives. Retour tactile immédiat sur les onglets et les boutons ; les effets de survol sont réservés aux souris (`@media (hover: hover)`) pour ne pas rester « collés » après un toucher. Libellés d'onglets alignés, bouton « Agir » compris. |
| DEC-028 | Confirmation du choix de langue | Un message bref (« Langue enregistrée : Hausa. »), écrit dans la langue choisie et annoncé aux lecteurs d'écran, confirme le changement (A11.2, principe 4). Composant maison de quelques lignes plutôt que `ion-toast`, pour rester léger. |
| DEC-029 | Mise en page des contenus | Accueil : les trois étapes forment un parcours numéroté relié par un fil. « Fait au Niger » devient un carrousel à faire glisser sur téléphone (CSS `scroll-snap`, sans bibliothèque), grille sur grand écran. Agir : une seule mention « Bientôt » et une liste compacte au lieu de cinq cartes qui ressemblaient à des boutons. Classement : les trois tableaux sont des étiquettes avec icône, sans cadre de bouton. |
| DEC-030 | Typographie française | Espace insécable avant « : ; ? ! » dans tous les textes ; un test unitaire refuse désormais une espace ordinaire à cet endroit et tout caractère de contrôle dans les catalogues. |

## Modèle de données — décisions du 19 novembre 2026 (étape 2)

| ID | Sujet | Choix et raison |
| --- | --- | --- |
| DEC-031 | Périmètre MVP | Toutes les entités MVP du § B4 sont créées. Les entités et champs V2 ne le sont pas (B23) : Partner, MatchingOffer, ProjectUpdate, ExpenseDispute, Tool, ToolLoan, DeviceToken, `User.pin_hash`, `Donation.partner`, `message` et `recorded_by`. Ils arriveront par migration après le MVP. |
| DEC-032 | Identifiants | UUID pour toutes les entités ; entier auto-incrémenté seulement pour les lignes du registre, le journal d'audit et les points, comme le demande B4. Le bulletin de vote (`PollVote`) n'a ni personne, ni horodatage, et un identifiant aléatoire : aucun ordre d'enregistrement ne permet de le rapprocher d'une participation. |
| DEC-033 | Service du registre dès l'étape 2 | `seed_demo` doit créer des dons et des dépenses aux soldes cohérents ; il passe donc par la seule porte d'entrée du registre, livrée maintenant dans sa forme essentielle (contrôles, verrou consultatif global, solde jamais négatif, numérotation sans trou, chaînage). L'étape 5 ajoute le contrôle d'intégrité quotidien, l'empreinte du jour et les tests de concurrence. Un compte apparaît au plus une fois par transaction. |
| DEC-034 | Format de l'empreinte | B5 décrit une « concaténation » sans séparateur. Les éléments sont joints par « \| » pour éviter toute ambiguïté (par exemple « 1 » + « 23 » et « 12 » + « 3 »). À valider avant l'étape 5, qui publiera ce format sur la page Transparence. |
| DEC-035 | Protections SQL | Migrations SQL dédiées : déclencheurs refusant UPDATE et DELETE sur les transactions, les lignes et le journal d'audit ; déclencheur différé refusant toute transaction de moins de deux lignes ou de somme non nulle ; contrainte « montant différent de zéro » ; vue `ledger_account_balance`. Le modèle Python refuse aussi toute écriture hors du service, toute modification et toute suppression. TRUNCATE n'est pas bloqué (B5 ne vise que modification et suppression) : à traiter avec les rôles de la base de production (étape 15). |
| DEC-036 | Tâches planifiées | Les 14 tâches du § B11 sont créées par migration, aux heures de Niamey, mais **désactivées** : leur code n'existe pas encore. Chaque étape qui livre une tâche l'active ; Beat n'envoie jamais une tâche inexistante. |
| DEC-037 | Badges | B21 demande de créer les badges par migration ; leur attribution est V2 (A8.9, CLA-07). Seules les six définitions individuelles d'A8.9 sont créées, sans aucune logique d'attribution. Aucun badge de quartier n'est défini par la spécification. |
| DEC-038 | Contraintes déduites | Ajoutées parce qu'elles découlent directement de la spécification : une seule saison en cours ; un rapport de réconciliation par jour et par agrégateur (tâche idempotente) ; téléphone du fournisseur obligatoire en mobile money et motif obligatoire en espèces ; commentaire obligatoire en cas de refus ; pas d'auto-parrainage ; points jamais nuls ; un badge de quartier par saison ; durée d'une séance de 30 min à 8 h ; note de propreté de 1 à 5. |
| DEC-039 | Back-office de base | Thème Unfold, en français (noms des modules compris). Lecture seule pour l'argent (registre, dons, paiements, dépenses, allocations), les votes, la sécurité (sessions, codes), le journal d'audit et les valeurs calculées (scores, points). Champs jamais affichés : numéros des donateurs et fournisseurs, empreintes de jetons et de codes, texte des SMS (SPEC-03), emplacement des originaux privés. |
| DEC-040 | Langues dans Django | Django ne connaît pas `ha` ni `dje` : toute page listant les langues (le back-office) échouait. Les deux langues sont déclarées au démarrage (`apps/core/apps.py`). Défaut présent depuis l'étape 1, révélé par le premier test du back-office. |
| DEC-041 | Données de démonstration | Numéros fictifs en +227 00 (préfixe non attribué au Niger), quartiers fictifs (préfixe d'adresse `demo-`), graine fixe pour un jeu reproductible. Les dates métier sont étalées sur les derniers mois ; les écritures du registre portent l'heure réelle de leur enregistrement, comme en production. Le classement de démonstration applique les indicateurs et la normalisation du § B9 sur ces données ; l'algorithme définitif reste celui de l'étape 10. Aucun média, SMS ni entrée d'audit n'est créé. |
| DEC-042 | Code de région | La spécification ne fixe pas de nomenclature : le code de la région de Niamey reste vide. |

Points ouverts de l'étape 2 :
- Valider le séparateur de l'empreinte du registre (DEC-034).
- SPEC-03 : réponse proposée à l'étape 3 (DEC-043).
- Protection contre TRUNCATE à traiter avec les rôles de la base de production (DEC-035).
- Unfold 0.70 émet un avertissement de dépréciation Django (`get_action_choices`) dans son propre code ; à suivre lors de sa mise à jour.

## Authentification — décisions du 19 novembre 2026 (étape 3)

| ID | Sujet | Choix et raison |
| --- | --- | --- |
| DEC-043 | Code OTP jamais stocké (proposition pour SPEC-03) | Le code est dérivé du secret `OTP_PEPPER` et de l'identifiant aléatoire du `OtpCode` (construction HMAC, comme HOTP). La base garde seulement l'empreinte HMAC-SHA256 (B7). La tâche d'envoi ne reçoit que des identifiants : le worker recalcule le code en mémoire au moment de l'envoi, rien ne transite par Redis. `SmsMessage.body` garde le texte avec le code remplacé par `******`. Sans le secret, ni la base ni la file ne permettent de retrouver un code ; avec le secret et la base, une empreinte de code à 6 chiffres se retrouverait de toute façon, donc la dérivation n'affaiblit rien. **À valider** comme réponse à SPEC-03. |
| DEC-044 | SMS simulés en développement | Le fournisseur simulé n'envoie rien. Seulement si `DEBUG` est vrai, il garde les 20 derniers SMS pendant 10 minutes dans Redis. La route `GET /dev/sms-outbox` (404 sinon) les montre avec les numéros masqués, et `GET /config/public` indique `simulatedSms`. L'écran du code propose alors « Utiliser le code reçu ». On peut ainsi se connecter sans téléphone, y compris depuis l'aperçu sur téléphone. |
| DEC-045 | Normalisation des numéros | RG-AUTH-01 appliquée à la lettre pour le Niger : +227 suivi de 8 chiffres, sans contrôle des préfixes, ce qui laisse se connecter les comptes de démonstration en +227 00. Huit chiffres sans indicatif sont un numéro nigérien. « 00 » vaut « + ». Les autres pays sont validés par `phonenumbers`. Masquage : « +227 ** ** 34 56 ». |
| DEC-046 | Limites d'envoi | Par numéro : 3 codes en 15 minutes glissantes, comptés dans `OtpCode` (index téléphone + date de B4.1), sous un verrou consultatif par numéro contre les demandes simultanées. Connexion et actions sensibles partagent cette limite. Par adresse IP : 10 demandes par heure, en fenêtre fixe dans Redis, clé hachée. Réponse 429 `RATE_LIMITED` avec l'en-tête `Retry-After`. |
| DEC-047 | Adresse du client | `REMOTE_ADDR` en développement. Derrière Caddy (étape 15), il faudra lire l'en-tête du proxy de confiance, faute de quoi toutes les demandes partageraient la même adresse. |
| DEC-048 | Erreurs de code | Seul le dernier code envoyé pour un numéro est valable. Un essai est compté avant la comparaison et enregistré même en cas d'échec. Codes renvoyés : `OTP_INVALID` (le message indique les essais restants), `OTP_TOO_MANY_ATTEMPTS` au 5e échec et ensuite, et `OTP_EXPIRED`, ajouté pour proposer directement un nouveau code (A11.2, principe 8). Même réponse que le numéro ait un compte ou non. |
| DEC-049 | Jetons et cookie | Jeton d'accès JWT HS256 de 15 minutes, avec l'identifiant de session. Il est refusé si sa session a été fermée (déconnexion ou vol), mais reste valable après une simple rotation, pour les requêtes déjà parties. Le jeton de rafraîchissement est dans le cookie `ecitoyen_refresh` : HttpOnly, SameSite=Strict, chemin `/api/v1/auth`, Secure hors développement (l'aperçu sur téléphone est en HTTP local). Le stockage sécurisé Android arrive avec l'APK (étape 15). L'application ne lance jamais deux renouvellements à la fois : un second jeton présenté passerait pour un vol. |
| DEC-050 | Compte créé sans nom | B7 crée le compte à la vérification et demande le nom à l'écran suivant. Le compte existe donc un instant avec un nom vide : `isProfileComplete` vaut faux et l'application redirige vers l'écran du nom tant qu'il manque. |
| DEC-051 | Jetons d'action | Trois actions sensibles : `EXPENSE_DECISION`, `ALLOCATION_DECISION`, `ROLE_CHANGE`, chacune liée à l'identifiant de son objet. Le SMS nomme l'action. Le jeton vaut 5 minutes et ne sert qu'une fois : son identifiant est consommé dans Redis. Les routes concernées (étapes 11 et 13) appelleront `require_action_token`. |
| DEC-052 | Back-office du staff | Le site d'administration Unfold est remplacé par une variante qui exige téléphone, mot de passe et code TOTP, **dans tous les environnements**, développement compris. Une seule application d'authentification par compte, associée par la commande `setup_totp`. La clé s'affiche une fois dans le terminal : la fiche fournie par django-otp, qui montrait la clé et son QR code, est remplacée par une fiche en lecture seule. Session fermée après 2 h d'inactivité. Chaque connexion du staff est inscrite au journal d'audit, chaîné par empreintes comme le registre. Le back-office est désormais monté par défaut ; `ADMIN_ENABLED=false` le retire. |
| DEC-053 | Code d'erreur 401 | Le socle renvoyait `UNAUTHENTICATED`. B10 nomme ce code `NOT_AUTHENTICATED` : le socle est aligné sur la spécification. |
| DEC-054 | Nettoyage quotidien | La tâche « Nettoyage » (B11) est livrée et activée. Elle supprime les codes expirés depuis plus d'une heure, les sessions expirées et les SMS de plus de 90 jours. Les médias jamais confirmés s'ajouteront avec l'étape 7. |
| DEC-055 | Premier lancement (P1) | Langue, puis les trois écrans de présentation, puis numéro, code et nom. La détection du quartier par GPS appartient à l'étape 4. « Découvrir d'abord » laisse visiter sans compte (rôle Visiteur, A7). La présentation n'est montrée qu'une fois par appareil. La langue choisie sur l'appareil est enregistrée dans le compte, pour que les SMS arrivent dans cette langue (B15). |

Points ouverts de l'étape 3 :
- Valider DEC-043 comme réponse à SPEC-03 (texte des SMS contenant un code).
- Les routes `/me/donations`, `/me/events`, `/me/reports`, `/me/points`, `/me/badges` et `/me/notifications` arrivent avec leurs modules. La photo de profil arrive avec les médias (étape 7).
- Adresse IP derrière le proxy de production (DEC-047) et stockage sécurisé Android (DEC-049) : étape 15.
- Textes des SMS en haoussa et en zarma à traduire. Le serveur se replie sur le français, comme l'application.

## Quartiers et adhésion — décisions du 19 novembre 2026 (étape 4)

| ID | Sujet | Choix et raison |
| --- | --- | --- |
| DEC-056 | Recherche des quartiers | Recherche sans accents ni casse (extension PostgreSQL `unaccent`, installée par migration), sur le nom du quartier et celui de sa commune ; chaque mot doit être trouvé. Pagination par curseur sur (nom, identifiant) : stable quand des quartiers sont ajoutés. |
| DEC-057 | Détection du quartier | RG-QRT-01 dans l'ordre : quartier dont le polygone contient la position ; sinon centre le plus proche à moins de 1,5 km ; sinon liste de la commune. B4.2 ne donne pas de limites aux communes : « la commune » est celle du quartier le plus proche. La position n'est jamais enregistrée. |
| DEC-058 | Repli sur la commune | Limité à 20 km : au-delà (diaspora, voyage), aucune liste n'est proposée et l'application invite à chercher par nom. |
| DEC-059 | Saison du changement de quartier | La saison en cours (`Season` active) ; à défaut, le mois civil en heure de Niamey (CLA-01). Le premier choix n'est pas un changement. Un changement remet le rôle à « membre », retire la vérification et repart d'une nouvelle date d'adhésion (l'ancienneté d'évaluateur se compte dans le quartier actuel). Message d'erreur avec la date du prochain changement possible. |
| DEC-060 | Parrainage | Le parrain, membre vérifié, saisit le numéro de son voisin (la spécification ne dit pas comment désigner le parrainé ; les noms des membres ne sont jamais publics). Réponse identique si le numéro est inconnu ou d'un autre quartier ; 10 essais par jour pour empêcher de sonder qui habite où. Seuls comptent les parrainages de membres encore vérifiés du même quartier. Les points de parrainage (A8.9) seront attribués à l'étape 10. |
| DEC-061 | Vérification par GPS | La position est envoyée une fois et jamais conservée. Quand le quartier a été proposé par la position, la résidence est vérifiée dans la foulée de l'adhésion (un seul geste pour la personne, P1). |
| DEC-062 | Page quartier à cette étape | Résumé (coffre lu dans le registre, membres en nombre seulement, état, gel) et équipe. Le rang est lu dans le score de la saison active s'il existe ; son calcul est livré à l'étape 10. Séances, projets, signalements, indicateurs de confiance et fil d'activité arrivent avec leurs étapes. La carte est en cache 60 s (B14) ; la page quartier n'est pas mise en cache tant qu'aucun don ne peut la modifier (invalidation à prévoir à l'étape 6). |
| DEC-063 | États ouvert et gelé | Services `open_quartier` (au moins 1 animateur et 2 trésoriers ; crée le coffre) et `set_frozen` (motif public obligatoire), inscrits au journal d'audit et disponibles en actions du back-office. L'état et le gel ne sont plus modifiables à la main dans la fiche. `ensure_accepts_donations` (refus `QUARTIER_NOT_OPEN` avec explication, CA-QRT-03) et `ensure_expenses_allowed` (`QUARTIER_FROZEN`) sont prêts pour les étapes 6 et 11 ; l'application explique déjà pourquoi les dons sont fermés. |
| DEC-064 | `import_quartiers` | Tout ou rien, relançable (même commune et même nom : mise à jour). Séparateur « , » ou « ; », virgule décimale acceptée, en-têtes en français. Position contrôlée dans l'emprise du Niger (repère les latitudes et longitudes inversées). Polygone GeoJSON `Polygon` ou `MultiPolygon` valide. Adresses réservées (`locate`, `map`). Chaque import réussi est inscrit au journal d'audit. |
| DEC-065 | Carte | Leaflet 1.9.4 (BSD-2) et fonds OpenStreetMap (B1), avec attribution. Sa feuille de style n'est chargée qu'avec la carte. Limites simplifiées à environ 20 m. Couleur : 5 paliers selon le score total (par tranches de 200 sur 1 000), gris pour un quartier pas encore classé, contour en pointillés pour un quartier en constitution. Pour la production, prévoir un fournisseur ou un cache de tuiles conforme à la politique d'usage d'OpenStreetMap (étape 15). |
| DEC-066 | Profil enrichi | `GET /me` renvoie aussi l'adhésion détaillée (vérification, prochain changement possible) et les quartiers suivis (A11.3, « Moi »). |
| DEC-067 | Premier lancement | Après le nom, l'écran « Où habitez-vous ? » : « Trouver mon quartier » (position, avec accord), ou recherche par nom ; « Plus tard » mène à l'accueil. L'accueil affiche ensuite « Mon quartier » (coffre, membres, rang). |

Points ouverts de l'étape 4 :
- La fiche « adhésion » du back-office permet encore de changer le quartier et le rôle à la main ; la désignation des rôles (avec ses règles et l'audit) est livrée à l'étape 13.
- L'extension `unaccent` exige le droit de création d'extension sur la base de production (étape 15).
- Politique d'usage des tuiles OpenStreetMap en production (DEC-065).

## Finitions de l'interface — 20 novembre 2026

| ID | Sujet | Choix et raison |
| --- | --- | --- |
| DEC-068 | Carrousel de bienvenue | Glissement géré directement par les événements de pointeur (`attachSwipe`), sans bibliothèque : le rail suit le doigt image par image et se cale toujours sur un écran au relâchement (distance > 18 % ou coup de doigt rapide), avec résistance aux extrémités. Un geste vertical reste au défilement normal de la page. Le premier essai, en défilement natif aimanté, faisait apparaître les dessins en retard et pouvait s'arrêter entre deux écrans sur téléphone (défauts signalés par le porteur) : le navigateur prévient l'application en retard pendant le geste. Chaque écran a son dessin animé (coffre et pièces, registre et loupe, podium et trophée), caché au départ, qui s'anime dès que l'écran apparaît à 12 %, une seule fois. L'écran de chargement ne capte plus le toucher pendant son effacement. Tests Playwright à la souris et avec de vrais événements tactiles. Les écrans hors champ sont retirés de la lecture d'écran (`inert`). |
| DEC-069 | Retour au toucher | Une onde douce part du doigt sur tous les boutons, lignes d'action et choix, posée par un seul service global (aucun gabarit modifié), en écoute passive hors détection de changements. Boutons en léger relief (dégradé, reflet, ombre colorée), tuiles d'icônes dégradées, icônes pleines pour l'onglet actif, chiffres importants qui défilent jusqu'à leur valeur. Tout est désactivé si l'appareil demande moins d'animations. |
| DEC-070 | Tests Playwright en local | Trois navigateurs en parallèle en local (fichiers sous `/mnt/c` dans WSL) : à six, la machine saturée provoquait de faux échecs de lenteur. L'intégration continue garde son réglage. |

## Registre — décisions du 20 novembre 2026 (étape 5)

| ID | Sujet | Choix et raison |
| --- | --- | --- |
| DEC-071 | Contrôle d'intégrité | Tout est recalculé à partir des lignes, par paquets de 2 000 transactions : numérotation sans trou, chaînage, au moins deux lignes, aucune ligne à zéro, somme nulle, empreinte identique, aucun coffre ni projet négatif. Chaque empreinte quotidienne déjà publiée doit toujours désigner la même transaction : c'est l'ancrage public qui rendrait visible une réécriture complète de la chaîne. Le rapport ne contient que des codes et des numéros de transaction, jamais de nom, de numéro de téléphone ni de montant. |
| DEC-072 | Empreinte du jour | La tâche de 00 h 05 (heure de Niamey) contrôle tout le registre puis publie la journée écoulée, arrêtée à minuit heure de Niamey (dernier numéro, dernière empreinte, nombre de transactions). Une journée sans transaction est publiée aussi (n° 0), pour une suite sans trou. Idempotente. En cas d'anomalie, aucune empreinte n'est publiée et les administrateurs sont alertés aussitôt : journal d'audit, notification dans l'application et événement critique dans les journaux ; une seule alerte par journée contrôlée. L'alerte par SMS ou WhatsApp à l'équipe arrive avec la supervision (étape 15). |
| DEC-073 | Tests du registre | Les écritures simultanées sont testées avec de vraies connexions PostgreSQL parallèles ; les données de démarrage sont restaurées après ces tests. Les falsifications sont simulées en contournant les déclencheurs (rôle de réplication du superutilisateur de test), comme le ferait un accès direct à la base. |
| DEC-074 | Contrôle à la demande | Commande `verify_ledger` (`dev.ps1 verify-ledger`) : même contrôle que la tâche, sans rien écrire ; code de sortie en erreur s'il y a une anomalie. |

Points ouverts de l'étape 5 :
- Le format de l'empreinte (séparateur « | », DEC-034) sera publié sur la page Transparence à l'étape 6 : à valider avant.
- La tâche de réconciliation (B5, B11) arrive avec les paiements (étape 6) ; l'export du registre depuis le back-office, avec l'étape 13.

## Dons et transparence — décisions du 20 novembre 2026 (étape 6)

| ID | Sujet | Choix et raison |
| --- | --- | --- |
| DEC-075 | Frais estimés | Taux par moyen de paiement dans le paramètre `fees.estimated_rates` (1,5 % par défaut pour les quatre moyens, **à remplacer par les tarifs réels de l'agrégateur**). Frais couverts : total = arrondi supérieur de (don + contribution) / (1 − taux), le coffre reçoit le montant choisi. Frais non couverts : frais = arrondi supérieur de taux × (don + contribution), partagés entre le don et la contribution au prorata. Les frais réels donnés par l'agrégateur à la confirmation remplacent l'estimation. |
| DEC-076 | Écritures d'un don | Une transaction `DONATION` vers le coffre (ou le projet), une transaction `PAYMENT_FEE` si les frais sont déduits, une transaction `PLATFORM_CONTRIBUTION` pour la contribution (avec sa part de frais). Toutes écrites dans la même transaction de base que le passage du don à « réussi » ; reçu SMS et notification envoyés après validation. |
| DEC-077 | Vérification du statut | Le don n'est crédité qu'après `check` auprès de l'agrégateur, que la notification arrive ou non (RG-DON-02). Filets : la consultation du statut par l'application interroge l'agrégateur si le don attend depuis plus de 15 s (une fois toutes les 15 s au plus par don) ; la tâche `check_pending_donations` revérifie les dons en attente depuis 10 min et passe « expiré » après 30 min (RG-DON-08). |
| DEC-078 | Simulateur de paiement | Confirmation après `PAYMENT_MOCK_DELAY_SECONDS` (5 s par défaut). Un total débité qui se termine par 13 échoue, par 99 ne reçoit jamais de réponse (pour essayer l'expiration). Frais simulés de 1,5 %. La notification signée (HMAC) est réellement envoyée en HTTP à `API_URL` par le worker, comme le ferait l'agrégateur. |
| DEC-079 | Limites | Dix dons par heure et par numéro payeur (ou par adresse IP sans numéro), code `RATE_LIMITED`. Contribution à la plateforme limitée à 100 000 FCFA. Un jeton de session présent mais invalide sur une route ouverte aux visiteurs répond 401 au lieu de traiter la personne en visiteur. |
| DEC-080 | Remboursement | Réservé aux administrateurs (action du back-office avec motif obligatoire), seulement pour un don réussi. Écriture `REFUND` publique qui reprend ce qui a été crédité ; les frais déjà prélevés par l'opérateur ne sont pas remboursés. Refusé si le coffre n'a plus de quoi (`INSUFFICIENT_FUNDS`). Journal d'audit et SMS au donateur. |
| DEC-081 | Réconciliation | Chaque nuit, pour la veille et par agrégateur : dons réussis (date de confirmation, heure de Niamey) comparés au relevé, en nombre et en montant par moyen de paiement. Un écart crée un rapport « MISMATCH », une entrée au journal d'audit et une notification aux administrateurs. |
| DEC-082 | Reçu en ligne | Adresse `/recu/{référence courte}`, celle du SMS ; la route accepte aussi l'identifiant du don. Public, sans compte : montant, quartier ou projet, nom masqué ou « Anonyme », frais, total, lignes du registre avec leur empreinte. Jamais de numéro de téléphone. |
| DEC-083 | Registre public | Du plus récent au plus ancien, 30 lignes par page, curseur = dernier numéro reçu. Chaque ligne donne le solde du compte après le mouvement (RG-TRA-02). Totaux de la plateforme recalculés au plus toutes les 60 s. Indicateurs de confiance (TRA-03) : part des dépenses justifiées avant l'échéance parmi celles dont l'échéance est passée ou qui sont justifiées ; délai moyen entre paiement et justification ; dépenses signalées. |
| DEC-084 | Parcours P2 | Trois écrans (montant, opérateur et numéro, options et récapitulatif), puis attente et résultat. Montants suggérés, contributions suggérées et limites lus dans la configuration publique (`donations`), donc dans les paramètres. La clé d'unicité est créée au premier « Payer » et reste la même tant que rien ne change et en cas de coupure réseau ; elle est renouvelée après une réponse d'erreur ou un échec du paiement. L'écran d'attente consulte le statut toutes les 3 s pendant 3 min, puis indique qu'un SMS confirmera. Pour la carte, la page de paiement s'ouvre par un bouton (pas de redirection automatique). Les points gagnés (fin de P2) arrivent avec les points, à l'étape 10 ; le don vers un projet (accepté par l'API) aura son bouton avec les projets, à l'étape 7. |
| DEC-085 | Styles partagés | Champs de saisie, interrupteurs, tuiles de choix (`.choice`), indicateur d'attente des boutons et blocs de chargement passent dans les styles globaux : ils servaient à plusieurs écrans et le style de chaque écran reste sous le budget de 4 Kio (B14). |

Points ouverts de l'étape 6 :
- Taux de frais réels de l'agrégateur (DEC-075) et format de l'empreinte publiée sur la page Transparence (DEC-034) : à valider.
- Réconciliation et remboursements disposent de leur écran complet au back-office à l'étape 13 ; l'implémentation iPayMoney arrive à l'étape 15.

## Médias et projets — décisions du 20 novembre 2026 (étape 7)

| ID | Sujet | Choix et raison |
| --- | --- | --- |
| DEC-086 | Stockage des médias | Interface `MediaStorage` : S3 (MinIO en local, fournisseur S3 en production) ou mémoire pour les tests (`MEDIA_STORAGE`). L'application envoie le fichier directement à l'espace privé par un formulaire signé valable 15 min, qui impose au stockage le type exact et 10 Mo au plus. Originaux dans `originals/<id>` ; versions publiées dans `media/<id>.webp` et `media/<id>-thumb.webp`. |
| DEC-087 | Traitement des images | Le worker vérifie que le type réel correspond au type déclaré (Pillow), refuse au-delà de 10 Mo et de 40 mégapixels, lit l'heure de prise de vue (lue à l'heure de Niamey, les appareils n'écrivant pas de fuseau) et la position GPS, gardées en base et jamais publiées, redresse l'image, retire toutes les métadonnées, publie un WebP de 1 600 px au plus (qualité 82) et une miniature de 320 px. Les PDF (devis et factures, étape 11) sont seulement vérifiés puis publiés. |
| DEC-088 | Photo réutilisée (B8) | Empreinte perceptuelle de 64 bits (`imagehash.phash`). Distance de Hamming de 6 au plus avec une photo « prête » de la plateforme, calculée en SQL (`bit_count`) : refus `PHOTO_ALREADY_USED`. Le contrôle vise les photos qui prouvent quelque chose (avant, après, facture, devis, signalement, preuve) ; couverture, avatar et logo peuvent resservir. Il est fait sous verrou consultatif : deux photos semblables envoyées en même temps ne passent pas toutes les deux. |
| DEC-089 | Suivi et nettoyage | Ajout de `GET /media/{id}` (propriétaire seulement), absent de B10, pour suivre le traitement. 30 demandes d'envoi par heure et par personne. Le nettoyage quotidien supprime les médias jamais confirmés après 24 h et les médias refusés après 30 jours (fichier original et fiche). |
| DEC-090 | Cibles des médias | Chaque module déclare ce qu'on peut joindre à ses entités et qui le peut. Étape 7 : projets seulement (couverture, avant, après), par un animateur du quartier, tant que le projet n'est pas clos. Séances, signalements et dépenses s'ajouteront à leur étape. |
| DEC-091 | Brouillon de projet | Créé par un animateur dans son propre quartier (déduit de son adhésion) ; un mandat échu redevient « membre ». Le brouillon n'est visible que des animateurs et trésoriers du quartier et seul lui se modifie. Un budget envoyé remplace toutes les lignes, dans l'ordre saisi, et recalcule l'objectif (CA-PRJ-01). Adresse courte unique (suffixe « -2 », « -3 »…). Lecture et modification partagent le chemin `/projects/{ref}` (adresse courte pour lire, identifiant pour modifier) : deux noms de paramètre au même niveau rendaient la modification inaccessible. |
| DEC-092 | Soumission et démarrage | Quartier ouvert exigé. Objectif au moins égal au seuil de vote (100 000 FCFA) : le projet passe « en vote » (RG-PRJ-02) ; l'ouverture du vote et son résultat arrivent avec les votes (étape 11). Sinon il passe « en collecte » s'il y a moins de 3 projets en collecte dans le quartier (paramètre `project.max_fundraising`, RG-PRJ-03). Un animateur passe ensuite le projet « en cours ». |
| DEC-093 | Allocations | Un trésorier demande, pour un projet en collecte ou en cours, si le coffre n'est pas gelé et a de quoi ; une seule demande en attente par projet. Les autres trésoriers sont prévenus dans l'application. Un second trésorier décide avec le jeton d'action (code SMS) envoyé dans le corps (`actionToken`). Validée : écriture `PROJECT_ALLOCATION` et décision dans la même transaction. Clé d'unicité exigée et gardée avec la décision. |
| DEC-094 | Clôture | « En cours » vers « terminé » avec au moins 2 photos « après » prêtes (paramètre `project.min_after_photos`, RG-PRJ-05). Le reliquat retourne au coffre (`PROJECT_RELEASE`) dans la même transaction (CA-PRJ-02). « Collecté » = dons et allocations reçus, nets de frais, sans les dépenses ni le reliquat rendu. |
| DEC-095 | Annulation | L'animateur demande, avec un motif public d'au moins 5 caractères ; un trésorier confirme, sans code SMS (l'argent reste dans le quartier). Un brouillon, sans argent, est abandonné directement par l'animateur. Le motif accompagne l'écriture de reliquat. À la clôture comme à l'annulation, chaque donateur reçoit un SMS (une fois par numéro) et, s'il a un compte, une notification. Clé d'unicité exigée sur `/complete` et `/cancel`. |
| DEC-096 | Back-office des projets | Statut, objectif, budget et argent en lecture seule ; texte et dates restent corrigeables ; pas de création depuis le back-office. Les allocations sont en lecture seule. |
| DEC-097 | Écrans des projets | Page projet `/p/<adresse>`, création `/q/<quartier>/projets/nouveau`, modification `/p/<adresse>/modifier`. Le don à un projet réutilise P2 (`?projet=<adresse>`) ; un projet qui ne collecte plus propose le coffre du quartier (RG-DON-03). La couverture s'ajoute après la création du brouillon (une photo vise une entité existante). La confirmation par code SMS est un composant réutilisable pour les dépenses (étape 11). Le seuil de vote est ajouté à la configuration publique. |

Points ouverts de l'étape 7 :
- Projets « en vote » : ils attendent le module des votes (étape 11).
- La spécification ne prévoit ni refus d'une demande d'annulation par un trésorier, ni retrait par l'animateur : la demande reste en attente jusqu'à sa confirmation.
- Envoi direct au stockage depuis le navigateur : règles d'origine (CORS) et fournisseur S3 de production à régler à l'étape 15. En aperçu sur un téléphone du même Wi-Fi, l'adresse d'envoi locale (127.0.0.1) n'est pas joignable.
- Les trésoriers sont prévenus d'une allocation dans l'application seulement ; la matrice complète des notifications arrive à l'étape 12.

## Séances — décisions du 22 novembre 2026 (étape 8)

| ID | Sujet | Choix et raison |
| --- | --- | --- |
| DEC-098 | Photos en retard (**SPEC-04, tranché par le porteur**) | Une photo reçue plus de 2 h après la fin reste acceptée jusqu'à 24 h après la fin, mais est marquée « en retard » et ne compte pas pour une clôture normale. S'il ne manque que ces photos, l'animateur peut clôturer quand même : la séance ne passe pas par la file des revues et attend la décision d'un modérateur. L'heure qui fait foi reste celle du serveur. |
| DEC-099 | Comptes neufs et clôture (**tranché par le porteur**) | Une présence d'un compte créé moins de 24 h avant la séance compte pour les 5 présences de clôture (RG-SEA-07), mais pas pour le score du quartier (RG-SEA-06). Une séance inaugurale, où les habitants s'inscrivent le jour même, peut ainsi aboutir ; QR, GPS, photos et revue croisée restent les garde-fous. |
| DEC-100 | QR de présence | Code TOTP à 6 chiffres sur 30 s, calculé par le serveur, jamais journalisé ; périodes courante et précédente acceptées (moins de 60 s). Le QR est une adresse (`/pointer?e=<séance>&c=<code>`) : l'appareil photo du téléphone ouvre directement le pointage. 10 essais par personne et par séance sur 5 minutes. On peut pointer sans s'être inscrit, et le nombre de places ne bloque que l'inscription : la personne est physiquement là. |
| DEC-101 | Pointage hors ligne | File locale (IndexedDB) pour les présences et les photos de séance, envoyée au retour du réseau avec nouvel essai progressif (30 s à 15 min). Le serveur vérifie le code à l'heure déclarée, dans la fenêtre de la séance et dans les 24 h (2 minutes de tolérance sur l'horloge). Une présence hors ligne peut arriver après la clôture ou la validation. Un service worker ouvre l'application sans réseau (production) ; la page de pointage n'exige donc pas de session au routage. |
| DEC-102 | Compression des photos (B14 et B8) | B14 demande du WebP sur le téléphone, mais une recompression efface la date et la position dont B8 a besoin. Une photo JPEG est donc allégée en JPEG (1 600 px, qualité 0,7) en gardant son bloc EXIF, orientation remise à « normale » ; les autres formats passent en WebP. Le serveur publie ensuite un WebP sans métadonnées. |
| DEC-103 | Séances comptées | Quartier ouvert (RG-QRT-04), créée 24 h avant le début, 3 au plus par semaine du lundi au dimanche à Niamey. Recalculé si l'horaire change, à partir de la date de création d'origine. |
| DEC-104 | File des revues | Une seule revue en cours par évaluateur, réservée 24 h. Un évaluateur ne voit ni son quartier, ni le quartier de sa dernière revue, ni une séance à laquelle il a participé. Tous les évaluateurs éligibles de la commune sont prévenus à la clôture et lors d'une seconde revue : aucun champ « volontaire » n'existe, prendre une séance est l'acte volontaire. Une séance sans décision 72 h après la clôture, y compris en attente d'une seconde revue, part chez le modérateur. |
| DEC-105 | Modération | Action « Trancher » du back-office, réservée aux modérateurs et administrateurs, pour les séances sans revue, contradictoires ou avec photos en retard. Motif obligatoire, note de propreté obligatoire pour valider ; la décision est inscrite comme une revue et au journal d'audit. Le reste de la fiche (statut, dates, lieu) est en lecture seule. |
| DEC-106 | Rappels | La veille à partir de 18 h, puis 1 h avant, une seule fois chacun ; un changement d'horaire les réinitialise. Entre 21 h et 7 h, le rappel reste dans l'application, sans SMS (A9). |
| DEC-107 | Photo loin du lieu (B8) | Une photo dont la position est à plus de 500 m du lieu marque la séance « photo loin du lieu », visible et filtrable au back-office, sans rejet automatique. |
| DEC-108 | Bibliothèques et performance | `jsqr` 1.4.0 (Apache-2.0, chargé seulement pour scanner), `qrcode-generator` 2.0.4 (MIT) et `@angular/service-worker`. Le service worker est enregistré sans son module Angular et la file hors ligne chargée à part, pour tenir le budget initial. Le contrôle B14 ne compte plus les fichiers du service worker, qui ne sont pas du JavaScript de l'application. Assertions Playwright à 15 s en local (WSL sous charge). |
| DEC-109 | Jetons et horloge | Le contrôle de la date d'émission (`iat`) des jetons est retiré ; l'expiration reste contrôlée. L'horloge de WSL a reculé de 2,5 s pendant les essais : des jetons tout neufs étaient refusés (401 aléatoires). Deux serveurs légèrement décalés en production auraient produit le même effet juste après une connexion. |
| DEC-110 | SMS de fin de projet | Le titre du projet s'adapte à la place disponible pour que le lien reste entier dans les 160 caractères (A9). |

Points ouverts de l'étape 8 :
- Une séance jamais clôturée reste « en cours » : la spécification ne prévoit pas de délai.
- Points gagnés (inscription, présence, revue) : étape 10. Lien entre une séance et les signalements résolus (SEA-10) : étape 9.
- La caméra exige HTTPS (ou localhost) : sur un téléphone en Wi-Fi local, utiliser la saisie du code. Permissions Android de la caméra et de la position : étape 15.
- B14 reste à compléter : brouillons locaux des formulaires et mode « économie de données ».

## Page d'accueil — décision du 23 novembre 2026

| ID | Sujet | Choix et raison |
| --- | --- | --- |
| DEC-111 | Page d'accueil du premier lancement (**demandée par le porteur**) | Elle précède les trois écrans de présentation, sur le modèle d'une capture fournie : photo en noir et blanc d'une main tenant l'application en couleurs, titre, texte court, gros bouton. Elle reprend le choix de la langue (A11.2, principe 9), qui n'est donc plus un écran du carrousel. La photo, fournie par le porteur, est servie en WebP de 23 Kio ou 47 Kio selon l'écran (A12) et n'est téléchargée qu'au premier lancement. |

## Chat de quartier — décision du 23 novembre 2026

| ID | Sujet | Choix et raison |
| --- | --- | --- |
| DEC-112 | Chat public par quartier (**tranché par le porteur**) | Ajouté **après le MVP** ; rien n'est développé avant la fin de l'étape 15. La demande va à l'encontre de la parade « pas de messagerie libre » (A18) et touche à l'exclusion des contenus partisans (A5) : ces deux sections seront à ajuster quand la fonctionnalité sera cadrée. |

Points ouverts du chat de quartier, à trancher avant son développement :
- Forme proposée, non validée : mur de discussion sans temps réel, écriture réservée aux membres à résidence vérifiée, lecture publique, limite de messages par jour, signalement, masquage automatique et décision d'un modérateur.
- Règles de publication et responsabilité sur les propos hébergés, à faire valider par le juriste.
- Équipe de modération disponible au quotidien.

## Signalements — décisions du 25 novembre 2026 (étape 9)

| ID | Sujet | Choix et raison |
| --- | --- | --- |
| DEC-113 | Blocage après abus (**RG-SIG-06, tranché par le porteur**) | 3 rejets pour abus bloquent 30 jours la création de signalements ; le compte repart ensuite de zéro, et 3 nouveaux rejets rebloquent. Seul le rejet « abus » compte : « personne ou plaque visible » (RG-SIG-02) et « hors sujet ou inexact » retirent le signalement sans pénaliser l'auteur. Le blocage se déduit des rejets inscrits, sans donnée à part. |
| DEC-114 | Résolution par une séance (**SEA-10, tranché par le porteur**) | L'animateur choisit les signalements de son quartier que la séance va traiter, tant qu'elle est prévue ou en cours ; ils passent « en cours ». Séance validée : ils sont résolus, ses photos « après », déjà vérifiées par la revue, font preuve (CA-SIG-02), et le résolveur inscrit est l'animateur de la séance. Séance rejetée ou annulée : ils redeviennent « confirmés » ou « ouverts ». Le champ `resolved_by_event` désigne la séance qui traite, puis qui a résolu. |
| DEC-115 | Auteur (**tranché par le porteur**) | Jamais affiché publiquement : seuls l'auteur lui-même et les modérateurs (back-office) le voient. Moins de risques de représailles entre voisins. |
| DEC-116 | Confirmation (**tranché par le porteur**) | « Moi aussi » exige d'être à moins de 500 m du lieu (position du téléphone vérifiée par le serveur) : on confirme ce qu'on voit, et 3 confirmations entre amis à distance ne rapportent ni points ni classement. Hors ligne, la position du moment de la confirmation est gardée et envoyée plus tard. |
| DEC-117 | Publication (SIG-01, B16) | Un signalement devient public quand sa photo obligatoire est vérifiée (même contrôle « photo déjà utilisée » qu'à l'étape 7). Avant, seuls l'auteur et les modérateurs le voient, et l'auteur peut renvoyer sa photo. Une photo prise à plus de 500 m du lieu est signalée au modérateur, sans rejet (B8). Les signalements déjà en base (démonstration, reprise de l'ancienne version) sont publiés par la migration. |
| DEC-118 | Quartier du signalement (RG-SIG-01) | Le polygone qui contient le lieu ; sans polygone, le quartier dont le centre est à moins de 1,5 km (même règle que RG-QRT-03) ; sinon refus « hors des quartiers référencés ». |
| DEC-119 | Limite quotidienne (RG-SIG-04) | Comptée en base sur la journée de Niamey, sous verrou de l'auteur : exacte, contrairement à une fenêtre Redis qui compterait aussi les envois refusés. Écart technique assumé avec B13. |
| DEC-120 | Envoi rejoué (B14) | L'en-tête `Idempotency-Key` est facultatif à la création (pas d'argent en jeu) ; l'application l'envoie toujours, pour qu'un envoi rejoué hors ligne rende le même signalement. |
| DEC-121 | Modération | Actions du back-office « Rejeter le signalement » (type et motif) et « Marquer comme doublon » (signalement d'origine), réservées aux modérateurs et administrateurs. Un rejet retire les versions publiques des photos ; les originaux restent privés pour la modération, et leur empreinte empêche de les réutiliser. La détection automatique des doublons proches reste en V2 (SIG-06). |
| DEC-122 | Notifications (A9) | « Signalement confirmé » et « signalement résolu » dans l'application, pour l'auteur et les confirmateurs. Aucun message au rejet, qui n'est pas dans la matrice A9 : l'auteur voit le motif sur la page du signalement. |
| DEC-123 | Description | Facultative : SIG-01 n'exige que la photo et la position, et une partie des habitants lit peu (A12). |
| DEC-124 | Carte (QRT-07, SIG-04) | Couche des signalements affichée par défaut, chargée pour la zone visible (200 au plus), sans les résolus sauf demande ; couleurs de la charte par statut ; toucher un point ouvre sa fiche. Liste filtrable par état, catégorie et quartier sur `/signalements`. |
| DEC-125 | Choix en deux colonnes (A11.2) | Sur un écran de 375 px, les cartes de catégorie et de type de séance débordaient à droite : deux colonnes qui ne dépassent jamais, et un mot long passe à la ligne. |

Points ouverts de l'étape 9 :
- Points gagnés (+10, +15, +2) et indicateur « Résolution » du classement : étape 10.
- Détection automatique des doublons proches (SIG-06) et export pour les mairies (SIG-07) : V2.
- Signalements de l'ancienne version : reprise à l'étape 14.
