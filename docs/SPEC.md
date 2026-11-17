# eCitoyen Niger — Cahier des charges et spécifications

**Version 2.0 — 17 novembre 2026**

Plateforme citoyenne où chaque quartier devient une communauté qui finance, organise et améliore elle-même son cadre de vie, en toute transparence.

---

## Sommaire

- **Partie 0** — Mode d'emploi pour le développeur (Codex)
- **Partie A** — Cahier des charges (le quoi et le pourquoi)
  - A1 Fiche projet · A2 Contexte · A3 Vision et principes · A4 Objectifs et indicateurs · A5 Périmètre · A6 Parties prenantes et personas · A7 Rôles et permissions · A8 Exigences fonctionnelles · A9 Notifications · A10 Exigences non fonctionnelles · A11 Expérience utilisateur et écrans · A12 Contraintes · A13 Cadre légal · A14 Modèle économique · A15 Organisation · A16 Planning · A17 Budget · A18 Risques · A19 Lancement · A20 Recette · A21 Maintenance et support · A22 Livrables · A23 Glossaire
- **Partie B** — Spécifications techniques (le comment)
  - B1 Choix techniques · B2 Architecture · B3 Organisation du code · B4 Modèle de données · B5 Registre comptable · B6 Paiements · B7 Authentification · B8 Séances et anti-triche · B9 Algorithme du classement · B10 API · B11 Tâches planifiées · B12 Événements internes · B13 Sécurité · B14 Performance et hors ligne · B15 Multilingue · B16 Fichiers et images · B17 Journalisation et supervision · B18 Migration MySQL → PostgreSQL · B19 Environnements et déploiement · B20 Tests · B21 Données de démarrage · B22 Plan d'implémentation · B23 Règles impératives (AGENTS.md)

---

# PARTIE 0 — Mode d'emploi pour le développeur (Codex)

1. Ce document est la **source de vérité unique** du projet. Il décrit ce qu'il faut construire et comment. Toi, tu écris le code.
2. Les choix techniques sont **déjà faits** (partie B). Ne pas les remplacer par d'autres outils.
3. Si un détail n'est pas précisé : prendre la solution **la plus simple** qui respecte les principes (§ A3), et l'écrire dans `docs/decisions.md` (date, sujet, choix, raison).
4. Si deux passages se contredisent ou si une règle paraît impossible : **s'arrêter et poser la question** au lieu d'inventer.
5. Suivre l'ordre du plan d'implémentation (§ B22). Une étape = une branche = une demande de fusion (PR).
6. À la fin de chaque étape : résumé de ce qui a été fait, comment le tester, points ouverts, puis **stop** jusqu'à validation du porteur de projet.
7. Les règles impératives (§ B23) sont à recopier dans `AGENTS.md` à la racine du dépôt dès l'étape 1.
8. Noms techniques (modèles, champs, routes, variables) en **anglais**. Interface utilisateur en **français, haoussa et zarma**. Documentation en **français**.
9. Chaque exigence porte un identifiant (ex. `DON-04`) et chaque règle de gestion aussi (ex. `RG-DON-03`). Les citer dans les commits, les tests et les PR.
10. Légende des priorités : **MVP** = indispensable pour la première mise en ligne · **V2** = version suivante · **V3** = plus tard. Ne pas développer de V2/V3 avant la fin du MVP.

---

# PARTIE A — CAHIER DES CHARGES

## A1. Fiche projet

| Élément | Valeur |
|---|---|
| Nom | eCitoyen Niger |
| Slogan (proposition) | « Notre quartier, notre affaire. » |
| Nature | Plateforme web et mobile : application citoyenne (PWA + application Android) et back-office |
| Porteur | Mahamadou, fondateur. Structure juridique à créer : association « eCitoyen Niger » (§ A13) |
| Zone pilote | Niamey (communes Niamey I à V), puis les autres villes du Niger |
| Publics | Habitants, diaspora, associations de jeunes (fadas, samarias), chefs de quartier, mairies, entreprises |
| Existant | Une première version d'eCitoyen existe avec une base MySQL. Elle sera analysée, puis ses données migrées vers PostgreSQL (§ B18) |
| Langues | Français, haoussa, zarma |
| Monnaie | Franc CFA (XOF), montants entiers, sans centimes |

## A2. Contexte et problématique

**Constat**
- Beaucoup de quartiers souffrent d'insalubrité : dépôts d'ordures sauvages, caniveaux bouchés, sachets plastiques, éclairage public défaillant. En saison des pluies, les caniveaux bouchés aggravent les inondations.
- Les moyens publics ne couvrent pas tous les besoins, et les habitants attendent souvent une intervention de l'État ou de la mairie.
- Il existe pourtant une vraie culture de l'action collective : fadas, samarias, associations de jeunes, cotisations de quartier, journées de salubrité.

**Ce qui bloque aujourd'hui**
- L'argent collecté de main à main est **opaque** : personne ne sait exactement combien a été collecté ni comment il a été dépensé. La méfiance s'installe et les cotisations s'arrêtent.
- Les actions ne sont **pas suivies** : pas de preuve, pas d'historique, pas de mémoire collective.
- La **motivation retombe** après une ou deux séances, faute de reconnaissance et d'objectif commun.
- La **diaspora** et les **entreprises** qui voudraient aider n'ont aucun moyen simple et fiable de le faire.

**Opportunité** : le mobile money est très répandu au Niger. Il permet de collecter et de payer sans espèces, avec une trace de chaque transaction.

**Problématique** : comment permettre aux habitants d'un quartier de financer et d'organiser eux-mêmes l'amélioration de leur cadre de vie, de façon **transparente**, **motivante** et **durable**, sans dépendre de l'administration ?

## A3. Vision et principes

**Vision** : chaque quartier du Niger a son coffre, ses volontaires et ses résultats visibles par tous ; les quartiers se tirent mutuellement vers le haut grâce à une compétition saine.

**Principes non négociables** (toute décision de conception doit les respecter) :

1. **Transparence totale** — chaque franc entrant ou sortant est public, justifié par une preuve, et ne peut jamais être effacé ni modifié.
2. **Zéro paperasse pour le citoyen** — inscription avec un numéro de téléphone et un code SMS ; un don en moins d'une minute.
3. **Contrôle par la communauté, pas par l'administration** — double validation des dépenses, votes, preuves photo, contrôle croisé entre quartiers.
4. **Compétition équitable** — le classement récompense l'engagement des habitants, jamais la richesse d'un quartier.
5. **Pensé pour le Niger** — mobile money, connexions lentes et coupures, téléphones Android d'entrée de gamme, utilisateurs peu à l'aise à l'écrit, trois langues.
6. **Neutralité** — la plateforme est apolitique et non confessionnelle. Elle ne sert à aucune campagne, aucun parti, aucune propagande.
7. **Protection des personnes** — on expose les chiffres et les preuves, jamais la vie privée des habitants.

## A4. Objectifs et indicateurs de réussite

**Objectif général** : donner aux quartiers un outil simple et digne de confiance pour financer et organiser leur propre développement.

**Objectifs spécifiques**
1. Rendre chaque collecte et chaque dépense vérifiable par n'importe qui.
2. Augmenter le nombre et la régularité des séances de salubrité.
3. Faire remonter et résoudre les problèmes du quartier (signalements).
4. Créer une émulation entre quartiers grâce au classement.
5. Ouvrir la contribution à la diaspora et aux entreprises.

**Indicateurs du pilote** (6 mois après la mise en ligne — cibles proposées, à ajuster) :

| Indicateur | Cible |
|---|---|
| Quartiers actifs (≥ 10 membres et ≥ 1 séance validée dans le mois) | 10 |
| Utilisateurs inscrits | 3 000 |
| Séances validées (cumul) | 60 |
| Signalements résolus (cumul) | 150 |
| Donateurs uniques (cumul) | 800 |
| Dépenses justifiées dans le délai de 7 jours | 100 % |
| Délai moyen de justification d'une dépense | < 4 jours |
| Taux de succès des paiements initiés | > 95 % |
| Disponibilité de la plateforme | ≥ 99,5 % |
| Note moyenne des utilisateurs (enquête in-app) | ≥ 4 / 5 |

## A5. Périmètre

**Inclus**
- Application citoyenne (PWA installable + application Android) et back-office d'administration.
- Gestion des quartiers, adhésions, rôles locaux (animateurs, trésoriers).
- Coffres de quartier, dons (mobile money, carte, espèces encadrées), dépenses contrôlées, registre public.
- Projets avec budget, séances de salubrité, signalements, votes.
- Classement des quartiers par saisons, points et badges individuels.
- Notifications SMS, push et in-app.
- Partenaires (entreprises, mairies, ONG) et sponsoring (V2).
- Migration des données de l'ancienne version MySQL.

**Exclus** (la plateforme ne fera pas)
- Collectes au profit de personnes privées (frais médicaux, funérailles, mariages…).
- Prêts, microcrédit, tontines, versement d'argent aux citoyens.
- Contenus politiques, religieux ou communautaires partisans.
- Gestion de services publics (eau, électricité, état civil).
- Messagerie privée entre utilisateurs (trop lourde à modérer).
- Commerce ou petites annonces.

## A6. Parties prenantes et personas

**Parties prenantes**

| Acteur | Attente principale | Rôle dans la plateforme |
|---|---|---|
| Habitants | Un quartier propre, savoir où va l'argent | Citoyens, membres, donateurs |
| Jeunes des fadas et samarias | Organiser des actions utiles et être reconnus | Animateurs, volontaires |
| Personnes de confiance du quartier | Prouver leur intégrité | Trésoriers |
| Chefs de quartier | Un quartier valorisé, être associés | Partenaires locaux (informés, consultés) |
| Mairies | Données sur les problèmes du terrain | Partenaires (V2) |
| Diaspora | Aider son quartier d'origine et voir le résultat | Donateurs à distance |
| Entreprises | Actions RSE visibles et mesurables | Partenaires, sponsors (V2) |
| Agrégateur de paiement | Volume de transactions | Fournisseur |
| Opérateurs télécom | SMS, mobile money | Fournisseurs |
| HAPDP | Respect de la loi sur les données personnelles | Autorité de contrôle |
| Équipe eCitoyen | Une plateforme utile, sûre et durable | Administrateurs, modérateurs |

**Personas** (fictifs, pour guider les choix d'interface)

1. **Aïcha, 34 ans, commerçante à Talladjé** — Android d'entrée de gamme, Airtel Money, lit difficilement le français, parle haoussa. *Besoin* : donner en trois gestes, voir en image où va l'argent, interface en haoussa avec des icônes claires.
2. **Ibrahim, 22 ans, étudiant, membre d'une fada à Yantala** — très connecté, actif sur WhatsApp. *Besoin* : organiser des séances, mobiliser ses amis, voir son quartier grimper au classement.
3. **Moussa, 45 ans, commerçant respecté de Lazaret** — devient trésorier. *Besoin* : valider les dépenses simplement depuis son téléphone et prouver son honnêteté.
4. **Fatouma, 38 ans, infirmière en France, originaire de Boukoki** — paie par carte. *Besoin* : donner à son quartier d'origine et suivre l'avancement à distance, en confiance.
5. **Mme Garba, responsable RSE d'une entreprise de Niamey** — *Besoin* : sponsoriser plusieurs quartiers, obtenir un rapport d'impact chiffré et illustré.

## A7. Rôles et permissions

**Définition des rôles**

| Rôle | Portée | Comment on l'obtient |
|---|---|---|
| Visiteur | Public | Aucun compte |
| Citoyen | Plateforme | Inscription par téléphone + OTP |
| Membre | Son quartier de résidence | Adhésion à un quartier |
| Membre vérifié | Son quartier de résidence | Vérification de résidence (RG-QRT-03) |
| Animateur | Son quartier | Élu par les membres (V2) ; au MVP, désigné par un modérateur |
| Trésorier | Son quartier | Élu (V2) ; au MVP, désigné par un modérateur. Doit être membre vérifié |
| Évaluateur | Autres quartiers de sa commune | Tout membre vérifié depuis ≥ 30 jours, volontaire |
| Partenaire | Ses sponsorings | Compte créé par un admin (V2) |
| Modérateur | Plateforme | Désigné par un admin |
| Administrateur | Plateforme | Équipe eCitoyen |

**Matrice des permissions** (✓ = autorisé ; « propre q. » = uniquement dans son quartier de résidence)

| Action | Visiteur | Citoyen | Membre | Animateur | Trésorier | Modérateur | Admin |
|---|---|---|---|---|---|---|---|
| Voir quartiers, classement, registre, dépenses, projets | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Faire un don | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Signaler un problème, confirmer un signalement | | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| S'inscrire à une séance, pointer sa présence | | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Suivre un quartier | | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Voter (dépense, projet, élection) | | | vérifié, propre q. | vérifié, propre q. | vérifié, propre q. | | |
| Évaluer une séance d'un autre quartier | | | vérifié, ≥ 30 j | vérifié, ≥ 30 j | vérifié, ≥ 30 j | ✓ | ✓ |
| Créer / gérer séances et projets | | | | propre q. | | | |
| Afficher le QR de présence, clôturer une séance | | | | propre q. | | ✓ | |
| Résoudre un signalement | | | | propre q. | | ✓ | |
| Demander une dépense | | | | propre q. | propre q. | | |
| Valider / refuser une dépense, allouer à un projet | | | | | propre q., jamais la sienne | | |
| Enregistrer un don en espèces (V2) | | | | | propre q. | | |
| Désigner animateurs et trésoriers (MVP) | | | | | | ✓ | ✓ |
| Modérer (contenus, séances, signalements, dépenses) | | | | | | ✓ | ✓ |
| Geler / dégeler un coffre | | | | | | ✓ | ✓ |
| Rembourser un don, écriture d'ajustement | | | | | | | ✓ |
| Gérer quartiers, saisons, paramètres, utilisateurs | | | | | | | ✓ |

Règles transverses des rôles :
- **RG-ROL-01** Une personne a au plus un rôle local (membre, animateur ou trésorier) et uniquement dans son quartier de résidence.
- **RG-ROL-02** Par quartier : 1 à 5 animateurs, 2 à 3 trésoriers.
- **RG-ROL-03** Mandat d'animateur et de trésorier : 6 mois, renouvelable. À l'échéance sans réélection, le rôle redevient « membre ».
- **RG-ROL-04** Un trésorier ne valide jamais une dépense qu'il a lui-même demandée.
- **RG-ROL-05** Les noms des animateurs et trésoriers sont publics (responsabilité). Les noms des simples membres ne le sont jamais (seul leur nombre est affiché).
- **RG-ROL-06** Les comptes du staff (modérateurs, admins) se connectent au back-office avec mot de passe + double authentification.

## A8. Exigences fonctionnelles

Chaque module contient : les exigences (avec priorité), les règles de gestion (RG) et les critères d'acceptation (CA) qui serviront à la recette.

### A8.1 Module AUTH — Comptes et authentification

| ID | Exigence | Priorité |
|---|---|---|
| AUTH-01 | Inscription avec un numéro de téléphone et un code OTP reçu par SMS. Pas d'e-mail ni de mot de passe pour les citoyens | MVP |
| AUTH-02 | Connexion avec numéro + OTP | MVP |
| AUTH-03 | Profil : nom complet, photo (facultative), langue, quartier de résidence, points, badges | MVP |
| AUTH-04 | Numéros étrangers acceptés (diaspora), au format international | MVP |
| AUTH-05 | Déconnexion ; liste des appareils connectés et révocation d'un appareil | V2 |
| AUTH-06 | Code PIN à 4 chiffres pour se reconnecter sans SMS sur un appareil déjà connu | V2 |
| AUTH-07 | Suppression de compte (anonymisation) et export de mes données | V2 |
| AUTH-08 | Connexion du staff au back-office par mot de passe + double authentification (application TOTP) | MVP |

Règles de gestion
- **RG-AUTH-01** Tout numéro est normalisé au format international E.164 avant traitement (Niger : +227 suivi de 8 chiffres).
- **RG-AUTH-02** Code OTP : 6 chiffres, valable 5 minutes, 5 essais maximum, usage unique.
- **RG-AUTH-03** Limites d'envoi : 3 SMS par numéro par 15 minutes ; 10 demandes par adresse IP par heure.
- **RG-AUTH-04** Le code n'est jamais stocké en clair ni écrit dans les journaux.
- **RG-AUTH-05** Session : jeton d'accès de 15 minutes ; jeton de rafraîchissement de 30 jours, remplacé à chaque utilisation. Si un ancien jeton de rafraîchissement est réutilisé, toutes les sessions de l'utilisateur sont révoquées (vol probable).
- **RG-AUTH-06** Un compte suspendu peut consulter mais ne peut faire aucune action d'écriture ; un message explique pourquoi.
- **RG-AUTH-07** Suppression de compte : le nom devient « Utilisateur supprimé », le numéro est remplacé par une empreinte irréversible, la photo est effacée. Les dons et écritures comptables restent (anonymisés), car le registre ne s'efface jamais.
- **RG-AUTH-08** Les actions sensibles (valider une dépense, allouer des fonds, changer un rôle) demandent un nouvel OTP de confirmation.

Critères d'acceptation
- **CA-AUTH-01** Un nouvel utilisateur s'inscrit et arrive sur l'accueil en moins de 60 secondes (hors délai de réception du SMS).
- **CA-AUTH-02** Un 6e essai de code est refusé, même avec le bon code.
- **CA-AUTH-03** La réutilisation d'un jeton de rafraîchissement déjà utilisé déconnecte tous les appareils de l'utilisateur.
- **CA-AUTH-04** Aucun code OTP n'apparaît dans les journaux applicatifs.

### A8.2 Module QRT — Quartiers, adhésion et carte

| ID | Exigence | Priorité |
|---|---|---|
| QRT-01 | Référentiel Région > Commune > Quartier | MVP |
| QRT-02 | Liste et recherche des quartiers (par nom, par commune) | MVP |
| QRT-03 | Détection du quartier à partir de la position GPS | MVP |
| QRT-04 | Adhésion à un quartier de résidence (un seul) | MVP |
| QRT-05 | Suivre d'autres quartiers, sans droit de vote | MVP |
| QRT-06 | Page quartier : solde du coffre, nombre de membres, animateurs et trésoriers, séances, projets, signalements, rang, badges, indicateurs de confiance, fil d'activité | MVP |
| QRT-07 | Carte interactive : quartiers colorés selon leur score, signalements, séances à venir | MVP |
| QRT-08 | Vérification de résidence (GPS, parrainage ou modérateur) | MVP |
| QRT-09 | Import et dessin des limites des quartiers dans le back-office | MVP |
| QRT-10 | Ouverture d'un quartier par un modérateur (quand les rôles minimum sont en place) | MVP |
| QRT-11 | Proposition d'un nouveau quartier par un citoyen, validée par un modérateur | V2 |

Règles de gestion
- **RG-QRT-01** Détection : si la position est dans le polygone d'un quartier, ce quartier est proposé ; sinon, le quartier dont le centre est le plus proche à moins de 1,5 km ; sinon, la liste de la commune.
- **RG-QRT-02** Un utilisateur a 0 ou 1 quartier de résidence. Changement autorisé une fois par saison. À chaque changement, il perd son rôle local et son statut vérifié.
- **RG-QRT-03** Statut « vérifié » obtenu par l'un de ces moyens : position GPS dans le quartier (dans le polygone, ou à moins de 1,5 km du centre s'il n'y a pas de polygone) ; parrainage par 2 membres vérifiés du même quartier ; décision d'un modérateur.
- **RG-QRT-04** Un quartier est dans l'un de ces états : **en constitution** (on peut adhérer, pas d'argent) ou **ouvert** (dons, dépenses, séances comptées). Passage à « ouvert » par un modérateur quand le quartier a au moins 1 animateur et 2 trésoriers.
- **RG-QRT-05** Un quartier peut être **gelé** par un modérateur (enquête) : dons acceptés, dépenses bloquées, bandeau visible sur la page.
- **RG-QRT-06** Les noms des membres ne sont jamais listés publiquement ; seul leur nombre est affiché.

Critères d'acceptation
- **CA-QRT-01** Une position située dans le polygone de Lazaret propose Lazaret.
- **CA-QRT-02** Un deuxième changement de quartier dans la même saison est refusé avec un message clair.
- **CA-QRT-03** Un don vers un quartier « en constitution » est refusé et l'utilisateur en comprend la raison.

### A8.3 Module DON — Coffre et dons

| ID | Exigence | Priorité |
|---|---|---|
| DON-01 | Un coffre par quartier ; un sous-compte par projet | MVP |
| DON-02 | Don vers un quartier ou vers un projet, avec ou sans compte | MVP |
| DON-03 | Moyens de paiement : Airtel Money, Moov Money, Zamani Cash, carte Visa/Mastercard | MVP |
| DON-04 | Montants suggérés (500, 1 000, 2 000, 5 000 FCFA) + montant libre | MVP |
| DON-05 | Don anonyme possible | MVP |
| DON-06 | Option « je couvre les frais de paiement » | MVP |
| DON-07 | Reçu par SMS + reçu en ligne avec lien vers la ligne du registre public | MVP |
| DON-08 | Historique de mes dons | MVP |
| DON-09 | Contribution volontaire optionnelle au fonctionnement de la plateforme lors d'un don | MVP |
| DON-10 | Remboursement d'un don par un administrateur (erreur, fraude) | MVP |
| DON-11 | Message d'encouragement avec le don (140 caractères, modéré) | V2 |
| DON-12 | Dons en espèces enregistrés par un trésorier | V2 |
| DON-13 | Rappel mensuel de don (le donateur choisit le montant et le jour) | V2 |
| DON-14 | Objectif mensuel du quartier avec barre de progression | V2 |
| DON-15 | Don d'un partenaire avec reçu nominatif, et doublement des dons (§ A8.13) | V2 |

Règles de gestion
- **RG-DON-01** Montants en FCFA entiers. Minimum 100 FCFA, maximum 1 000 000 FCFA par don (paramétrable).
- **RG-DON-02** Un don n'est crédité qu'après confirmation **vérifiée auprès de l'agrégateur** (jamais sur la seule foi d'une notification reçue).
- **RG-DON-03** Don vers un projet seulement si le projet est « en collecte » ou « en cours ». Sinon le don est refusé et le coffre du quartier est proposé à la place.
- **RG-DON-04** Don refusé vers un quartier « en constitution ».
- **RG-DON-05** Affichage public d'un don : montant, date, nom masqué (initiale du prénom + 3 étoiles, initiale du nom + 3 étoiles, ex. « A*** M*** ») ou « Anonyme ». Le numéro de téléphone n'est jamais affiché.
- **RG-DON-06** Les frais de paiement sont déduits du don (le coffre reçoit le net), sauf si le donateur coche « je couvre les frais » : il paie alors le montant + les frais.
- **RG-DON-07** Un même clic répété (ou une même requête renvoyée) ne crée jamais deux dons : chaque tentative porte une clé d'unicité.
- **RG-DON-08** Paiement en attente plus de 30 minutes sans réponse : le don passe « expiré ».
- **RG-DON-09** Contribution plateforme (DON-09) : facultative, décochée par défaut, montant au choix (suggestions 100 / 200 / 500 FCFA), créditée sur le compte « plateforme », affichée séparément.
- **RG-DON-10** Remboursement : réservé aux admins, motif obligatoire, écriture inverse publique dans le registre, SMS au donateur.
- **RG-DON-11** Dons en espèces (V2) : saisis par un trésorier ; le donateur reçoit un SMS avec un lien de confirmation valable 48 h, sinon le don est annulé. Les espèces sont déposées sur le compte de la plateforme sous 72 h, sinon le coffre est gelé et un modérateur est alerté. Plafond : 50 000 FCFA par don en espèces.

Critères d'acceptation
- **CA-DON-01** Un don de 1 000 FCFA (paiement simulé) apparaît dans le registre public du quartier moins de 10 secondes après la confirmation.
- **CA-DON-02** Deux confirmations identiques de l'agrégateur ne créditent le coffre qu'une seule fois.
- **CA-DON-03** Un double clic sur « Payer » ne crée qu'un seul don.
- **CA-DON-04** Le reçu SMS indique le montant, le quartier et une référence courte.

### A8.4 Module DEP — Dépenses (le cœur de la confiance)

| ID | Exigence | Priorité |
|---|---|---|
| DEP-01 | Demande de dépense : objet, montant, fournisseur (nom, téléphone), photo du devis, projet lié (facultatif) | MVP |
| DEP-02 | Double validation par 2 trésoriers différents du demandeur, chacune confirmée par OTP | MVP |
| DEP-03 | Vote des membres vérifiés si le montant atteint le seuil (100 000 FCFA par défaut) | MVP |
| DEP-04 | Paiement direct au fournisseur par mobile money | MVP |
| DEP-05 | Retrait en espèces (exception) avec motif | MVP |
| DEP-06 | Justificatifs obligatoires sous 7 jours : photo de la facture + photo du résultat ou du matériel | MVP |
| DEP-07 | Dépense non justifiée à temps : passage en « signalée », blocage des nouvelles dépenses, alerte aux membres | MVP |
| DEP-08 | Liste publique des dépenses avec leurs preuves et l'historique des validations | MVP |
| DEP-09 | Gel / dégel d'un coffre par un modérateur | MVP |
| DEP-10 | Contestation d'une dépense par un membre vérifié → file de modération | V2 |

Cycle de vie d'une dépense

| Statut | Signification | Passage suivant |
|---|---|---|
| En attente de validation | Créée, attend 2 validations | → Approuvée (2 validations, + vote gagné si seuil) ; → Refusée ; → Expirée (7 jours) |
| Approuvée | Prête à être payée | → Payée (paiement confirmé) ; → Échec de paiement (nouvel essai possible) |
| Payée | Argent sorti, justificatifs attendus | → Justifiée ; → Signalée (délai dépassé) |
| Justifiée | Preuves déposées | état final |
| Signalée | Preuves manquantes après 7 jours | → Justifiée (preuves déposées + accord modérateur) |
| Refusée / Expirée | Abandonnée | état final (une nouvelle demande peut être créée) |

Règles de gestion
- **RG-DEP-01** Le montant doit être couvert par le solde disponible (coffre ou projet) à la création **et** au moment du paiement.
- **RG-DEP-02** Deux validations de trésoriers distincts, différents du demandeur. Un refus motivé d'un trésorier refuse la demande ; le demandeur peut en créer une nouvelle corrigée.
- **RG-DEP-03** Sans les validations nécessaires sous 7 jours, la demande expire.
- **RG-DEP-04** Vote (si montant ≥ seuil) : ouvert 48 h après les 2 validations ; majorité simple des votants ; quorum = 10 % des membres vérifiés, avec un minimum de 5 votants. Quorum non atteint = refus.
- **RG-DEP-05** Au-delà de 50 000 FCFA, le paiement direct au fournisseur est obligatoire (pas d'espèces). Les retraits en espèces sont plafonnés à 50 000 FCFA par mois et par quartier.
- **RG-DEP-06** Le fournisseur ne peut pas être un trésorier ou un animateur du quartier (vérification par numéro de téléphone) : conflit d'intérêts.
- **RG-DEP-07** Coffre gelé, ou dépense « signalée » en cours dans le quartier → aucune nouvelle dépense possible.
- **RG-DEP-08** Les justificatifs doivent être déposés par le demandeur ou un trésorier. Il faut au moins 1 photo de facture et 1 photo de résultat.
- **RG-DEP-09** Chaque action (création, validation, refus, vote, paiement, preuve, signalement) est journalisée et visible sur la fiche publique de la dépense.

Critères d'acceptation
- **CA-DEP-01** Un trésorier ne peut pas valider sa propre demande (bouton absent et refus côté serveur).
- **CA-DEP-02** Deux paiements lancés en même temps ne peuvent jamais rendre un coffre négatif.
- **CA-DEP-03** 7 jours après le paiement sans preuve, la dépense passe « signalée » automatiquement et les membres sont notifiés.
- **CA-DEP-04** Une dépense de 150 000 FCFA ne peut pas être payée avant la fin d'un vote gagné.

### A8.5 Module PRJ — Projets

| ID | Exigence | Priorité |
|---|---|---|
| PRJ-01 | Création par un animateur : titre, catégorie, description, photo, budget ligne par ligne, dates | MVP |
| PRJ-02 | Cycle : brouillon → en vote → en collecte → en cours → terminé ou annulé | MVP |
| PRJ-03 | Barre de progression (montant collecté / objectif) | MVP |
| PRJ-04 | Allocation de fonds du coffre vers le projet, validée par 2 trésoriers | MVP |
| PRJ-05 | Clôture avec photos avant/après ; le reliquat retourne au coffre | MVP |
| PRJ-06 | Actualités du projet (courts messages avec photos) | V2 |
| PRJ-07 | Budget participatif : vote de priorisation des projets en début de saison | V2 |

Catégories : Salubrité, Équipement, Éclairage, Eau, Voirie et caniveaux, Espace vert, Éducation, Autre.

Règles de gestion
- **RG-PRJ-01** L'objectif de collecte = somme des lignes du budget (quantité × prix unitaire).
- **RG-PRJ-02** Si l'objectif atteint le seuil de vote (100 000 FCFA), le projet passe obligatoirement par un vote des membres (mêmes règles que RG-DEP-04) avant la collecte.
- **RG-PRJ-03** Au maximum 3 projets en collecte en même temps par quartier.
- **RG-PRJ-04** Allocation coffre → projet : demandée par un trésorier, validée par un second trésorier (avec OTP).
- **RG-PRJ-05** Un projet ne peut passer « terminé » qu'avec au moins 2 photos « après ».
- **RG-PRJ-06** Annulation : par un animateur + validation d'un trésorier, motif obligatoire. Le reliquat retourne au coffre ; les donateurs du projet sont notifiés.

Critères d'acceptation
- **CA-PRJ-01** La modification d'une ligne de budget met à jour l'objectif.
- **CA-PRJ-02** À la clôture, le solde du sous-compte projet est à zéro et le reliquat apparaît dans le registre du coffre.

### A8.6 Module SEA — Séances de salubrité (et autres actions)

| ID | Exigence | Priorité |
|---|---|---|
| SEA-01 | Création par un animateur : type, titre, date et heure, durée, lieu (point sur la carte + adresse), nombre de places, matériel prévu | MVP |
| SEA-02 | Inscription et désinscription des citoyens | MVP |
| SEA-03 | Rappels la veille et 1 h avant | MVP |
| SEA-04 | Présence par QR code rotatif + contrôle GPS | MVP |
| SEA-05 | Présence enregistrée hors ligne, synchronisée plus tard | MVP |
| SEA-06 | Photos avant / après obligatoires | MVP |
| SEA-07 | Clôture par l'animateur | MVP |
| SEA-08 | Validation croisée par un évaluateur d'un autre quartier de la même commune | MVP |
| SEA-09 | File de modération : séances sans revue sous 72 h ou avec revues contradictoires | MVP |
| SEA-10 | Lier une séance aux signalements qu'elle a résolus | MVP |
| SEA-11 | Liste du matériel et volontaires qui en apportent | V2 |
| SEA-12 | Séances inter-quartiers et défis | V2 |

Types : Salubrité, Plantation, Réparation, Sensibilisation, Autre.

Cycle de vie : Planifiée → En cours (à l'heure de début) → Terminée (clôturée par l'animateur) → Validée ou Rejetée. Une séance planifiée peut être Annulée.

Règles de gestion
- **RG-SEA-01** Durée de 30 minutes à 8 heures. Pour compter au classement, la séance doit être créée au moins 24 h avant son début.
- **RG-SEA-02** Au plus 3 séances comptées par semaine et par quartier.
- **RG-SEA-03** QR de présence : code à 6 chiffres renouvelé toutes les 30 secondes, propre à la séance. Il n'est affiché qu'à l'animateur, de 30 minutes avant le début jusqu'à 1 heure après la fin. Le code de la fenêtre précédente reste accepté (tolérance de 30 s).
- **RG-SEA-04** Présence valide si : code correct, position GPS à moins de 300 m du lieu, une seule présence par personne et par séance.
- **RG-SEA-05** Présence hors ligne : le téléphone enregistre le code scanné, l'heure et la position ; la synchronisation doit avoir lieu dans les 24 h. Le serveur vérifie que le code était valide à l'heure déclarée et que cette heure est dans la fenêtre de la séance.
- **RG-SEA-06** Les comptes créés moins de 24 h avant la séance peuvent pointer, mais ne comptent pas dans le score du quartier.
- **RG-SEA-07** Clôture possible si : au moins 5 présences valides, au moins 2 photos « avant » et 2 photos « après » reçues pendant la fenêtre de la séance (de 1 h avant le début à 2 h après la fin, heure du serveur).
- **RG-SEA-08** Une photo quasi identique à une photo déjà enregistrée sur la plateforme est refusée (réutilisation).
- **RG-SEA-09** Évaluateur : membre vérifié depuis au moins 30 jours, d'un autre quartier de la même commune. Il prend une séance dans la file des revues et dispose de 24 h ; sinon elle retourne dans la file. Il ne peut pas évaluer deux fois de suite le même quartier.
- **RG-SEA-10** Revue : « valide » ou « invalide », note de propreté de 1 à 5, commentaire obligatoire si invalide. Une revue valide → séance validée. Une revue invalide → deuxième revue demandée ; si elle est aussi invalide → séance rejetée ; si les deux revues divergent → modérateur.
- **RG-SEA-11** Pas de revue sous 72 h après la clôture → file du modérateur.

Critères d'acceptation
- **CA-SEA-01** Un code QR vieux de plus de 60 secondes est refusé.
- **CA-SEA-02** Une présence pointée à 500 m du lieu est refusée.
- **CA-SEA-03** Une séance avec 4 présences ne peut pas être clôturée.
- **CA-SEA-04** Une photo déjà utilisée pour une autre séance est refusée.

### A8.7 Module SIG — Signalements citoyens

| ID | Exigence | Priorité |
|---|---|---|
| SIG-01 | Créer un signalement : catégorie, photo obligatoire, position GPS, description (280 caractères max) | MVP |
| SIG-02 | Confirmer un signalement existant (« moi aussi ») | MVP |
| SIG-03 | Suivre le statut : ouvert → confirmé → en cours → résolu (ou rejeté, doublon) | MVP |
| SIG-04 | Carte et liste filtrables (catégorie, statut, quartier) | MVP |
| SIG-05 | Résolution par une séance ou une action, avec photo « après » | MVP |
| SIG-06 | Détection des doublons proches | V2 |
| SIG-07 | Vue et export pour les mairies et partenaires | V2 |
| SIG-08 | Signalement par note vocale | V3 |

Catégories : Dépôt d'ordures, Caniveau bouché, Éclairage, Eau (fuite, stagnation), Voirie (nids-de-poule…), Autre.

Règles de gestion
- **RG-SIG-01** Le quartier du signalement est déterminé par sa position, pas par le quartier de l'auteur.
- **RG-SIG-02** On signale des **lieux et des équipements, jamais des personnes**. Photos montrant des visages reconnaissables ou des plaques d'immatriculation : rejetées par la modération.
- **RG-SIG-03** 3 confirmations d'utilisateurs différents (hors auteur) → statut « confirmé ».
- **RG-SIG-04** Au plus 10 signalements par utilisateur et par jour.
- **RG-SIG-05** Résolution par un animateur du quartier ou un modérateur, avec photo « après » obligatoire.
- **RG-SIG-06** Rejet pour abus par un modérateur. 3 rejets pour abus → l'auteur ne peut plus signaler pendant 30 jours.
- **RG-SIG-07** Doublon (V2) : même catégorie à moins de 50 m et moins de 7 jours → proposition de confirmer l'existant au lieu d'en créer un nouveau.

Critères d'acceptation
- **CA-SIG-01** La 3e confirmation fait passer le signalement à « confirmé ».
- **CA-SIG-02** Un signalement ne peut pas être résolu sans photo « après ».

### A8.8 Module CLA — Classement et saisons

| ID | Exigence | Priorité |
|---|---|---|
| CLA-01 | Saisons mensuelles automatiques (du 1er au dernier jour du mois, heure de Niamey) | MVP |
| CLA-02 | Classement national et par commune | MVP |
| CLA-03 | Détail du score de chaque quartier par indicateur (« pourquoi on est 4e ») | MVP |
| CLA-04 | Classement « Meilleure progression » | MVP |
| CLA-05 | Score provisoire mis à jour toutes les heures pendant la saison | MVP |
| CLA-06 | « Quartier du mois » : 1er du classement national, mis en avant sur l'accueil | MVP |
| CLA-07 | Badges de quartier attribués en fin de saison | V2 |
| CLA-08 | Trophée annuel (moyenne des 12 saisons) | V2 |
| CLA-09 | Récompenses de fin de saison offertes par des partenaires | V2 |

Règles de gestion
- **RG-CLA-01** Le calcul du score est décrit au § B9 ; il est public et expliqué dans l'application (page « Comment marche le classement ? »).
- **RG-CLA-02** Un quartier doit avoir au moins 10 membres en fin de saison pour être classé ; sinon il apparaît « en qualification ».
- **RG-CLA-03** Le montant des dons n'entre **jamais** dans le score ; seul le nombre de donateurs compte.
- **RG-CLA-04** Le classement final d'une saison est figé à sa clôture et ne change plus.

### A8.9 Module GAM — Points et badges individuels

Barème des points (paramétrable) :

| Action | Points | Limite |
|---|---|---|
| Inscription à une séance | +5 | annulé si absent |
| Présence validée à une séance | +20 | — |
| Signalement confirmé (auteur) | +10 | — |
| Signalement résolu (auteur) | +15 | — |
| Confirmation d'un signalement qui devient « confirmé » | +2 | — |
| Don (quel que soit le montant) | +10 | 1 fois par jour |
| Revue de séance effectuée | +5 | — |
| Parrainage d'un membre vérifié | +10 | 5 par mois |
| Vote | +2 | — |

Badges individuels (V2) : « Premier coup de balai » (1re présence), « Pilier du quartier » (10 présences), « Sentinelle » (10 signalements confirmés), « Bâtisseur » (5 dons), « Juge de paix » (10 revues), « Ambassadeur » (5 parrainages).

Règles de gestion
- **RG-GAM-01** Les points ne dépendent jamais du montant donné.
- **RG-GAM-02** Le top des contributeurs est affiché par quartier seulement (pas de classement individuel national).
- **RG-GAM-03** Les points retirés (inscription sans présence, contenu rejeté) apparaissent dans l'historique.

### A8.10 Module VOT — Votes et élections

| ID | Exigence | Priorité |
|---|---|---|
| VOT-01 | Vote sur une dépense au-dessus du seuil | MVP |
| VOT-02 | Vote d'approbation d'un projet au-dessus du seuil | MVP |
| VOT-03 | Élection des animateurs et trésoriers | V2 |
| VOT-04 | Sondages simples créés par les animateurs | V2 |

Règles de gestion
- **RG-VOT-01** Seuls les membres vérifiés du quartier de résidence votent. 1 personne = 1 voix.
- **RG-VOT-02** Vote secret : seuls les totaux sont publics ; qui a voté quoi n'est jamais affiché.
- **RG-VOT-03** Un vote ne peut pas être modifié une fois envoyé.
- **RG-VOT-04** Résultats visibles à la clôture du vote, pas avant.
- **RG-VOT-05** Élections (V2) : candidatures pendant 5 jours, vote pendant 3 jours ; pour les trésoriers, les candidats doivent être membres vérifiés depuis au moins 60 jours.

### A8.11 Module TRA — Transparence publique

| ID | Exigence | Priorité |
|---|---|---|
| TRA-01 | Registre public par quartier et par projet : chaque mouvement (date, type, montant, libellé, lien vers la preuve ou le reçu) | MVP |
| TRA-02 | Totaux de la plateforme : collecté, dépensé, en caisse, frais de paiement, contributions plateforme | MVP |
| TRA-03 | Indicateurs de confiance par quartier : % de dépenses justifiées à temps, délai moyen de justification, nombre de dépenses signalées | MVP |
| TRA-04 | Empreinte quotidienne du registre publiée chaque jour | MVP |
| TRA-05 | Export CSV du registre d'un quartier | V2 |
| TRA-06 | API open data en lecture seule | V3 |

Règles de gestion
- **RG-TRA-01** Le registre n'est jamais modifié ni supprimé. Une erreur se corrige par une écriture d'ajustement publique, avec motif, validée par un admin.
- **RG-TRA-02** Le solde affiché d'un coffre est toujours calculé à partir du registre, jamais saisi.

### A8.12 Module NOT — Notifications

| ID | Exigence | Priorité |
|---|---|---|
| NOT-01 | SMS : OTP, reçu de don, rappels de séance, alertes trésoriers | MVP |
| NOT-02 | Notifications in-app (centre de notifications) | MVP |
| NOT-03 | Notifications push (application Android et PWA) | V2 |
| NOT-04 | Résumé hebdomadaire du quartier | V2 |
| NOT-05 | Préférences de notification par type | V2 |

La matrice complète est au § A9.

### A8.13 Module PAR — Partenaires et sponsoring (V2)

| ID | Exigence | Priorité |
|---|---|---|
| PAR-01 | Fiche partenaire (nom, type, logo, site) créée par un admin | V2 |
| PAR-02 | Sponsoring d'un quartier ou d'un projet : don nominatif, logo affiché sur la page | V2 |
| PAR-03 | Doublement des dons : le partenaire double les dons d'un quartier jusqu'à un plafond et pendant une période | V2 |
| PAR-04 | Tableau de bord partenaire : montants, séances financées, photos, signalements résolus | V2 |
| PAR-05 | Rapport d'impact PDF par période | V2 |

Règle : **RG-PAR-01** Un partenaire ne peut jamais influencer le classement ni les votes ; son logo n'apparaît que sur ce qu'il a financé.

### A8.14 Module OUT — Outils du quartier (V2)

| ID | Exigence | Priorité |
|---|---|---|
| OUT-01 | Inventaire des outils achetés (nom, quantité, état), lié à la dépense d'achat | V2 |
| OUT-02 | Prêt d'outils aux membres (sortie, date de retour prévue, retour) | V2 |
| OUT-03 | Historique et alertes de retard | V2 |

### A8.15 Module ADM — Back-office

| ID | Exigence | Priorité |
|---|---|---|
| ADM-01 | Tableau de bord : inscrits, quartiers actifs, dons du jour/mois, séances, signalements, alertes | MVP |
| ADM-02 | Référentiels : régions, communes, quartiers (création, import CSV, limites géographiques, ouverture, gel) | MVP |
| ADM-03 | Utilisateurs : recherche, suspension, désignation des rôles locaux, staff | MVP |
| ADM-04 | Files de modération : séances, signalements, médias signalés, dépenses signalées, contestations | MVP |
| ADM-05 | Paiements : suivi des dons, réconciliation avec l'agrégateur, remboursements, écritures d'ajustement | MVP |
| ADM-06 | Saisons : consultation, recalcul, clôture | MVP |
| ADM-07 | Paramètres de la plateforme (§ A8.17) | MVP |
| ADM-08 | Journal d'audit en lecture seule | MVP |
| ADM-09 | Partenaires et sponsorings | V2 |

Règles de gestion
- **RG-ADM-01** Le registre comptable et le journal d'audit sont **en lecture seule** dans le back-office (aucun bouton de modification ou de suppression).
- **RG-ADM-02** Chaque action du staff est journalisée (qui, quoi, quand, avant/après).
- **RG-ADM-03** Accès au back-office : mot de passe + double authentification obligatoire.

### A8.16 Module RAP — Rapports et exports (V2)

| ID | Exigence | Priorité |
|---|---|---|
| RAP-01 | Rapport mensuel PDF par quartier, imprimable sur une page A4 (à afficher à la mosquée, au marché, chez le chef de quartier), avec un QR code vers la page du quartier | V2 |
| RAP-02 | Rapport d'impact partenaire | V2 |
| RAP-03 | Exports CSV (registre, signalements, séances) | V2 |

### A8.17 Module PRM — Paramètres

Tous les seuils métier sont des paramètres modifiables dans le back-office, sans redéploiement.

| Paramètre | Valeur par défaut |
|---|---|
| Don minimum / maximum | 100 / 1 000 000 FCFA |
| Seuil de vote (dépenses et projets) | 100 000 FCFA |
| Délai de justification d'une dépense | 7 jours |
| Délai de validation d'une dépense | 7 jours |
| Durée d'un vote | 48 h |
| Quorum de vote | 10 % des membres vérifiés, minimum 5 votants |
| Seuil de paiement direct obligatoire | 50 000 FCFA |
| Plafond mensuel de retraits en espèces par quartier | 50 000 FCFA |
| Rayon de présence d'une séance | 300 m |
| Photos minimum avant / après | 2 / 2 |
| Présences minimum pour clôturer une séance | 5 |
| Confirmations pour « signalement confirmé » | 3 |
| Membres minimum pour être classé | 10 |
| Pondérations du score | Activité 30 %, Participation 25 %, Propreté 20 %, Résolution 15 %, Mobilisation 10 % |
| Barème des points | § A8.9 |
| Projets en collecte simultanés max | 3 |

### A8.18 Fonctions futures (V3)

- **USSD** (code court opérateur) : donner et consulter le solde du coffre sans smartphone.
- **Notes vocales** pour les signalements et les descriptions (utilisateurs peu à l'aise à l'écrit).
- **API open data** et page statistiques nationales.
- **Publication sur le Play Store** (l'APK est déjà produit en V1).
- **Assistant WhatsApp** pour recevoir les rappels et le résumé du quartier.
- **Autres villes** : Zinder, Maradi, Tahoua, Agadez, Dosso, Tillabéri, Diffa.

## A9. Matrice des notifications

| Événement | Destinataires | Canal | Contenu (résumé) | Priorité |
|---|---|---|---|---|
| Demande de connexion | Utilisateur | SMS | Code OTP | MVP |
| Don confirmé | Donateur | SMS + in-app | Montant, quartier, référence | MVP |
| Don échoué / expiré | Donateur (s'il a un compte) | in-app | Proposition de réessayer | MVP |
| Nouvelle séance dans mon quartier | Membres et abonnés | in-app (+ push V2) | Titre, date, lieu | MVP |
| Rappel de séance (veille, 1 h avant) | Inscrits | SMS + in-app | Titre, heure, lieu | MVP |
| Séance validée / rejetée | Animateurs, participants | in-app | Résultat, note, points gagnés | MVP |
| Nouvelle demande de dépense | Trésoriers du quartier | SMS + in-app | Objet, montant, lien | MVP |
| Vote ouvert | Membres vérifiés | SMS + in-app | Objet, date de clôture | MVP |
| Dépense payée | Membres et abonnés | in-app | Objet, montant, fournisseur | MVP |
| Justificatif attendu (J+5) | Demandeur, trésoriers | SMS + in-app | Rappel, 2 jours restants | MVP |
| Dépense signalée (retard) | Membres, modérateurs | SMS + in-app | Alerte, dépenses bloquées | MVP |
| Coffre gelé / dégelé | Membres, animateurs, trésoriers | in-app | Motif | MVP |
| Signalement confirmé / résolu | Auteur, confirmateurs | in-app | Statut, photo après | MVP |
| Séance à évaluer disponible | Évaluateurs volontaires de la commune | in-app | Lien vers la file | MVP |
| Nouveau rôle attribué | Personne concernée | SMS + in-app | Rôle, durée du mandat | MVP |
| Fin de saison | Tous les membres | in-app (+ push V2) | Rang du quartier, quartier du mois | MVP |
| Projet terminé / annulé | Donateurs du projet | SMS + in-app | Photos ou motif | MVP |
| Résumé hebdomadaire | Membres et abonnés | push / in-app | Collecté, séances, rang | V2 |

Règles : SMS de 160 caractères maximum, sans accents si possible (moins cher) ; aucun SMS entre 21 h et 7 h sauf OTP ; chaque SMS est dans la langue de l'utilisateur.

## A10. Exigences non fonctionnelles

| ID | Domaine | Exigence |
|---|---|---|
| ENF-01 | Performance | Temps de réponse de l'API : 95 % des requêtes en moins de 300 ms (hors appels à l'agrégateur) |
| ENF-02 | Performance | Première page utile en moins de 3 s sur une connexion 3G ; code JavaScript initial de moins de 500 Ko compressé |
| ENF-03 | Données mobiles | Photos compressées sur le téléphone avant envoi (moins de 300 Ko) ; mode « économie de données » sans chargement automatique des images |
| ENF-04 | Hors ligne | Consultation des pages déjà visitées, et file d'attente hors ligne pour signalements, présences et photos |
| ENF-05 | Disponibilité | 99,5 % par mois (hors maintenance annoncée la nuit) |
| ENF-06 | Capacité | 50 000 utilisateurs et 500 quartiers sans changer d'architecture |
| ENF-07 | Compatibilité | Android 8 et plus ; Chrome, Firefox et Safari récents ; écrans à partir de 360 px de large |
| ENF-08 | Sécurité | § B13 ; aucune faille critique ou haute connue en production |
| ENF-09 | Confidentialité | Minimisation des données ; numéros jamais publics ; conformité à la loi nigérienne (§ A13) |
| ENF-10 | Intégrité financière | Registre en ajout seul, transactions équilibrées, réconciliation quotidienne, empreinte quotidienne publiée |
| ENF-11 | Accessibilité | Contrastes niveau AA, police de 16 px minimum, zones tactiles de 44 px minimum, icône + texte sur chaque action |
| ENF-12 | Langues | Français, haoussa, zarma ; aucune phrase en dur dans le code de l'interface |
| ENF-13 | Sauvegardes | Perte de données maximale : 24 h. Remise en service : 4 h maximum |
| ENF-14 | Traçabilité | Toute action sur l'argent, les rôles et la modération est journalisée |
| ENF-15 | Maintenabilité | Code lisible et testé (§ B20), documentation à jour, dépendances mises à jour chaque mois |
| ENF-16 | Observabilité | Erreurs remontées automatiquement, alertes sur les incidents de paiement et de disponibilité |

## A11. Expérience utilisateur et écrans

### A11.1 Charte graphique (proposition)

| Élément | Choix |
|---|---|
| Couleur principale | Vert #0F8A3C (propreté, action) |
| Couleur d'accent | Orange #E86A10 (dons, appels à l'action) — rappel du drapeau nigérien |
| Fond | Blanc #FFFFFF et gris très clair #F5F7F5 |
| Texte | Anthracite #1F2933 ; secondaire #5B6770 |
| États | Succès #0F8A3C · Alerte #D97706 · Erreur #C62828 · Info #1565C0 |
| Score sur la carte | Dégradé du rouge (#C62828) au vert (#0F8A3C) en 5 paliers |
| Police | Inter (texte et titres), chiffres en gras et en grand |
| Icônes | Ionicons (fournies avec Ionic), toujours accompagnées d'un mot |
| Logo | À créer : une maison stylisée + une feuille, vert et orange |
| Ton | Vouvoiement simple et chaleureux ; phrases courtes ; pas de jargon |

Vocabulaire imposé dans l'interface : « coffre », « don », « séance », « signalement », « dépense », « preuve », « classement », « saison ». Pas de mots techniques (« transaction », « ledger », « webhook »…).

### A11.2 Principes d'ergonomie

1. Mobile d'abord : tout est pensé pour un téléphone tenu d'une main.
2. Une action principale par écran, un gros bouton bien visible.
3. Donner en 3 gestes maximum : choisir le montant → choisir l'opérateur → confirmer.
4. Toujours montrer le résultat : après un don, l'écran affiche la ligne dans le registre ; après une séance, les photos avant/après.
5. Les chiffres importants (solde du coffre, rang, montant) en très grand.
6. États vides utiles : chaque liste vide explique quoi faire (« Aucune séance prévue. Proposez-en une à votre animateur. »).
7. Confirmation explicite avant toute action sur l'argent.
8. Messages d'erreur compréhensibles, avec une solution (« Pas de réseau : votre signalement sera envoyé dès le retour de la connexion. »).
9. Le choix de la langue est proposé dès le premier écran.

### A11.3 Arborescence de l'application citoyenne

Barre d'onglets en bas : **Accueil · Carte · Agir (+) · Classement · Moi**

| Onglet | Écrans |
|---|---|
| Premier lancement | Choix de la langue → Présentation en 3 écrans → Saisie du numéro → Code OTP → Nom → Détection ou choix du quartier |
| Accueil | Mon quartier en résumé (coffre, rang, prochaine séance, projets en cours), Quartier du mois, fil d'activité, raccourci « Donner » |
| Carte | Carte des quartiers colorés par score ; couches : signalements, séances ; fiche rapide au toucher |
| Agir (+) | Donner · Signaler un problème · Pointer ma présence (scanner) · Proposer une séance (animateur) · Demander une dépense (animateur/trésorier) · Créer un projet (animateur) |
| Classement | National / Ma commune / Meilleure progression ; saison en cours et saisons passées ; détail du score d'un quartier ; page « Comment marche le classement ? » |
| Moi | Profil, points et badges, mes dons, mes séances, mes signalements, quartiers suivis, notifications, langue, économie de données, vérification de résidence, aide, CGU et confidentialité, déconnexion |

Écrans de détail : Page quartier (onglets : Résumé · Coffre · Séances · Projets · Signalements · Équipe) · Page projet · Page séance · Page signalement · Page dépense · Reçu de don · Vote · File des revues (évaluateurs) · Espace trésorier (demandes à valider, justificatifs à fournir) · Espace animateur (séances, QR, clôture).

### A11.4 Back-office

Le back-office est l'interface d'administration de Django, habillée avec le thème Unfold, en français. Sections : Tableau de bord · Référentiel (régions, communes, quartiers avec carte) · Utilisateurs et rôles · Dons et réconciliation · Dépenses · Projets · Séances · Signalements · Modération (files) · Classement et saisons · Partenaires (V2) · Paramètres · Journal d'audit.

### A11.5 Parcours clés

**P1 — Premier lancement** : langue → 3 écrans de présentation (« Votre quartier a un coffre », « Chaque franc est visible », « Agissez et faites gagner votre quartier ») → numéro → OTP → nom → le GPS propose le quartier → « Rejoindre » → accueil du quartier.

**P2 — Faire un don** : bouton « Donner » → montant (suggestions ou libre) → quartier ou projet (pré-rempli) → opérateur → numéro de paiement (pré-rempli) → options (anonyme, couvrir les frais, soutenir la plateforme) → récapitulatif → « Payer » → écran d'attente (« Validez le paiement sur votre téléphone ») → confirmation + ligne du registre + points gagnés.

**P3 — Organiser une séance (animateur)** : Agir → Proposer une séance → type, date, heure, durée, point sur la carte, places, matériel → publier → notification aux membres → le jour J : afficher le QR → les participants scannent → photos avant → travail → photos après → clôturer → la séance part dans la file des revues.

**P4 — Participer** : notification → s'inscrire → rappel → sur place, Agir → Pointer ma présence → scanner le QR → « Présence enregistrée » (ou « enregistrée hors ligne ») → après validation : points + notification.

**P5 — Signaler** : Agir → Signaler → photo → catégorie → position (automatique, ajustable) → description courte → envoyer → suivi du statut.

**P6 — Dépense** : animateur ou trésorier → Demander une dépense → objet, montant, fournisseur, photo du devis, projet → envoyer → les 2 autres trésoriers valident avec OTP → (vote si seuil) → paiement au fournisseur → le demandeur ajoute facture + photo du résultat sous 7 jours.

**P7 — Évaluer une séance** : notification « Séance à évaluer » → file des revues → prendre une séance → voir photos avant/après, nombre de présents, lieu → « Valide » ou « Invalide » + note de propreté + commentaire → points gagnés.

## A12. Contraintes

| Type | Contrainte | Conséquence |
|---|---|---|
| Réseau | Connexions lentes et instables, données mobiles chères | Application légère, hors ligne, images compressées |
| Énergie | Coupures d'électricité, téléphones peu chargés | Parcours courts, sauvegarde automatique des formulaires |
| Appareils | Android d'entrée de gamme, peu de stockage | Pas d'animations lourdes, application de petite taille |
| Utilisateurs | Une partie lit peu le français | Haoussa et zarma, icônes, vocal en V3 |
| Paiement | Dépendance à un agrégateur agréé | Couche d'abstraction, simulateur pour le développement |
| SMS | Coût par message | SMS réservés à l'essentiel, le reste en notifications in-app |
| Budget | Ressources limitées | Logiciels libres, auto-hébergement, petite infrastructure |
| Équipe | Petite équipe, modération bénévole au début | Back-office simple, automatisation des contrôles |
| Juridique | Collecte de fonds et données personnelles encadrées | § A13 traité avant le lancement |
| Délai | MVP en 16 semaines environ | Priorisation stricte MVP / V2 / V3 |

## A13. Cadre légal et conformité (à valider avec un juriste)

- **Structure porteuse** : une association déclarée (ou une autre structure juridique adaptée) porte la plateforme. C'est elle qui ouvre le compte marchand chez l'agrégateur et détient juridiquement les fonds. Les coffres de quartier sont des sous-comptes virtuels de ce compte unique.
- **Collecte de dons** : vérifier la réglementation nigérienne sur les appels publics à la générosité et les obligations comptables de l'association.
- **Paiements** : passer exclusivement par un agrégateur ou établissement de paiement agréé. La plateforme n'émet pas de monnaie électronique.
- **Données personnelles** : loi n° 2022-59 du 16 décembre 2022 relative à la protection des données à caractère personnel, modifiée en 2023 et 2024 ; autorité de contrôle : HAPDP. À faire avant le lancement : déclaration ou demande d'autorisation du traitement, information des utilisateurs, consentement, droits d'accès, de rectification et de suppression, encadrement d'un éventuel hébergement hors du Niger.
- **Documents à publier** : conditions générales d'utilisation, politique de confidentialité, politique de remboursement des dons, charte de la communauté (respect, neutralité, pas d'attaques personnelles, pas de photos de personnes sans accord).
- **Droit à l'image** : les photos de séances doivent montrer les lieux et le travail ; photos de personnes uniquement avec leur accord.
- **Acteurs locaux** : les chefs de quartier et les mairies sont des partenaires associés dès le lancement, sans tutelle sur la plateforme.

## A14. Modèle économique et pérennité

- **Gratuit pour les citoyens. 0 % de commission sur les dons par défaut** : chaque franc donné va au quartier (moins les seuls frais de l'opérateur).
- **Ressources de la plateforme** :
  1. Contribution volontaire lors d'un don (« Soutenir eCitoyen », facultative).
  2. Partenariats d'entreprises (RSE) : sponsoring visible, doublement des dons, rapports d'impact.
  3. Subventions, fonds d'innovation, concours et prix destinés aux projets citoyens et numériques.
  4. Services aux institutions (rapports et données agrégées pour mairies et ONG), sans jamais vendre de données personnelles.
- **Coûts principaux** : hébergement, SMS, modération, communication de lancement (§ A17).
- **Transparence de la plateforme elle-même** : le compte « plateforme » apparaît dans le registre public comme les autres.

## A15. Organisation du projet

| Rôle | Responsabilités | Qui |
|---|---|---|
| Chef de projet / Product Owner | Vision, priorités, validation de chaque étape, partenaires | Mahamadou |
| Développement | Code backend, application, back-office, tests | Codex, sous la revue du chef de projet |
| Design UI | Logo, maquettes des écrans clés | Bénévole ou prestataire |
| Ambassadeurs | Un par commune : recrutement des quartiers pilotes, formation | Bénévoles |
| Modérateurs | Files de modération, désignation des rôles, gel des coffres | 2 à 3 bénévoles formés |
| Traducteurs | Haoussa et zarma (interface et SMS) | Locuteurs natifs |
| Conseil juridique et comptable | Association, CGU, déclaration HAPDP, comptes annuels | Bénévole ou partenaire |

Rituels : cycles de 2 semaines avec démonstration ; revue mensuelle des comptes publiée ; bilan à la fin de chaque saison.

## A16. Planning prévisionnel

| Phase | Semaines | Contenu | Jalon |
|---|---|---|---|
| 0. Cadrage | S1–S2 | Analyse de l'existant, association, contact agrégateur, maquettes | Cadrage validé |
| 1. Socle | S3–S4 | Étapes 1 à 3 du plan (§ B22) | Inscription OTP fonctionnelle |
| 2. Quartiers et argent | S5–S8 | Étapes 4 à 7 | Dons simulés visibles dans le registre |
| 3. Action citoyenne | S9–S11 | Étapes 8 à 10 | Séance complète validée de bout en bout |
| 4. Dépenses et administration | S12–S13 | Étapes 11 à 13 | Dépense complète avec vote et preuves |
| 5. Mise en production | S14–S16 | Étapes 14 et 15 : migration, agrégateur et SMS réels, recette | **MVP en ligne** |
| 6. Pilote | Mois 5 à 7 | 3 à 5 quartiers pilotes, corrections, mesures | Bilan du pilote |
| 7. V2 | Mois 7 à 10 | Push, élections, partenaires, outils, rapports PDF, espèces | V2 en ligne |
| 8. V3 | Après le mois 10 | USSD, vocal, open data, Play Store, autres villes | — |

## A17. Budget estimatif (ordres de grandeur à confirmer)

| Poste | Hypothèse | Estimation |
|---|---|---|
| Serveur (VPS 4 cœurs, 8 Go de RAM) | Hébergeur à choisir (§ B19) | 10 000 à 25 000 FCFA / mois |
| Stockage des sauvegardes hors serveur | ~100 Go | 2 000 à 5 000 FCFA / mois |
| Nom de domaine | .com ou .ne | à vérifier selon l'extension |
| SMS | OTP + reçus + rappels ; tarif à négocier avec un fournisseur | prix unitaire × volume (à chiffrer) |
| Frais de paiement | Prélevés sur chaque don par l'agrégateur | pas un coût de la plateforme |
| Compte développeur Google Play | Paiement unique | 25 USD |
| Logo et maquettes | Bénévole ou prestataire | 0 à 300 000 FCFA (une fois) |
| Création de l'association | Statuts, dépôt | à chiffrer |
| Lancement (affiches QR, flyers, radio communautaire) | 3 à 5 quartiers pilotes | 100 000 à 300 000 FCFA |
| Formation des animateurs et trésoriers | Demi-journée par quartier | 25 000 à 50 000 FCFA par quartier |

## A18. Risques et parades

| Risque | Probabilité | Impact | Parade |
|---|---|---|---|
| Détournement de fonds par un trésorier | Moyenne | Très fort | Double validation, vote au-dessus du seuil, paiement direct au fournisseur, preuves sous 7 jours, gel, registre public |
| Fausses séances pour le classement | Moyenne | Fort | QR rotatif, GPS, photos uniques, revue croisée, création 24 h avant |
| Faux comptes / gonflement des membres | Moyenne | Moyen | OTP, vérification de résidence, alertes sur pics d'adhésion |
| Faible adoption | Moyenne | Fort | Pilote accompagné, ambassadeurs, chefs de quartier, simplicité, langues locales |
| Agrégateur indisponible ou API instable | Moyenne | Fort | Abstraction, réconciliation, possibilité de changer de fournisseur |
| Récupération politique ou religieuse | Faible | Fort | Charte de neutralité, modération, pas de messagerie libre |
| Conflits dans un quartier | Moyenne | Moyen | Règles écrites, votes secrets, médiation par les modérateurs, gel temporaire |
| Fuite de données personnelles | Faible | Très fort | Minimisation, chiffrement, accès restreints, audit |
| Coûts SMS trop élevés | Moyenne | Moyen | SMS limités à l'essentiel, push et in-app, PIN en V2 |
| Non-conformité juridique | Moyenne | Fort | Juriste, association, déclaration HAPDP avant lancement |
| Perte de données | Faible | Très fort | Sauvegardes quotidiennes hors serveur, test de restauration mensuel |
| Modération débordée | Moyenne | Moyen | Contrôles automatiques, revue croisée par les citoyens, files priorisées |

## A19. Stratégie de lancement et d'adoption

1. **Choix de 3 à 5 quartiers pilotes** dans des communes différentes de Niamey, selon : jeunes motivés (fada ou samaria active), chef de quartier favorable, problèmes visibles à résoudre.
2. **Rencontre des chefs de quartier** pour présenter le projet et les associer.
3. **Formation** d'une demi-journée par quartier pour animateurs et trésoriers (application, règles, preuves).
4. **Séance inaugurale** filmée et photographiée dans chaque quartier pilote, avec un premier projet simple (ex. achat de brouettes, pelles, gants).
5. **Affiches avec QR code** dans le quartier (mosquée, marché, boutiques) menant à la page du quartier.
6. **Relais** : groupes WhatsApp de quartier, radios communautaires, réseaux sociaux, diaspora.
7. **Saison 1** avec une récompense symbolique pour le quartier du mois (matériel, plantation d'arbres).
8. **Ouverture progressive** à d'autres quartiers après le bilan du pilote.

## A20. Recette et critères de validation

- **Environnement de recette** (« staging ») identique à la production, avec paiements simulés.
- **Scénarios de recette** : tous les critères d'acceptation (CA-…) des modules MVP, plus les parcours P1 à P7 sur un vrai téléphone Android d'entrée de gamme en 3G.
- **Classement des anomalies** : bloquante (empêche un parcours ou touche à l'argent) · majeure (contournable) · mineure (gêne) · cosmétique.
- **Conditions de mise en production (Go / No-Go)** :
  1. Tous les critères d'acceptation MVP validés.
  2. Aucune anomalie bloquante ou majeure ouverte.
  3. Tests automatiques au vert, y compris ceux du registre et des paiements.
  4. Revue de sécurité réalisée (§ B13).
  5. Restauration d'une sauvegarde testée avec succès.
  6. Paiements réels testés avec de petits montants sur chaque opérateur.
  7. CGU, politique de confidentialité et charte publiées ; démarches HAPDP engagées.
  8. Traductions haoussa et zarma relues par des locuteurs natifs.

## A21. Maintenance, support et exploitation

| Niveau | Exemple | Prise en charge |
|---|---|---|
| Bloquant | Dons impossibles, plateforme inaccessible, problème sur l'argent | Sous 4 h |
| Majeur | Une fonction importante ne marche pas | Sous 24 h |
| Mineur | Gêne sans blocage | Sous 7 jours |

- **Support** : numéro WhatsApp dédié et formulaire « Aide » dans l'application.
- **Mises à jour** : correctifs de sécurité chaque mois ; mises à jour fonctionnelles toutes les 2 semaines pendant le pilote.
- **Revues régulières** : accès du staff tous les trimestres ; réconciliation financière chaque jour (automatique) et chaque mois (humaine, publiée).
- **Supervision** : disponibilité, erreurs, paiements, espace disque (§ B17).

## A22. Livrables

1. Code source complet dans un dépôt Git (backend, application, infrastructure, scripts).
2. Application Android (APK signé) et PWA installable.
3. Back-office opérationnel.
4. Documentation de l'API générée automatiquement (OpenAPI).
5. Documentation technique : installation, déploiement, exploitation, sauvegarde et restauration (`README.md`, `docs/`).
6. Guides utilisateurs courts (une page chacun) : citoyen, animateur, trésorier, évaluateur, modérateur.
7. CGU, politique de confidentialité, charte de la communauté.
8. Scripts de migration des données MySQL et rapport de migration.
9. Jeux de données de démonstration.
10. Fichier `docs/decisions.md` tenu à jour.

## A23. Glossaire

| Terme | Définition |
|---|---|
| Quartier | Communauté de base de la plateforme, rattachée à une commune |
| Coffre | Compte virtuel d'un quartier qui reçoit les dons ; son solde est calculé depuis le registre |
| Sous-compte projet | Compte virtuel d'un projet, alimenté par dons directs ou allocations du coffre |
| Registre | Liste publique, définitive et chronologique de tous les mouvements d'argent |
| Écriture d'ajustement | Mouvement correctif public, seule façon de corriger une erreur du registre |
| Séance | Action collective sur le terrain (salubrité, plantation, réparation…) |
| Présence | Pointage d'un participant à une séance par QR code et GPS |
| Revue / évaluation | Contrôle d'une séance par un membre d'un autre quartier |
| Signalement | Problème du quartier remonté par un citoyen, avec photo et position |
| Dépense | Sortie d'argent d'un coffre ou d'un projet, soumise à validation et à preuves |
| Dépense signalée | Dépense payée dont les preuves n'ont pas été fournies à temps |
| Gel | Blocage temporaire des dépenses d'un quartier par un modérateur |
| Saison | Période de classement d'un mois calendaire |
| Membre vérifié | Membre dont la résidence a été confirmée ; seul à pouvoir voter |
| Agrégateur | Prestataire agréé qui encaisse et paie via mobile money et carte |
| OTP | Code à usage unique envoyé par SMS |
| Réconciliation | Comparaison entre le registre et les relevés de l'agrégateur |
| Fada / samaria | Groupes de jeunes et structures communautaires traditionnelles au Niger |
| PWA | Application web installable sur le téléphone, utilisable en partie hors ligne |

---

# PARTIE B — SPÉCIFICATIONS TECHNIQUES

## B1. Choix techniques (définitifs)

| Couche | Choix | Remarque |
|---|---|---|
| Langage serveur | Python 3.13 | |
| Framework serveur | Django 6.1 | Passer à Django 6.2 LTS dès sa sortie (prévue en avril 2027) |
| API REST | Django Ninja 1.8 | Schémas typés, documentation OpenAPI automatique |
| Géographie | GeoDjango + PostGIS | Points, polygones, distances, « dans quel quartier suis-je ? » |
| Base de données | PostgreSQL 17 + PostGIS 3.5 | Transactions solides pour l'argent |
| Tâches de fond | Celery 5 + Celery Beat (planification stockée en base, modifiable dans le back-office) | |
| Cache et file de messages | Redis 7 | Cache, limites de débit, files Celery, classement provisoire |
| Back-office | Interface d'administration Django + thème Unfold | Pas d'application d'administration séparée |
| Fichiers | MinIO (stockage compatible S3) via django-storages | Auto-hébergé |
| Images | Pillow + ImageHash (empreinte perceptuelle) | |
| Authentification API | OTP par SMS + jetons JWT (PyJWT) | |
| Double authentification du staff | django-otp (TOTP) | |
| Numéros de téléphone | phonenumbers | |
| Configuration | django-environ (fichier `.env`) | |
| Serveur d'application | Gunicorn | |
| Outils Python | uv (dépendances), Ruff (style et erreurs), mypy + django-stubs (types), pytest + pytest-django + factory_boy (tests) | |
| Suivi des erreurs | Sentry (ou GlitchTip auto-hébergé) | |
| Application citoyenne | Ionic 8 + Angular (dernière version stable, composants standalone, signals) + Capacitor | Une seule base de code pour la PWA et l'APK Android |
| Carte | Leaflet + fonds OpenStreetMap | |
| Traductions de l'application | Transloco | Changement de langue sans recharger |
| Client API de l'application | Généré automatiquement depuis le schéma OpenAPI (ng-openapi-gen) | Jamais écrit à la main |
| Tests de bout en bout | Playwright | |
| Infrastructure | Docker Compose, Caddy (HTTPS automatique), VPS Ubuntu LTS | |
| Intégration et déploiement continus | GitHub Actions + registre d'images GitHub (GHCR) | |
| Paiements | Agrégateur agréé derrière une couche d'abstraction (§ B6). Candidat principal : iPayMoney (i-FUTUR), qui couvre Airtel Money, Moov Money, Zamani Cash et les cartes. Alternatives à comparer : Bizao, Hub2, intégration directe des opérateurs | |

**Pourquoi Django (décision enregistrée)**
- Le back-office complet est fourni par Django : plusieurs semaines de travail économisées et un outil de modération disponible dès le premier jour.
- GeoDjango gère nativement les points, polygones et distances, au cœur du projet (quartiers, présence GPS, signalements).
- ORM, migrations, authentification, permissions et transactions sont inclus et éprouvés : idéal pour un projet qui manipule de l'argent.
- Python est maîtrisé par le porteur du projet, ce qui facilite la relecture du code.
- Inconvénient accepté : deux langages (Python côté serveur, TypeScript côté application). Compensé par la génération automatique du client API depuis le schéma OpenAPI.
- FastAPI écarté : il faudrait assembler soi-même l'administration, l'authentification et les migrations. NestJS écarté : pas de back-office ni de géographie natifs.

## B2. Architecture

**Composants**

| Composant | Rôle |
|---|---|
| Application citoyenne (PWA + Android) | Interface des citoyens, animateurs, trésoriers, évaluateurs. Parle à l'API en HTTPS. Fonctionne en partie hors ligne |
| Caddy | Point d'entrée unique : HTTPS automatique, redirection vers l'API, service des fichiers de la PWA |
| Application Django (Gunicorn) | API REST `/api/v1/`, réception des notifications de paiement, back-office `/admin/` |
| Worker Celery | Tâches de fond : SMS, images, vérification des paiements, scores, échéances |
| Celery Beat | Déclenche les tâches planifiées (§ B11) |
| PostgreSQL + PostGIS | Toutes les données métier |
| Redis | Cache, limites de débit, files de tâches, classement provisoire |
| MinIO | Photos et documents (originaux privés, versions publiées publiques) |
| Agrégateur de paiement | Encaissements (dons), paiements sortants (fournisseurs), notifications de statut |
| Passerelle SMS | Envoi des SMS (OTP, reçus, rappels, alertes) |
| Firebase Cloud Messaging | Notifications push (V2) |
| Sentry / GlitchTip | Remontée des erreurs serveur et application |

**Adresses (exemple avec un domaine à choisir)** : `app.<domaine>` pour la PWA · `api.<domaine>` pour l'API · `admin.<domaine>` pour le back-office · `media.<domaine>` pour les fichiers publiés.

**Flux principaux**
1. **Requête citoyenne** : l'application appelle l'API avec son jeton d'accès → Django vérifie les droits → service métier → base de données → réponse JSON. Les tâches longues (SMS, images) sont confiées au worker.
2. **Don** : l'application demande un don → l'API crée le don « en attente » et appelle l'agrégateur → le donateur valide sur son téléphone → l'agrégateur notifie l'API → l'API vérifie le statut auprès de l'agrégateur → écriture dans le registre → reçu SMS (§ B6).
3. **Photo** : l'application demande une adresse d'envoi → envoie le fichier directement au stockage → confirme → le worker contrôle, compresse, calcule l'empreinte et publie (§ B16).

## B3. Organisation du code

**Dépôt unique (monorepo)**

| Dossier | Contenu |
|---|---|
| `backend/` | Projet Django : réglages, URL, configuration Celery, une application Django par domaine métier, tests |
| `frontend/` | Application Ionic/Angular (PWA + Android via Capacitor) |
| `infra/` | Fichiers Docker Compose (développement et production), configuration Caddy, scripts de sauvegarde |
| `scripts/migrate_legacy/` | Outils de migration de l'ancienne base MySQL |
| `docs/` | Ce document (`SPEC.md`), `decisions.md`, `audit-existant.md`, `migration-mapping.md`, guides utilisateurs |
| `AGENTS.md` | Règles impératives pour l'agent de développement (§ B23) |
| `README.md` | Démarrage rapide, commandes, liens |

**Applications Django** (dans `backend/apps/`)

| Application | Responsabilité | Entités |
|---|---|---|
| `core` | Outils communs : modèles de base (UUID, horodatage), téléphone, montants, pagination, format d'erreur, contrôles de droits réutilisables | — |
| `users` | Comptes, OTP, sessions, profil | User, AuthSession, OtpCode |
| `geo` | Référentiel géographique, localisation | Region, Commune, Quartier |
| `communities` | Adhésion, vérification, rôles locaux, abonnements | Membership, Vouch, Follow |
| `ledger` | Registre comptable (seule application autorisée à écrire dans le registre) | LedgerAccount, LedgerTransaction, LedgerLine |
| `payments` | Dons, paiements sortants, agrégateurs, notifications de paiement, réconciliation, partenaires (V2) | Donation, Payout, WebhookEvent, ReconciliationReport, Partner, MatchingOffer |
| `projects` | Projets, budgets, allocations | Project, BudgetItem, AllocationRequest, ProjectUpdate |
| `expenses` | Dépenses, validations, contestations, outils | Expense, ExpenseApproval, ExpenseDispute, Tool, ToolLoan |
| `events` | Séances, inscriptions, présences, revues | Event, EventParticipant, EventReview |
| `reports` | Signalements | Report, ReportConfirmation |
| `uploads` | Médias (photos, documents) | Media |
| `polls` | Votes et élections | Poll, PollOption, PollParticipation, PollVote |
| `ranking` | Saisons, scores, points, badges | Season, QuartierScore, PointEvent, Badge, UserBadge, QuartierBadge |
| `notifications` | SMS, push, in-app | Notification, DeviceToken, SmsMessage |
| `audit` | Journal d'audit chaîné | AuditLog |
| `parameters` | Paramètres modifiables | Setting |
| `transparency` | Pages publiques agrégées, empreinte quotidienne | DailyDigest |

**Structure interne de chaque application Django** : modèles · services (toute la logique métier) · routes API (fines, sans logique) · schémas d'entrée/sortie · tâches Celery · administration · tests. Une route API valide l'entrée, vérifie les droits, appelle un service, renvoie le résultat.

**Application Ionic/Angular** (dans `frontend/src/app/`)

| Dossier | Contenu |
|---|---|
| `core/` | Authentification, intercepteur HTTP (jeton, langue, erreurs), file hors ligne, stockage local, traductions, détection du réseau |
| `api/` | Client généré depuis l'OpenAPI (ne jamais modifier à la main) |
| `shared/` | Composants réutilisables : montant FCFA, carte de quartier, sélecteur de photo compressée, scanner QR, carte Leaflet, états vides, barre de progression |
| `features/` | Une fonctionnalité par dossier, chargée à la demande : onboarding, home, map, act, ranking, me, quartier, donation, project, event, checkin, review, report, expense, poll, treasurer, animator |

## B4. Modèle de données

**Conventions**
- Identifiants : UUID pour toutes les entités exposées publiquement ; entier auto-incrémenté pour les lignes du registre, le journal d'audit et les points.
- Montants : **entiers en FCFA** (type « Montant »). Jamais de nombres à virgule.
- Dates : stockées en UTC, affichées en heure de Niamey.
- Géographie : système WGS84, type « géographie » de PostGIS (distances en mètres).
- Les références vers des entités financières (dons, dépenses, registre) interdisent la suppression de la cible.
- Le modèle utilisateur personnalisé est créé **dès la toute première migration**.

**Légende des types** : UUID · Texte(n) · Texte long · Entier · Montant (entier FCFA) · Booléen · Date · Date-heure · Point GPS · Multipolygone · JSON · Choix [valeurs] · → Entité (référence).

### B4.1 Comptes (`users`)

**User** — utilisateur (identifiant de connexion : le téléphone)

| Champ | Type | Règles |
|---|---|---|
| id | UUID | |
| phone | Texte(16) | Unique, format E.164 |
| full_name | Texte(120) | Obligatoire |
| locale | Choix [fr, ha, dje] | Défaut fr |
| avatar | → Media | Facultatif |
| platform_role | Choix [CITIZEN, MODERATOR, ADMIN, PARTNER] | Défaut CITIZEN |
| status | Choix [ACTIVE, SUSPENDED, DELETED] | Défaut ACTIVE |
| points | Entier ≥ 0 | Total des PointEvent, mis à jour à chaque gain |
| pin_hash | Texte | V2, haché |
| is_staff | Booléen | Accès au back-office |
| password | Texte | Uniquement pour le staff ; inutilisable pour les citoyens |
| date_joined, deleted_at | Date-heure | |

**AuthSession** — session de l'application : id (UUID) · user (→ User) · refresh_token_hash (Texte 64, unique) · user_agent · ip · expires_at · revoked_at · replaced_by (→ AuthSession) · created_at.

**OtpCode** — code à usage unique : phone · code_hash · purpose (Choix [LOGIN, SENSITIVE_ACTION]) · action_scope (Texte : action visée, pour SENSITIVE_ACTION) · attempts (Entier) · expires_at · consumed_at · created_at. Index sur (phone, created_at).

### B4.2 Géographie (`geo`)

**Region** : id · name (unique) · code.
**Commune** : id · region (→ Region) · name. Unique (region, name).

**Quartier**

| Champ | Type | Règles |
|---|---|---|
| id | UUID | |
| commune | → Commune | |
| name | Texte(120) | Unique dans la commune |
| slug | Texte(140) | Unique, utilisé dans les URL |
| description | Texte long | |
| center | Point GPS | Facultatif |
| boundary | Multipolygone | Facultatif |
| population_estimate | Entier | Facultatif |
| cover | → Media | Facultatif |
| state | Choix [CONSTITUTION, OPEN] | Défaut CONSTITUTION (RG-QRT-04) |
| is_frozen | Booléen | Gel (RG-QRT-05) |
| frozen_reason, frozen_at | Texte, Date-heure | |
| is_active | Booléen | Masqué si faux |
| created_at, updated_at | Date-heure | |

Index spatiaux sur center et boundary.

### B4.3 Communautés (`communities`)

**Membership** — quartier de résidence (un seul par utilisateur)

| Champ | Type | Règles |
|---|---|---|
| id | UUID | |
| user | → User | Unique |
| quartier | → Quartier | |
| role | Choix [MEMBER, ANIMATOR, TREASURER] | Défaut MEMBER |
| role_until | Date | Fin du mandat |
| verified_by | Choix [NONE, GPS, VOUCHES, MODERATOR] | Défaut NONE |
| verified_at | Date-heure | |
| joined_at | Date-heure | |
| changed_at | Date-heure | Dernier changement de quartier (RG-QRT-02) |

L'historique des changements (quartier, rôle) est conservé dans le journal d'audit.

**Vouch** — parrainage de résidence : voucher (→ User) · vouchee (→ User) · quartier · created_at. Unique (voucher, vouchee). Deux parrainages de membres vérifiés du même quartier → membre vérifié.

**Follow** — abonnement à un quartier : user · quartier · created_at. Unique (user, quartier).

### B4.4 Registre (`ledger`)

**LedgerAccount**

| Champ | Type | Règles |
|---|---|---|
| id | UUID | |
| type | Choix [QUARTIER_COFFRE, PROJECT, EXTERNAL_DONORS, EXTERNAL_PAYEES, PAYMENT_FEES, PLATFORM] | |
| name | Texte | |
| quartier | → Quartier | Obligatoire pour QUARTIER_COFFRE |
| project | → Project | Obligatoire et unique pour PROJECT |
| currency | Texte(3) | Toujours XOF |
| created_at | Date-heure | |

Unicités : un seul coffre par quartier ; un seul compte de chaque type « système » (EXTERNAL_DONORS, EXTERNAL_PAYEES, PAYMENT_FEES, PLATFORM), créés par une migration de données.

**LedgerTransaction** — en ajout seul

| Champ | Type | Règles |
|---|---|---|
| id | UUID | |
| seq | Entier | Unique, croissant, sans trou (1, 2, 3…) |
| type | Choix [DONATION, PAYMENT_FEE, PLATFORM_CONTRIBUTION, MATCHING, PROJECT_ALLOCATION, PROJECT_RELEASE, EXPENSE_PAYOUT, REFUND, ADJUSTMENT] | |
| description | Texte(255) | Libellé public |
| reason | Texte long | Obligatoire pour REFUND et ADJUSTMENT |
| donation | → Donation | Selon le type |
| expense | → Expense | Selon le type |
| created_by | → User | Facultatif (système) |
| prev_hash | Texte(64) | Empreinte de la transaction précédente |
| hash | Texte(64) | Unique |
| created_at | Date-heure | |

**LedgerLine** — en ajout seul : id (entier) · transaction (→ LedgerTransaction) · account (→ LedgerAccount) · amount (Montant signé, jamais 0).

### B4.5 Paiements (`payments`)

**Donation**

| Champ | Type | Règles |
|---|---|---|
| id | UUID | |
| short_ref | Texte(8) | Référence courte lisible, unique (affichée sur le reçu) |
| donor | → User | Facultatif (don sans compte) |
| donor_name | Texte(120) | Facultatif |
| donor_phone | Texte(16) | Pour le reçu ; jamais exposé publiquement |
| is_anonymous | Booléen | |
| quartier | → Quartier | |
| project | → Project | Facultatif |
| partner | → Partner | V2 |
| amount | Montant | > 0 ; montant destiné au quartier ou au projet |
| fee_amount | Montant | Frais réels communiqués par l'agrégateur |
| cover_fees | Booléen | |
| platform_tip | Montant | ≥ 0, contribution volontaire |
| total_charged | Montant | Montant réellement débité au donateur |
| method | Choix [AIRTEL_MONEY, MOOV_MONEY, ZAMANI_CASH, CARD, CASH] | |
| provider | Texte(30) | Code de l'agrégateur |
| provider_ref | Texte(100) | Unique, facultatif |
| idempotency_key | UUID | Unique (RG-DON-07) |
| status | Choix [PENDING, SUCCEEDED, FAILED, EXPIRED, REFUNDED, CANCELLED] | |
| message | Texte(140) | V2 |
| recorded_by | → User | Trésorier, pour les dons en espèces (V2) |
| created_at, confirmed_at | Date-heure | |

**Payout** — paiement sortant vers un fournisseur : id · expense (→ Expense) · amount · method · phone · provider · provider_ref (unique) · status (Choix [PENDING, SUCCEEDED, FAILED]) · attempts · last_error · created_at · completed_at.

**WebhookEvent** — notification reçue d'un agrégateur : id · provider · external_id · payload (JSON) · signature_ok · processed_at · error · created_at. Unique (provider, external_id).

**ReconciliationReport** — réconciliation quotidienne : date · provider · ledger_total · provider_total · difference · details (JSON) · status (Choix [OK, MISMATCH]) · created_at.

**Partner** (V2) : id · name · type (Choix [ENTREPRISE, MAIRIE, ONG, AUTRE]) · logo (→ Media) · website · contact_phone · user (→ User, compte partenaire) · created_at.

**MatchingOffer** (V2) — doublement des dons : partner · quartier · cap_amount · used_amount · starts_at · ends_at · is_active.

### B4.6 Projets (`projects`)

**Project**

| Champ | Type | Règles |
|---|---|---|
| id | UUID | |
| quartier | → Quartier | |
| title | Texte(140) | |
| slug | Texte(160) | Unique |
| description | Texte long | |
| category | Choix [SALUBRITE, EQUIPEMENT, ECLAIRAGE, EAU, VOIRIE, ESPACE_VERT, EDUCATION, AUTRE] | |
| goal_amount | Montant | = somme des lignes de budget, > 0 |
| status | Choix [DRAFT, VOTING, FUNDRAISING, IN_PROGRESS, COMPLETED, CANCELLED] | |
| start_date, end_date | Date | |
| created_by | → User | |
| cover | → Media | |
| cancelled_reason | Texte long | |
| completed_at | Date-heure | |
| created_at, updated_at | Date-heure | |

**BudgetItem** : project · label · quantity (Entier > 0) · unit_price (Montant).
**AllocationRequest** — allocation coffre → projet : project · amount · requested_by · approved_by · status (Choix [PENDING, APPROVED, REJECTED]) · created_at · decided_at.
**ProjectUpdate** (V2) : project · author · text · created_at (photos via Media).

### B4.7 Dépenses (`expenses`)

**Expense**

| Champ | Type | Règles |
|---|---|---|
| id | UUID | |
| quartier | → Quartier | |
| project | → Project | Facultatif |
| requested_by | → User | Animateur ou trésorier |
| amount | Montant | > 0 |
| purpose | Texte(255) | |
| supplier_name | Texte(120) | |
| supplier_phone | Texte(16) | Obligatoire si paiement mobile money |
| payout_method | Choix [MOBILE_MONEY, CASH_WITHDRAWAL] | |
| cash_reason | Texte long | Obligatoire si retrait en espèces |
| status | Choix [PENDING_APPROVAL, APPROVED, REJECTED, EXPIRED, PAID, JUSTIFIED, FLAGGED] | |
| poll | → Poll | Si vote requis |
| approved_at, paid_at, justification_due_at, justified_at, flagged_at | Date-heure | |
| created_at, updated_at | Date-heure | |

**ExpenseApproval** : expense · approver · decision (Choix [APPROVE, REJECT]) · comment (obligatoire si refus) · created_at. Unique (expense, approver).
**ExpenseDispute** (V2) : expense · author · reason · status (Choix [OPEN, DISMISSED, UPHELD]) · resolved_by · created_at.
**Tool** (V2) : quartier · name · quantity · condition · expense (→ Expense) · created_at.
**ToolLoan** (V2) : tool · borrower · quantity · borrowed_at · due_at · returned_at.

### B4.8 Séances (`events`)

**Event**

| Champ | Type | Règles |
|---|---|---|
| id | UUID | |
| quartier | → Quartier | |
| project | → Project | Facultatif |
| type | Choix [SALUBRITE, PLANTATION, REPARATION, SENSIBILISATION, AUTRE] | |
| title | Texte(140) | |
| description | Texte long | |
| address | Texte(255) | |
| location | Point GPS | Obligatoire |
| starts_at, ends_at | Date-heure | Durée 30 min à 8 h |
| max_participants | Entier | Facultatif |
| equipment | Texte long | Matériel prévu |
| status | Choix [PLANNED, ONGOING, DONE, VALIDATED, REJECTED, CANCELLED] | |
| checkin_secret | Texte(32) | Secret du QR ; jamais renvoyé par l'API |
| counts_for_ranking | Booléen | Calculé à la création (RG-SEA-01, RG-SEA-02) |
| created_by | → User | |
| closed_at, validated_at | Date-heure | |
| created_at, updated_at | Date-heure | |

**EventParticipant** : event · user · registered_at · checked_in_at · checkin_location (Point GPS) · checkin_offline (Booléen) · device_time (Date-heure déclarée hors ligne) · counts_for_score (Booléen, RG-SEA-06). Unique (event, user).

**EventReview** : event · reviewer · claimed_at · submitted_at · is_valid · cleanliness_score (1 à 5) · comment. Unique (event, reviewer).

### B4.9 Signalements (`reports`)

**Report** : id · quartier (déduit de la position) · author · category (Choix [DECHETS, CANIVEAU, ECLAIRAGE, EAU, VOIRIE, AUTRE]) · description (Texte 280) · location (Point GPS, obligatoire) · status (Choix [OPEN, CONFIRMED, IN_PROGRESS, RESOLVED, REJECTED, DUPLICATE]) · confirmations_count · duplicate_of (→ Report) · resolved_by_event (→ Event) · resolved_by (→ User) · resolved_at · rejected_reason · created_at · updated_at.

**ReportConfirmation** : report · user · created_at. Unique (report, user).

### B4.10 Médias (`uploads`)

**Media**

| Champ | Type | Règles |
|---|---|---|
| id | UUID | |
| owner | → User | |
| purpose | Choix [AVATAR, COVER, BEFORE, AFTER, RECEIPT, QUOTE, REPORT, PROOF, LOGO] | |
| target | Référence générique (type d'entité + identifiant) | Séance, signalement, dépense, projet, quartier, utilisateur |
| original_key | Texte | Fichier original (stockage privé) |
| public_key, thumb_key | Texte | Versions publiées (stockage public) |
| mime_type | Texte(50) | jpeg, png, webp, pdf |
| size_bytes, width, height | Entier | |
| phash | Texte(16) | Empreinte perceptuelle, indexée |
| exif_location | Point GPS | Si présent dans la photo |
| taken_at | Date-heure | Si présent dans la photo |
| received_at | Date-heure | Heure serveur de confirmation de l'envoi |
| status | Choix [PENDING_UPLOAD, PROCESSING, READY, REJECTED] | |
| rejection_reason | Texte | |
| created_at | Date-heure | |

### B4.11 Votes (`polls`)

Pour garantir le secret du vote, **la participation et le choix sont stockés séparément**, sans lien entre eux.

**Poll** : id · quartier · kind (Choix [EXPENSE, PROJECT, ELECTION, SURVEY]) · question · expense (→ Expense) · project (→ Project) · status (Choix [DRAFT, OPEN, CLOSED]) · opens_at · closes_at · eligible_count (membres vérifiés à l'ouverture) · quorum_required · result (Choix [APPROVED, REJECTED, NO_QUORUM], à la clôture) · created_by · created_at.
**PollOption** : poll · label · candidate (→ User, pour les élections).
**PollParticipation** : poll · voter · voted_on (Date, sans heure). Unique (poll, voter). Empêche de voter deux fois.
**PollVote** : poll · option. Aucune référence à la personne. Créé dans la même transaction que la participation.

### B4.12 Classement et gamification (`ranking`)

**Season** : id · name (ex. « Novembre 2026 ») · starts_at · ends_at · status (Choix [ACTIVE, CLOSED]) · closed_at.

**QuartierScore**

| Champ | Type | Règles |
|---|---|---|
| season, quartier | → Season, → Quartier | Unique ensemble |
| eligible | Booléen | RG-CLA-02 |
| activity_raw, participation_raw, cleanliness_raw, resolution_raw, mobilization_raw | Décimal | Valeurs brutes (§ B9) |
| activity, participation, cleanliness, resolution, mobilization | Décimal 0–100 | Rangs percentiles |
| total | Décimal 0–1000 | |
| progression | Décimal | Écart avec la saison précédente |
| rank_national, rank_commune, rank_progression | Entier | |
| is_final | Booléen | Vrai après clôture de la saison |
| computed_at | Date-heure | |

**PointEvent** : id (entier) · user · points (positif ou négatif) · reason (Choix selon § A8.9) · target (référence générique) · created_at.
**Badge** : code (unique) · name · description · icon · for_quartier (Booléen) · rule (Texte : description de la condition).
**UserBadge** : user · badge · awarded_at. Unique (user, badge).
**QuartierBadge** : quartier · badge · season · awarded_at.

### B4.13 Notifications (`notifications`)

**Notification** : id · user · type · title · body · data (JSON : lien vers l'écran) · read_at · created_at.
**DeviceToken** (V2) : user · token (unique) · platform (Choix [ANDROID, WEB]) · created_at.
**SmsMessage** : id · to_phone · template · locale · body · status (Choix [QUEUED, SENT, FAILED]) · provider_ref · error · created_at · sent_at. Conservé 90 jours.

### B4.14 Audit, paramètres, transparence

**AuditLog** (`audit`) — en ajout seul : id (entier) · actor (→ User, facultatif) · action (ex. EXPENSE_APPROVED, ROLE_CHANGED, QUARTIER_FROZEN) · entity_type · entity_id · before (JSON) · after (JSON) · ip · prev_hash · hash (unique) · created_at.

**Setting** (`parameters`) : key (clé primaire) · value (JSON) · description · updated_by · updated_at. Valeurs par défaut créées par une migration de données (§ A8.17).

**DailyDigest** (`transparency`) — empreinte quotidienne : date (unique) · last_seq · last_hash · transactions_count · created_at.

## B5. Registre comptable

**Principe** : on ne stocke **jamais** un solde modifiable. Le solde d'un compte est toujours la somme de ses lignes dans le registre.

**Comptes**
- `QUARTIER_COFFRE` (un par quartier) et `PROJECT` (un par projet) : l'argent détenu pour la communauté. Leur solde ne peut jamais être négatif.
- `EXTERNAL_DONORS` et `EXTERNAL_PAYEES` : représentent le « monde extérieur » (donateurs, fournisseurs). Un seul de chaque pour toute la plateforme.
- `PAYMENT_FEES` : frais prélevés par l'agrégateur et les opérateurs.
- `PLATFORM` : contributions volontaires au fonctionnement de la plateforme.

**Convention de signe** : montant positif = l'argent **entre** sur le compte ; montant négatif = il en **sort**. La somme des lignes d'une transaction vaut toujours zéro.

**Écritures types**

| Opération | Lignes de la transaction |
|---|---|
| Don de 10 000 au quartier | EXTERNAL_DONORS −10 000 · QUARTIER_COFFRE +10 000 |
| Frais de 150 sur ce don (frais non couverts) | QUARTIER_COFFRE −150 · PAYMENT_FEES +150 |
| Don de 10 000 avec frais couverts (le donateur paie 10 150) | EXTERNAL_DONORS −10 150 · QUARTIER_COFFRE +10 000 · PAYMENT_FEES +150 |
| Contribution plateforme de 200 | EXTERNAL_DONORS −200 · PLATFORM +200 |
| Don direct de 5 000 à un projet | EXTERNAL_DONORS −5 000 · PROJECT +5 000 |
| Doublement partenaire de 5 000 (V2) | EXTERNAL_DONORS −5 000 · QUARTIER_COFFRE +5 000 (type MATCHING, lié au don du partenaire) |
| Allocation de 50 000 au projet | QUARTIER_COFFRE −50 000 · PROJECT +50 000 |
| Paiement fournisseur de 45 000 | PROJECT (ou QUARTIER_COFFRE) −45 000 · EXTERNAL_PAYEES +45 000 |
| Clôture d'un projet avec reliquat de 5 000 | PROJECT −5 000 · QUARTIER_COFFRE +5 000 |
| Remboursement d'un don de 10 000 | QUARTIER_COFFRE −10 000 · EXTERNAL_DONORS +10 000 (type REFUND, motif obligatoire) |
| Correction d'une erreur | Transaction inverse de type ADJUSTMENT, motif obligatoire, validée par un admin |

**Règles d'écriture**
1. **Une seule porte d'entrée** : un service unique du module `ledger` crée les transactions. Aucun autre code n'écrit dans les tables du registre.
2. Contrôles avant écriture : au moins 2 lignes ; aucune ligne à zéro ; somme nulle ; motif présent si REFUND ou ADJUSTMENT.
3. **Sérialisation** : toute écriture prend un verrou consultatif global PostgreSQL (valable pour la transaction en cours). Toutes les écritures du registre passent donc l'une après l'autre, ce qui rend les contrôles de solde fiables.
4. **Solde suffisant** : sous ce verrou, pour chaque compte `QUARTIER_COFFRE` ou `PROJECT` débité, le solde + le mouvement net doit rester ≥ 0. Sinon : refus avec l'erreur `INSUFFICIENT_FUNDS`.
5. **Numérotation** : `seq` = dernier `seq` + 1 (sans trou).
6. **Chaînage** : `prev_hash` = `hash` de la transaction précédente (vide pour la première). `hash` = SHA-256 de la concaténation : `prev_hash`, `seq`, `type`, date de création (ISO 8601 UTC), puis les lignes triées par identifiant de compte (« identifiant:montant »).
7. L'opération métier (ex. statut du don) et l'écriture du registre se font **dans la même transaction de base de données** : soit tout est enregistré, soit rien.

**Protections au niveau de la base** (ajoutées par une migration SQL manuelle)
- Déclencheurs interdisant toute modification ou suppression sur les tables des transactions, des lignes du registre et du journal d'audit.
- Déclencheur différé (vérifié à la validation de la transaction SQL) refusant toute transaction dont la somme des lignes n'est pas nulle.
- Contrainte « montant différent de zéro » sur les lignes.
- Une vue des soldes par compte, utilisée pour l'affichage.

**Contrôle d'intégrité quotidien** : une tâche recalcule toute la chaîne d'empreintes et la somme de chaque transaction. En cas d'anomalie : alerte immédiate aux admins. Sinon : création du `DailyDigest` du jour (dernière empreinte), publié sur la page Transparence.

**Réconciliation** : chaque jour, total des encaissements confirmés dans le registre comparé au relevé de l'agrégateur, opérateur par opérateur. Écart → rapport « MISMATCH » et alerte.

**Dans le back-office** : le registre est consultable, filtrable et exportable, mais **jamais modifiable**. Les remboursements et ajustements passent par des actions dédiées, avec motif et confirmation.

## B6. Paiements

### B6.1 Couche d'abstraction

Le code métier ne connaît jamais un agrégateur en particulier. Il utilise un « fournisseur de paiement » choisi par la configuration (`PAYMENT_PROVIDER`), qui offre ces opérations :

| Opération | Entrée | Sortie |
|---|---|---|
| Initier un encaissement | Référence (id du don), montant total, moyen de paiement, téléphone (mobile money) ou URL de retour (carte), description, URL de notification | Référence du fournisseur ; URL de paiement (carte) ou indication « validez sur votre téléphone » |
| Consulter un encaissement | Référence du fournisseur | Statut (en attente, réussi, échoué), frais réels, données brutes |
| Lire une notification | En-têtes et corps bruts reçus | Signature valide ou non, identifiant de l'événement, référence du fournisseur |
| Initier un paiement sortant | Référence (id du payout), montant, moyen, téléphone du bénéficiaire | Référence du fournisseur |
| Consulter un paiement sortant | Référence du fournisseur | Statut, données brutes |
| Relevé journalier | Date | Liste des opérations réussies (pour la réconciliation) |

**Implémentations**
- **Simulateur (`mock`)** — utilisé en développement, en test et en recette. Comportement : succès 5 secondes après l'initiation ; échec si le montant se termine par 13 ; jamais de réponse (pour tester l'expiration) si le montant se termine par 99 ; frais simulés de 1,5 % arrondis à l'entier supérieur ; il appelle lui-même l'adresse de notification locale.
- **iPayMoney** — implémentation de production, développée quand les accès à l'API sont obtenus (étape 15).
- D'autres fournisseurs pourront être ajoutés sans toucher au code métier.

**Frais affichés avant paiement** : estimation à partir d'un taux par moyen de paiement (paramètre `fees.estimated_rates`). Les frais **réels** sont ceux renvoyés par le fournisseur à la confirmation.

### B6.2 Déroulé d'un don

1. L'application envoie la demande de don avec une **clé d'unicité** (UUID générée par l'application, envoyée dans l'en-tête `Idempotency-Key`). Si la clé existe déjà, l'API renvoie le don existant sans en créer un nouveau.
2. L'API vérifie les règles (montant, quartier ouvert, projet en collecte…), calcule le montant total, crée le don « en attente », puis appelle « initier un encaissement ».
3. L'application affiche l'attente et interroge le statut du don toutes les 3 secondes, pendant 3 minutes au maximum (puis propose « Je vérifierai plus tard »).
4. L'agrégateur envoie une notification : l'API l'enregistre dans `WebhookEvent` (une seule fois par identifiant), vérifie la signature, puis **consulte le statut auprès de l'agrégateur**. Elle ne crédite jamais sur la seule base de la notification.
5. Si le paiement a réussi, dans **une seule transaction de base de données** : don « réussi », frais réels enregistrés, écritures du registre (don, frais, contribution plateforme), journal d'audit. Puis publication de l'événement interne « don réussi » (§ B12).
6. Une tâche vérifie toutes les 5 minutes les dons en attente depuis plus de 10 minutes (au cas où la notification serait perdue) et fait passer en « expiré » ceux sans réponse après 30 minutes.

**Statuts d'un don** : En attente → Réussi | Échoué | Expiré · Réussi → Remboursé · En attente (espèces, V2) → Annulé si non confirmé sous 48 h.

### B6.3 Déroulé d'un paiement sortant (dépense)

1. Dépense « approuvée » → création d'un `Payout` « en attente » → tâche qui appelle « initier un paiement sortant ».
2. Avant l'appel, le solde est revérifié (RG-DEP-01). Si insuffisant : échec, dépense remise en « approuvée » avec alerte.
3. Confirmation du fournisseur (notification + vérification du statut) → dans une seule transaction : `Payout` réussi, écriture du registre, dépense « payée », échéance des justificatifs = maintenant + 7 jours.
4. Échec → nouvelle tentative possible jusqu'à 3 fois, puis alerte aux trésoriers et aux modérateurs.
5. Retrait en espèces (exception) : pas d'appel au fournisseur ; un trésorier déclare le retrait, un second confirme (OTP) ; même écriture au registre.

### B6.4 Sécurité des paiements
- Adresse de notification par fournisseur, protégée par la vérification de signature et, si l'agrégateur publie ses adresses IP, par une liste blanche.
- Toutes les notifications sont conservées (brutes) pour audit.
- Les identifiants de l'agrégateur ne sont jamais dans le code, uniquement dans la configuration du serveur.

## B7. Authentification et droits

**Connexion par OTP**
1. Demande de code : le numéro est normalisé, les limites sont contrôlées (RG-AUTH-03), un code à 6 chiffres est généré, son empreinte (HMAC-SHA256 avec un secret serveur) est enregistrée, le SMS part via le worker.
2. Vérification : comparaison en temps constant, compteur d'essais, usage unique. Si le numéro est inconnu → création du compte (le nom est demandé à l'écran suivant).
3. Réponse : un **jeton d'accès** (JWT signé, 15 minutes, contenant l'identifiant utilisateur et son rôle plateforme) et un **jeton de rafraîchissement** (valeur aléatoire de 256 bits, dont seule l'empreinte SHA-256 est enregistrée dans `AuthSession`).

**Rafraîchissement** : chaque utilisation crée une nouvelle session et révoque l'ancienne (`replaced_by`). Si une session déjà remplacée est présentée : révocation de toutes les sessions de l'utilisateur (RG-AUTH-05).

**Stockage côté application** : sur Android, stockage sécurisé du téléphone (module Capacitor dédié) ; sur la PWA, le jeton de rafraîchissement est dans un cookie sécurisé (HttpOnly, Secure, SameSite=Strict, limité aux routes d'authentification) et le jeton d'accès reste en mémoire.

**Actions sensibles** (RG-AUTH-08) : l'utilisateur demande un OTP « action sensible » lié à une action précise (ex. valider la dépense X). Le code vérifié donne un **jeton d'action** valable 5 minutes pour cette seule action.

**Staff** : connexion au back-office avec téléphone + mot de passe + code TOTP (application d'authentification). Sessions Django classiques, cookies sécurisés, expiration après 2 h d'inactivité.

**Contrôle des droits** : des fonctions de contrôle réutilisables (membre du quartier, rôle dans le quartier, membre vérifié, ancienneté, modérateur…) sont appelées par chaque route. L'interface masque les actions interdites, mais **le serveur vérifie toujours**.

## B8. Séances : présence et anti-triche

**QR de présence**
- À la création d'une séance, un secret aléatoire est généré (jamais renvoyé par l'API).
- L'écran de l'animateur reçoit le **code courant** à 6 chiffres (algorithme TOTP, période de 30 s), calculé par le serveur, et l'affiche sous forme de QR code avec l'identifiant de la séance. L'écran se rafraîchit toutes les 30 s.
- Le participant scanne avec l'application, qui envoie : identifiant de séance, code, position GPS, heure de l'appareil.
- Le serveur accepte le code de la période courante et de la période précédente.

**Contrôles côté serveur** : séance dans sa fenêtre (30 min avant le début → 1 h après la fin) ; code valide ; distance au lieu ≤ 300 m (calcul PostGIS) ; une seule présence par personne ; ancienneté du compte (RG-SEA-06).

**Présence hors ligne** : l'application enregistre le scan, la position et l'heure de l'appareil dans sa file locale. À la synchronisation (sous 24 h), le serveur vérifie que le code était valide **à l'heure déclarée** et que cette heure est dans la fenêtre. La présence est marquée « hors ligne ».

**Photos**
- Empreinte perceptuelle de 64 bits calculée par le worker. Distance de Hamming ≤ 6 avec une photo existante de la plateforme → photo rejetée (« photo déjà utilisée »).
- Heure de référence = heure de réception par le serveur (pas l'heure de l'appareil).
- Si la photo contient une position GPS, elle doit être à moins de 500 m du lieu de la séance ; sinon elle est signalée au modérateur (sans rejet automatique).

**Attribution des revues**
- La séance clôturée entre dans la file des revues de sa commune.
- Un évaluateur éligible (RG-SEA-09) prend une séance : elle lui est réservée 24 h.
- Il ne voit pas la séance s'il a évalué le même quartier lors de sa revue précédente.
- Résultat selon RG-SEA-10 et RG-SEA-11.

**Autres signaux surveillés** (alerte modérateur, sans blocage automatique) : pic d'adhésions (plus de 3 fois la moyenne hebdomadaire) ; nombreux comptes créés depuis le même appareil ou la même adresse IP ; présences de comptes jamais actifs par ailleurs.

## B9. Algorithme du classement

**Éligibilité** : au moins 10 membres (adhésions actives) à la fin de la saison (paramètre `ranking.min_members`).

**Indicateurs bruts** (calculés sur la saison)

| Code | Indicateur | Calcul |
|---|---|---|
| A | Activité | Nombre de séances validées qui comptent pour le classement, plafonné à 8 |
| P | Participation | Nombre de membres du quartier ayant au moins une présence comptée ÷ nombre de membres |
| C | Propreté | Moyenne des notes de propreté des séances validées. Sans séance validée : valeur de la saison précédente − 10 % (0 si aucune) |
| R | Résolution | Signalements résolus ÷ signalements confirmés du quartier pendant la saison (0 si aucun confirmé). Bonus de +10 % (plafonné à 1) si le délai médian de résolution est inférieur à 7 jours |
| M | Mobilisation | Nombre de donateurs uniques (par numéro de téléphone) ÷ nombre de membres. **Le montant ne compte pas** |

**Normalisation** : pour chaque indicateur, chaque quartier éligible reçoit un **rang percentile** de 0 à 100 parmi les quartiers éligibles :
percentile = (nombre de quartiers ayant une valeur strictement inférieure + 0,5 × (nombre de quartiers à égalité − 1)) ÷ (nombre de quartiers éligibles − 1) × 100. S'il n'y a qu'un seul quartier éligible : 100.

**Score** = 10 × (0,30 × A + 0,25 × P + 0,20 × C + 0,15 × R + 0,10 × M), sur 1 000. Les pondérations viennent du paramètre `ranking.weights`.

**Départage** en cas d'égalité : P, puis C, puis ancienneté du quartier.

**Classements produits** : national, par commune (même score, rang calculé dans la commune), et « Meilleure progression » (score de la saison − score de la saison précédente ; seuls les quartiers éligibles les deux saisons).

**Calendrier**
- Score provisoire recalculé toutes les heures et stocké dans Redis (un classement par commune et un national).
- Clôture le 1er de chaque mois à 00 h 30 (heure de Niamey) : calcul définitif, enregistrement des `QuartierScore` (`is_final` vrai), attribution des badges (V2), notifications, ouverture de la saison suivante.

**Exemple pour comprendre** : le quartier X a reçu 2 000 000 FCFA de 12 donateurs pour 300 membres, mais n'a fait qu'une séance avec 15 participants. Le quartier Y a reçu 150 000 FCFA de 90 donateurs pour 200 membres, et a fait 6 séances avec 80 participants. Y devance largement X : le classement mesure l'engagement, pas l'argent.

## B10. API REST

**Conventions**
- Base : `/api/v1/`. Format JSON. Noms de champs en **camelCase** dans le JSON (alias automatiques côté schémas).
- Authentification : en-tête `Authorization: Bearer <jeton d'accès>`. Langue : en-tête `Accept-Language` (fr, ha, dje).
- Pagination par curseur : paramètres `cursor` et `limit` (20 par défaut, 100 au maximum) ; réponse avec `items` et `nextCursor`.
- Erreurs : statut HTTP adapté + corps `{ error: { code, message, details } }`, message traduit dans la langue de l'utilisateur. Codes stables en anglais, par exemple : `VALIDATION_ERROR`, `NOT_AUTHENTICATED`, `FORBIDDEN`, `NOT_FOUND`, `OTP_INVALID`, `OTP_TOO_MANY_ATTEMPTS`, `RATE_LIMITED`, `QUARTIER_NOT_OPEN`, `QUARTIER_FROZEN`, `INSUFFICIENT_FUNDS`, `SELF_APPROVAL_FORBIDDEN`, `CHECKIN_CODE_INVALID`, `CHECKIN_TOO_FAR`, `PHOTO_ALREADY_USED`, `ALREADY_VOTED`, `MEMBERSHIP_CHANGE_LIMIT`.
- Dates en ISO 8601 (UTC). Montants en entiers FCFA. Positions en `{ lat, lng }`.
- Toute route qui crée un mouvement d'argent exige l'en-tête `Idempotency-Key`.
- Documentation OpenAPI générée automatiquement ; l'interface de documentation n'est accessible qu'au staff en production.
- Limites de débit par utilisateur et par adresse IP, plus strictes sur l'authentification et les dons.

**Routes**

| Domaine | Méthode et route | Accès | Rôle |
|---|---|---|---|
| Auth | POST `/auth/otp/request` | Public | Envoyer un OTP |
| | POST `/auth/otp/verify` | Public | Vérifier l'OTP, obtenir les jetons |
| | POST `/auth/refresh` · POST `/auth/logout` | Public / connecté | Renouveler / fermer la session |
| | POST `/auth/action-otp/request` · POST `/auth/action-otp/verify` | Connecté | Jeton d'action sensible |
| Moi | GET, PATCH `/me` | Connecté | Profil, langue |
| | GET `/me/donations` · `/me/events` · `/me/reports` · `/me/points` · `/me/badges` | Connecté | Mon historique |
| | GET `/me/notifications` · POST `/me/notifications/read` | Connecté | Notifications |
| | POST `/me/devices` (V2) · DELETE `/me` (V2) · GET `/me/export` (V2) | Connecté | Push, suppression, export |
| Géographie | GET `/regions` · GET `/communes` · GET `/quartiers` | Public | Référentiel, recherche |
| | GET `/quartiers/locate?lat=&lng=` | Public | Détection du quartier |
| | GET `/quartiers/{slug}` | Public | Page quartier complète |
| | GET `/quartiers/{id}/team` | Public | Animateurs et trésoriers |
| Adhésion | PUT `/quartiers/{id}/membership` | Connecté | Rejoindre ou changer de quartier |
| | POST `/membership/verify-gps` | Membre | Vérification par position |
| | POST `/membership/vouch` | Membre vérifié | Parrainer un membre |
| | POST, DELETE `/quartiers/{id}/follow` | Connecté | Suivre |
| Transparence | GET `/quartiers/{id}/ledger` · GET `/projects/{id}/ledger` | Public | Registre |
| | GET `/transparency/summary` · GET `/transparency/digests` | Public | Totaux, empreintes quotidiennes |
| | GET `/quartiers/{id}/trust` | Public | Indicateurs de confiance |
| Dons | POST `/donations` | Public | Créer un don |
| | GET `/donations/{id}` | Public | Statut (montant et statut uniquement) |
| | GET `/donations/{id}/receipt` | Public | Reçu (sans numéro de téléphone) |
| | GET `/payments/fees-estimate` | Public | Estimation des frais |
| | POST `/payments/webhooks/{provider}` | Agrégateur | Notification de paiement |
| | POST `/donations/cash` (V2) | Trésorier | Don en espèces |
| Projets | GET `/quartiers/{id}/projects` · GET `/projects/{slug}` | Public | Liste, détail |
| | POST `/projects` · PATCH `/projects/{id}` | Animateur | Créer, modifier (brouillon) |
| | POST `/projects/{id}/submit` · `/start` · `/complete` · `/cancel` | Animateur (+ trésorier pour annuler) | Changements de statut |
| | POST `/projects/{id}/allocations` · POST `/allocations/{id}/decision` | Trésorier | Allocation depuis le coffre |
| Dépenses | GET `/quartiers/{id}/expenses` · GET `/expenses/{id}` | Public | Liste, détail avec historique |
| | POST `/expenses` | Animateur, trésorier | Demande |
| | POST `/expenses/{id}/decision` | Trésorier ≠ demandeur | Valider ou refuser (jeton d'action) |
| | POST `/expenses/{id}/cash-withdrawal` | Trésorier | Déclarer / confirmer un retrait en espèces |
| | POST `/expenses/{id}/proofs` | Demandeur, trésorier | Déposer les preuves |
| | POST `/expenses/{id}/disputes` (V2) | Membre vérifié | Contester |
| Séances | GET `/quartiers/{id}/events` · GET `/events/{id}` | Public | Liste, détail |
| | POST `/events` · PATCH `/events/{id}` · POST `/events/{id}/cancel` | Animateur | Gérer |
| | POST, DELETE `/events/{id}/registration` | Connecté | S'inscrire |
| | GET `/events/{id}/checkin-code` | Animateur | Code courant du QR |
| | POST `/events/{id}/checkins` | Connecté | Pointer (en ligne ou synchronisation hors ligne) |
| | POST `/events/{id}/close` | Animateur | Clôturer |
| | GET `/reviews/queue` · POST `/reviews/{eventId}/claim` · POST `/reviews/{eventId}` | Évaluateur | Revues |
| Signalements | GET `/reports` (filtres : zone visible, statut, catégorie, quartier) · GET `/reports/{id}` | Public | Liste, carte, détail |
| | POST `/reports` · POST `/reports/{id}/confirmations` | Connecté | Créer, confirmer |
| | POST `/reports/{id}/resolve` | Animateur, modérateur | Résoudre (photo après) |
| Médias | POST `/media/uploads` | Connecté | Obtenir une adresse d'envoi |
| | POST `/media/{id}/confirm` | Propriétaire | Confirmer l'envoi |
| Votes | GET `/quartiers/{id}/polls` · GET `/polls/{id}` | Public | Liste, résultats après clôture |
| | POST `/polls/{id}/vote` | Membre vérifié du quartier | Voter |
| Classement | GET `/seasons` · GET `/rankings` (portée nationale ou commune, saison) · GET `/rankings/progression` | Public | Classements |
| | GET `/quartiers/{id}/score` | Public | Détail du score |
| Divers | GET `/config/public` | Public | Paramètres utiles à l'application (montants suggérés, seuils, version minimale) |

Le back-office (Django Admin) n'utilise pas l'API.

## B11. Tâches planifiées

Heures en heure de Niamey. Toutes les tâches sont idempotentes (les relancer ne produit pas de doublon).

| Tâche | Fréquence | Rôle |
|---|---|---|
| Vérification des dons en attente | Toutes les 5 min | Interroger l'agrégateur au-delà de 10 min ; expirer au-delà de 30 min |
| Vérification des paiements sortants | Toutes les 5 min | Même principe pour les `Payout` |
| Statuts des séances | Toutes les 5 min | Passer en « en cours » à l'heure de début |
| Rappels de séance | Toutes les 15 min | Rappel la veille à 18 h et 1 h avant |
| File des revues | Toutes les 15 min | Libérer les réservations de plus de 24 h ; envoyer en modération les séances sans revue depuis 72 h |
| Clôture des votes | Toutes les 5 min | Calculer le résultat, appliquer les conséquences (dépense, projet) |
| Échéances des dépenses | Toutes les heures | Expirer les demandes de plus de 7 jours ; rappel à J+5 ; passage en « signalée » à J+7 |
| Fin de mandat | Chaque jour à 01 h 00 | Remettre en « membre » les rôles échus, prévenir le quartier et les modérateurs |
| Score provisoire | Toutes les heures | Recalcul et mise à jour de Redis |
| Clôture de saison | Le 1er du mois à 00 h 30 | Classement final, badges, notifications, nouvelle saison |
| Contrôle d'intégrité et empreinte du jour | Chaque jour à 00 h 05 | Vérifier la chaîne, créer le `DailyDigest` |
| Réconciliation | Chaque jour à 02 h 00 | Comparer registre et relevé de l'agrégateur |
| Signaux anti-triche | Chaque jour à 03 h 00 | Pics d'adhésion, comptes multiples |
| Nettoyage | Chaque jour à 03 h 30 | OTP et sessions expirés, médias jamais confirmés (plus de 24 h), SMS de plus de 90 jours |

La sauvegarde de la base n'est pas une tâche Celery : elle est lancée par le système du serveur (§ B19).

## B12. Événements internes

Les modules communiquent par des événements internes publiés **après** la validation de la transaction de base de données. Chaque réaction est exécutée en tâche de fond.

| Événement | Réactions |
|---|---|
| Don réussi | SMS de reçu · notification in-app · points au donateur · doublement partenaire si offre active (V2) · mise à jour de la progression du projet |
| Don remboursé | SMS au donateur · audit |
| Membre rejoint un quartier | Recalcul du nombre de membres · alerte anti-triche si pic |
| Rôle attribué ou retiré | SMS et notification à la personne · audit · si le quartier n'a plus 2 trésoriers, alerte aux modérateurs |
| Séance créée | Notification aux membres et abonnés |
| Présence validée | Points au participant |
| Séance clôturée | Entrée dans la file des revues · notification aux évaluateurs de la commune |
| Séance validée ou rejetée | Points (évaluateur, participants) · notification · recalcul du score provisoire · résolution des signalements liés |
| Signalement confirmé ou résolu | Points à l'auteur et aux confirmateurs · notifications |
| Dépense créée | SMS et notification aux trésoriers |
| Dépense validée par 2 trésoriers | Si montant ≥ seuil : ouverture du vote (la dépense reste « en attente ») ; sinon : passage en « approuvée » et lancement du paiement |
| Vote de dépense gagné | Passage en « approuvée » et lancement du paiement |
| Dépense payée | Notification aux membres · échéance des preuves |
| Dépense signalée | SMS aux membres et modérateurs · blocage des dépenses |
| Vote ouvert / clos | Notifications · conséquences sur la dépense ou le projet |
| Saison clôturée | Notifications de rang · « Quartier du mois » |

## B13. Sécurité

- **Transport** : HTTPS partout (Caddy, certificats automatiques), HSTS, redirection HTTP → HTTPS.
- **En-têtes** : politique de sécurité du contenu stricte, protection contre l'intégration dans un cadre, pas de détection de type MIME par le navigateur. CORS limité aux domaines de l'application.
- **Authentification** : § B7. Hachage des mots de passe du staff par l'algorithme par défaut de Django (Argon2 recommandé). Double authentification obligatoire pour le staff.
- **Limites de débit** : OTP (RG-AUTH-03), dons (10 par heure par numéro), signalements (RG-SIG-04), API globale (300 requêtes / min par utilisateur, 100 / min par IP non connectée). Stockées dans Redis.
- **Validation** : toutes les entrées validées par des schémas ; tailles maximales sur tous les champs texte ; aucune requête SQL construite par concaténation.
- **Droits** : vérification systématique côté serveur (§ B7). Tests automatiques pour chaque règle de droit.
- **Fichiers** : envoi par adresse présignée à durée courte (10 min) ; types autorisés : JPEG, PNG, WebP, PDF ; 8 Mo maximum ; type réel contrôlé sur le contenu ; ré-encodage systématique des images ; métadonnées supprimées des fichiers publiés.
- **Données personnelles** : numéro jamais public ; noms des donateurs masqués ; journaux sans numéros complets (masqués : +227 ** ** 12 34), sans OTP, sans jetons ; sauvegardes chiffrées.
- **Secrets** : uniquement dans les variables d'environnement du serveur, différents par environnement ; jamais dans le dépôt Git.
- **Back-office** : accessible uniquement en HTTPS, sur un sous-domaine dédié ; toutes les actions journalisées ; comptes staff revus chaque trimestre.
- **Dépendances** : audit automatique en intégration continue (pip-audit côté Python, npm audit côté application) ; mises à jour mensuelles.
- **Revue avant production** : contrôle des points du Top 10 OWASP (injections, contrôle d'accès, authentification, exposition de données, configuration).

## B14. Performance et fonctionnement hors ligne

**Serveur**
- Index sur toutes les colonnes de filtre et de tri ; index spatiaux.
- Pages publiques (classement, page quartier, résumé de transparence) en cache Redis 60 secondes, invalidé lors d'un changement important (don réussi, séance validée).
- Pas de requêtes en boucle : chargement groupé des relations.
- Compression des réponses ; en-têtes de cache sur les fichiers statiques et les images publiées.

**Application**
- Chargement à la demande de chaque fonctionnalité ; JavaScript initial inférieur à 500 Ko compressé.
- Images compressées sur le téléphone avant envoi : 1 600 px maximum, WebP qualité 0,7, environ 300 Ko maximum.
- Miniatures dans les listes ; image complète seulement à l'ouverture.
- Mode « économie de données » : aucune image chargée automatiquement.
- **Service worker** (PWA) : mise en cache de l'application et des dernières pages consultées (accueil, page de mon quartier, classement).
- **File d'attente hors ligne** (stockage local IndexedDB) pour : signalements (avec photo), présences, photos de séance, confirmations de signalement. Envoi automatique au retour du réseau, avec indicateur « en attente d'envoi » et nouvel essai progressif.
- Les dons et les validations de dépenses **ne fonctionnent pas hors ligne** (message clair).
- Brouillons des formulaires sauvegardés localement en continu (coupures, batterie).

## B15. Multilingue

- Langues : français (langue source), haoussa (`ha`), zarma (`dje`).
- **Application** : fichiers de traduction JSON par langue (Transloco). Aucune phrase en dur dans les gabarits. Langue choisie au premier lancement, modifiable dans « Moi ».
- **Serveur** : messages d'erreur de l'API, SMS et notifications traduits avec le système de traduction de Django. Le haoussa et le zarma sont déclarés comme langues personnalisées dans les réglages Django.
- La langue d'un SMS est celle du profil du destinataire (français si inconnue).
- Formats : heure de Niamey, dates « jj/mm/aaaa », montants « 10 000 FCFA » (espace comme séparateur de milliers, aucune décimale).
- **Processus** : chaque nouvelle phrase est d'abord écrite en français ; un fichier listant les phrases manquantes est produit pour les traducteurs ; aucune mise en production avec des traductions manquantes dans les parcours MVP (repli automatique sur le français ailleurs).

## B16. Fichiers et images

**Envoi**
1. L'application demande une adresse d'envoi (type, taille, finalité, entité visée). Le serveur vérifie les droits (ex. seul l'animateur envoie les photos de sa séance) et crée le `Media` « en attente ».
2. L'application envoie le fichier directement au stockage privé, puis confirme.
3. Le worker : contrôle le type réel et la taille ; lit les métadonnées (heure, position) et les enregistre en base ; supprime les métadonnées ; redimensionne (1 600 px max) et convertit en WebP ; crée une miniature de 320 px ; calcule l'empreinte perceptuelle ; vérifie la réutilisation (§ B8) ; publie dans le stockage public ; passe le `Media` en « prêt » ou « rejeté » avec motif.

**Stockage** : un espace privé pour les originaux ; un espace public en lecture pour les versions publiées. Les factures et devis ne sont publiés qu'après masquage manuel éventuel des numéros de téléphone par le modérateur (V2) ; au MVP, le demandeur est invité à ne pas photographier de données personnelles.

**Conservation** : les médias liés à l'argent (devis, factures, preuves) sont conservés aussi longtemps que le registre. Les médias rejetés sont supprimés après 30 jours.

## B17. Journalisation, audit et supervision

- **Journaux applicatifs** au format JSON (une ligne par événement), avec un identifiant de requête. Jamais d'OTP, de jeton, ni de numéro complet.
- **Journal d'audit** (`AuditLog`) pour : argent (dons remboursés, dépenses, allocations, ajustements), rôles, adhésions, gel et dégel, modération, paramètres, connexions du staff. Chaîné par empreintes comme le registre, en ajout seul.
- **Suivi des erreurs** : Sentry ou GlitchTip, côté serveur et côté application.
- **Disponibilité** : Uptime Kuma (ou équivalent) qui interroge une route de santé (base, Redis, stockage, worker).
- **Alertes** (SMS ou WhatsApp à l'équipe, e-mail en complément) : plateforme indisponible ; erreurs en hausse ; échec de notification de paiement ; écart de réconciliation ; anomalie d'intégrité du registre ; file Celery bloquée ; disque à plus de 80 % ; échec de sauvegarde.
- **Tableau de bord** du back-office (ADM-01) alimenté par des requêtes agrégées mises en cache.

## B18. Migration MySQL → PostgreSQL

Contexte : l'ancienne version d'eCitoyen utilise MySQL. Le nouveau modèle de données (§ B4) étant différent, la migration se fait en deux temps : **copie brute**, puis **transformation**.

**Étape 0 — Audit** (fait à l'étape 0 du plan)
- Exporter la structure de la base MySQL (sans les données) et compter les lignes de chaque table.
- Rédiger `docs/audit-existant.md` : fonctionnalités de l'ancienne application, tables, volumes, qualité des données, ce qui est réutilisable.
- Rédiger `docs/migration-mapping.md` : pour chaque table et colonne MySQL, l'entité et le champ cibles, et la transformation à appliquer (ou « abandonné », avec la raison).

**Étape 1 — Copie brute**
- Copier toute la base MySQL dans un schéma séparé `legacy` de la base PostgreSQL avec l'outil **pgloader**, lancé via Docker (rien à installer sous Windows). Options : création des tables et index, remise à niveau des séquences, clés étrangères ; renommage du schéma source en `legacy`.
- Si MySQL tourne sur la machine Windows, utiliser l'adresse spéciale Docker de l'hôte (host.docker.internal) dans les paramètres de connexion.

**Étape 2 — Transformation**
- Une commande d'administration Django `import_legacy`, **rejouable sans créer de doublons**, lit le schéma `legacy` et alimente les nouvelles tables en passant par les services métier :
  - numéros normalisés au format +227XXXXXXXX ; utilisateurs en double fusionnés ;
  - statuts convertis vers les nouveaux choix ;
  - montants convertis en FCFA entiers ;
  - chaque don historique confirmé devient un `Donation` réussi **et** une transaction `DONATION` du registre (libellé « Import historique »), afin que les soldes repartent justes ;
  - les dépenses historiques deviennent des dépenses « justifiées » si une preuve existe, sinon un ajustement documenté est proposé au porteur du projet (pas d'invention).
- Un rapport de migration est produit : comptes avant/après par table, totaux par quartier, lignes rejetées avec leur motif.

**Étape 3 — Contrôles**
- Nombre de lignes par entité (ancien / nouveau), avec explication de chaque écart.
- Somme des dons confirmés par quartier : identique entre ancien et nouveau.
- 20 enregistrements tirés au hasard vérifiés à la main.
- Contrôle d'intégrité du registre au vert.

**Étape 4 — Bascule**
- Annonce, puis mode maintenance → dernier import → contrôles → mise en ligne.
- Base MySQL conservée en lecture seule 30 jours, puis export archivé. Schéma `legacy` supprimé après validation.

**Pièges connus MySQL → PostgreSQL**
- Les compteurs automatiques deviennent des séquences : les remettre à niveau après import.
- Les booléens MySQL (petits entiers 0/1) deviennent de vrais booléens.
- Les dates sans fuseau sont interprétées en heure de Niamey (UTC+1) puis stockées en UTC.
- Les dates « zéro » (0000-00-00) deviennent vides.
- MySQL compare souvent le texte sans tenir compte de la casse, pas PostgreSQL : utiliser des recherches insensibles à la casse là où c'est nécessaire.
- Vérifier l'encodage (accents, emojis).
- Les requêtes SQL écrites à la main dans l'ancienne application ne sont pas réutilisables telles quelles.

## B19. Environnements, configuration et déploiement

**Environnements**

| Environnement | Usage | Particularités |
|---|---|---|
| Local | Développement | PostgreSQL/PostGIS, Redis et MinIO dans Docker ; Django, Celery et l'application lancés en local. PostgreSQL exposé sur le port **5433** pour ne pas entrer en conflit avec un PostgreSQL déjà installé sous Windows. Paiements, SMS et push simulés |
| Recette (staging) | Tests du porteur, recette | Identique à la production, paiements simulés, SMS réels vers une liste blanche de numéros de test |
| Production | Public | Paiements et SMS réels |

**Variables de configuration** (fichier `.env`, un modèle `.env.example` est versionné sans valeurs secrètes)

| Variable | Rôle |
|---|---|
| DJANGO_SECRET_KEY | Clé secrète Django |
| DEBUG | Mode débogage (faux en production) |
| ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS | Domaines autorisés |
| DATABASE_URL | Connexion PostgreSQL/PostGIS |
| REDIS_URL | Connexion Redis |
| S3_ENDPOINT, S3_ACCESS_KEY, S3_SECRET_KEY, S3_PRIVATE_BUCKET, S3_PUBLIC_BUCKET, MEDIA_PUBLIC_BASE_URL | Stockage des fichiers |
| JWT_SECRET, OTP_PEPPER | Secrets d'authentification |
| PAYMENT_PROVIDER | mock ou ipaymoney |
| IPAYMONEY_API_URL, IPAYMONEY_PUBLIC_KEY, IPAYMONEY_SECRET_KEY, IPAYMONEY_WEBHOOK_SECRET | Accès agrégateur (production) |
| SMS_PROVIDER, SMS_API_URL, SMS_API_KEY, SMS_SENDER, SMS_TEST_WHITELIST | Envoi des SMS |
| PUSH_PROVIDER, FCM_CREDENTIALS | Notifications push (V2) |
| SENTRY_DSN | Suivi des erreurs |
| APP_URL, API_URL, ADMIN_URL | Adresses publiques |

**Infrastructure de production**
- Un VPS de départ : 4 cœurs, 8 Go de RAM, 80 Go SSD, Ubuntu LTS, Docker. Pare-feu : seuls les ports 80, 443 et SSH (par clé uniquement) sont ouverts.
- Services Docker : Caddy, Django (Gunicorn), worker Celery, Celery Beat, PostgreSQL/PostGIS, Redis, MinIO.
- Lieu d'hébergement : à choisir après vérification des exigences de la HAPDP sur l'hébergement de données hors du Niger ; un hébergeur local est une option.
- Mise à l'échelle future : séparer la base de données sur un serveur dédié, puis ajouter des workers.

**Déploiement**
- Intégration continue (GitHub Actions) sur chaque demande de fusion : style et erreurs (Ruff), types (mypy), tests Python avec un service PostgreSQL/PostGIS, tests et construction de l'application, audit des dépendances.
- Sur la branche principale : construction des images Docker, envoi au registre GHCR, déploiement automatique en recette.
- Production : déploiement déclenché par une étiquette de version (tag), après validation de la recette. Étapes : récupération des images → migrations de base → fichiers statiques → redémarrage sans coupure → vérification de la route de santé.
- Application Android : APK signé produit par l'intégration continue (clé de signature stockée dans les secrets GitHub).

**Sauvegardes**
- Base de données : sauvegarde complète chiffrée chaque nuit à 02 h 30, copiée hors du serveur. Conservation : 7 sauvegardes quotidiennes, 4 hebdomadaires, 6 mensuelles.
- Fichiers MinIO : synchronisation quotidienne vers un second stockage.
- **Test de restauration chaque mois** sur un serveur jetable, avec compte rendu dans `docs/`.

## B20. Tests

**Outils** : pytest + pytest-django + factory_boy (serveur) ; tests unitaires Angular ; Playwright (bout en bout).

**Couverture minimale** : 90 % sur `ledger`, `payments`, `expenses`, `ranking`, `communities` ; 75 % sur le reste du serveur.

**Tests obligatoires** (chacun cite la règle qu'il couvre)
- Registre : transaction déséquilibrée refusée (service **et** base) ; modification ou suppression d'une ligne refusée par la base ; solde négatif impossible, y compris avec deux écritures simultanées ; chaîne d'empreintes vérifiable ; `seq` sans trou.
- Dons : même clé d'unicité → un seul don ; même notification reçue deux fois → un seul crédit ; notification à signature invalide ignorée ; don crédité uniquement après vérification du statut ; expiration après 30 minutes ; frais couverts correctement répartis.
- Dépenses : auto-validation refusée ; refus d'un trésorier ; vote obligatoire au-dessus du seuil ; quorum non atteint = refus ; fournisseur trésorier refusé ; passage en « signalée » à J+7 et blocage ; coffre gelé bloque les dépenses.
- Séances : code expiré refusé ; présence à plus de 300 m refusée ; double présence refusée ; clôture impossible sans 5 présences et 2 + 2 photos ; photo réutilisée refusée ; logique des revues (valide, invalide, divergente) ; présence hors ligne vérifiée à l'heure déclarée.
- Adhésion : un seul quartier ; changement limité à un par saison ; perte du rôle au changement ; vérification GPS ; parrainage.
- Votes : seul un membre vérifié du quartier vote ; une seule fois ; aucun lien enregistré entre la personne et son choix.
- Classement : calcul des percentiles ; un quartier riche mais peu actif est devancé par un quartier très actif (exemple du § B9) ; quartier non éligible exclu ; départage.
- Auth : limites d'envoi d'OTP ; 5 essais ; rotation et réutilisation des jetons de rafraîchissement ; compte suspendu en lecture seule.
- Droits : pour chaque route, au moins un test « autorisé » et un test « interdit ».

**Bout en bout** (Playwright, sur la PWA en recette) : P1 (inscription), P2 (don simulé), P3 + P4 + P7 (séance complète jusqu'à la validation et la mise à jour du score), P5 (signalement), P6 (dépense avec vote et preuves).

**Charge** : test simple de 200 utilisateurs simultanés sur les pages publiques et les dons simulés, avant la mise en production.

## B21. Données de démarrage

**Migrations de données (présentes aussi en production)**
- Comptes système du registre : EXTERNAL_DONORS, EXTERNAL_PAYEES, PAYMENT_FEES, PLATFORM.
- Paramètres par défaut (§ A8.17).
- Badges (§ A8.9).
- Tâches planifiées de Celery Beat (§ B11).
- Région « Niamey » et ses communes Niamey I à V.

**Import des quartiers réels** : commande `import_quartiers` à partir d'un fichier CSV (colonnes : région, commune, quartier, latitude du centre, longitude du centre, polygone GeoJSON facultatif). Le fichier est fourni par le porteur du projet ; les limites peuvent ensuite être dessinées dans le back-office.

**Données de démonstration (développement et recette uniquement)** : commande `seed_demo` qui crée 20 quartiers fictifs autour de Niamey, 200 utilisateurs fictifs, des rôles, des dons simulés, des séances (dont validées), des signalements, des dépenses à différents statuts et une saison avec un classement. Elle refuse de s'exécuter si `DEBUG` est faux.

## B22. Plan d'implémentation

Chaque étape se termine par une PR, un résumé, les instructions de test et un **stop** pour validation.

| Étape | Contenu | Terminé quand |
|---|---|---|
| 0. Audit de l'existant | Analyse de l'ancienne application et de sa base MySQL ; `docs/audit-existant.md` et `docs/migration-mapping.md` | Les deux documents sont validés |
| 1. Socle | Monorepo, `AGENTS.md`, Docker Compose local, projet Django (réglages, apps vides, format d'erreur, journaux, santé), Celery, Django Ninja et OpenAPI, application Ionic/Angular (onglets, Transloco fr/ha/dje, thème § A11.1), génération du client API, intégration continue | Tout démarre avec les commandes du README ; CI au vert |
| 2. Modèle de données | Toutes les entités MVP du § B4, migrations, protections SQL du registre et de l'audit, migrations de données (§ B21), back-office de base pour chaque entité (registre en lecture seule), `seed_demo` | Migrations appliquées sur une base vide ; back-office navigable avec les données de démo |
| 3. Authentification | OTP (SMS simulé), sessions et rotation, jetons d'action, profil, double authentification du staff ; écrans P1 | CA-AUTH-01 à 04 validés |
| 4. Quartiers et adhésion | Référentiel, recherche, localisation, adhésion, changement, vérification GPS et parrainage, abonnements, états ouvert/gelé, `import_quartiers` ; écrans Accueil, Carte, Page quartier | CA-QRT-01 à 03 validés |
| 5. Registre | Service du registre, soldes, chaînage, contrôle d'intégrité, empreinte quotidienne ; tous les tests du registre | Tests du registre au vert, y compris concurrence |
| 6. Dons et transparence | Couche paiement + simulateur, dons, notifications de paiement, vérification, expiration, reçus, remboursement, réconciliation ; pages Coffre et Transparence ; parcours P2 | CA-DON-01 à 04 validés |
| 7. Médias et projets | Envoi de fichiers, traitement d'images, empreinte perceptuelle ; projets, budgets, allocations, clôture, annulation | CA-PRJ-01 et 02 validés ; photo réutilisée rejetée |
| 8. Séances | Création, inscription, QR rotatif, présence en ligne et hors ligne, photos, clôture, file des revues, revues, modération ; parcours P3, P4, P7 | CA-SEA-01 à 04 validés |
| 9. Signalements | Création, confirmations, carte, résolution, rejet pour abus ; parcours P5 | CA-SIG-01 et 02 validés |
| 10. Classement et points | Saisons, calcul (§ B9), Redis, clôture de saison, points, page « Comment marche le classement ? » | Tests du classement au vert ; classement visible avec les données de démo |
| 11. Dépenses et votes | Demandes, validations avec jeton d'action, votes secrets, paiements sortants simulés, retraits en espèces, preuves, échéances, gel ; parcours P6 | CA-DEP-01 à 04 validés |
| 12. Notifications | Matrice du § A9 complète (SMS simulés, in-app), langues des SMS, plages horaires | Chaque ligne de la matrice MVP testée |
| 13. Back-office complet | Tableau de bord, files de modération, réconciliation, remboursements et ajustements, désignation des rôles, ouverture et gel des quartiers, saisons, paramètres, journal d'audit | Un modérateur peut traiter chaque file sans aide |
| 14. Migration des données | `import_legacy`, rapport, contrôles (§ B18) sur une copie de la base de production | Rapport de migration validé |
| 15. Mise en production | Implémentation iPayMoney, fournisseur SMS réel, revue de sécurité, test de charge, déploiement recette puis production, sauvegardes et supervision, APK signé, recette finale (§ A20) | Conditions Go / No-Go toutes remplies |

Après le MVP : V2 puis V3 selon les priorités du § A8, avec la même méthode.

## B23. Règles impératives (à recopier dans `AGENTS.md`)

**Méthode**
- `docs/SPEC.md` est la source de vérité. En cas de doute ou de contradiction : poser la question, ne pas inventer.
- Suivre le plan du § B22. Une étape = une branche = une PR. À la fin : résumé, comment tester, points ouverts, puis **stop**.
- Toute décision non couverte par la spec est notée dans `docs/decisions.md`.
- Ne jamais développer une fonctionnalité V2 ou V3 avant la fin du MVP.

**Argent (règles absolues)**
- Montants en FCFA entiers. Jamais de nombres à virgule.
- Seul le service du module `ledger` écrit dans le registre.
- Jamais de modification ni de suppression dans le registre ou le journal d'audit ; une correction = une écriture d'ajustement motivée.
- Ne jamais créditer un don sur la seule base d'une notification : toujours vérifier le statut auprès du fournisseur.
- Toute route qui crée un mouvement d'argent exige une clé d'unicité.
- L'écriture du registre et le changement d'état métier se font dans la même transaction de base de données.

**Code serveur**
- Logique métier uniquement dans les services ; les routes API restent fines.
- Chaque route : schéma d'entrée validé, contrôle des droits côté serveur, documentation OpenAPI, tests « autorisé » et « interdit ».
- Tout service externe (paiement, SMS, push, stockage) passe par une interface avec une implémentation simulée utilisée en développement et en test.
- Modifications de la base uniquement par des migrations Django ; le SQL spécial (déclencheurs, vues) dans des migrations SQL dédiées.
- Ruff et mypy sans erreur ; tests au vert avant chaque PR.

**Code de l'application**
- Composants standalone uniquement (pas de NgModule), signals, routes chargées à la demande. Un composant standalone utilisé dans un autre se déclare dans ses imports.
- Client API généré depuis l'OpenAPI ; ne jamais le modifier à la main.
- Aucune phrase en dur : tout passe par les traductions (fr, ha, dje).
- Respect de la charte (§ A11.1) et des principes d'ergonomie (§ A11.2).

**Sécurité et vie privée**
- Jamais de secret dans le dépôt ; jamais de `.env` commité.
- Jamais d'OTP, de jeton ou de numéro complet dans les journaux.
- Numéros de téléphone jamais renvoyés par les routes publiques.
- Le vote reste secret : aucun lien enregistré entre une personne et son choix.

**Commandes à documenter dans le README** : démarrer l'infrastructure locale, lancer le serveur, le worker et Celery Beat, lancer l'application, appliquer les migrations, charger les données de démo, lancer les tests et les contrôles de style, générer le client API.

---

*Fin du document — eCitoyen Niger, cahier des charges et spécifications v2.0.*
