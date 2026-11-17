# Correspondance de migration — SPEC B18 / étape 0

Version de travail du 17 novembre 2026, à valider avant toute transformation.

Source : schéma réel MySQL exporté dans `docs/legacy/mysql-schema.sql` et métadonnées dans `docs/legacy/mysql-audit.json`. Les 12 tables et 105 colonnes ont une disposition explicite ci-dessous. Le document décrit une proposition de reprise ; aucun import PostgreSQL ni modification des données source n’a eu lieu.

## Règles communes

- Première copie brute de toutes les tables dans un schéma PostgreSQL `legacy` privé, conformément à B18. « Archive uniquement » signifie absence de cible active MVP ; cela ne demande pas de supprimer la donnée source pendant cet audit.
- Les fichiers de données brutes, identifiants et documents personnels restent hors Git. Seuls le schéma et les agrégats sont versionnés.
- La suppression finale de `legacy` dépend d’une validation et d’une archive privée contrôlée, avec une politique adaptée aux données personnelles. Aucune durée supplémentaire de conservation des pièces KYC n’est inventée ici.
- Aucun `Donation`, `Payout`, `LedgerTransaction` ou fonds initial ne peut être construit depuis `soutiens` ou `budget_estime`. Il n’existe aucune table financière dans la source auditée. Les exemples d’import financier de B18 ne s’appliquent pas à cette base.
- Clés cibles stables et rapport source/cible pour chaque ligne : table et clé source, cible éventuelle, résultat (`imported`, `merged`, `archived`, `rejected`) et motif. Rapport contenant des données individuelles : privé, hors Git.
- Aucune fusion de comptes, résolution de quartier, troncature de texte, conversion de statut ou attribution de rôle silencieuse. Les cas non décidés restent dans l’archive ; ils ne sont pas supprimés.
- Les imports ne déclenchent ni SMS de bienvenue, ni points, ni votes, ni classement rétroactif. La commande devra avoir une politique explicite de neutralisation de ces effets, tout en passant par les services et en conservant un audit d’import.
- Fuseaux : le serveur MySQL renvoie `SYSTEM` / `Afr. centrale Ouest`. B18 prévoit Niamey → UTC. Vérifier le fuseau de la connexion d’export et distinguer TIMESTAMP et DATETIME pour éviter une double conversion.

## Correspondance exhaustive

Dans chaque tableau, la conservation brute dans `legacy.<table>.<colonne>` est implicite. La colonne « Cible » décrit uniquement la reprise dans le modèle actif.

### `categories` — 21 lignes, 8 colonnes

| Colonne source | Cible / disposition | Transformation ou raison |
| --- | --- | --- |
| `id_categorie` | Archive privée uniquement | Clé du tableau de correspondance des catégories à valider. |
| `nom` | Archive privée uniquement | Comparer explicitement les 21 catégories aux choix Report.category / Project.category ; pas de correspondance floue automatique. |
| `description` | Archive privée uniquement | Conserver pour aider à qualifier la correspondance ; pas de champ équivalent dans les choix cibles. |
| `type` | Archive privée uniquement | Détermine la famille source ; les_deux nécessite deux correspondances distinctes. |
| `id_service` | Archive privée uniquement | Affectation administrative supprimée du nouveau métier. |
| `actif` | Archive privée uniquement | Conserver pour comprendre les anciennes catégories utilisées ; ne pas créer de statut cible implicite. |
| `created_at` | Archive privée uniquement | Conserver la chronologie de la nomenclature source. |
| `updated_at` | Archive privée uniquement | Conserver la chronologie de la nomenclature source. |

### `commentaires` — 5 lignes, 7 colonnes

| Colonne source | Cible / disposition | Transformation ou raison |
| --- | --- | --- |
| `id_commentaire` | Archive privée uniquement | Pas de modèle Comment dans le MVP spécifié. |
| `id_soumission` | Archive privée uniquement | Conserver le parent pour consultation de l’archive privée. |
| `id_user` | Archive privée uniquement | Conserver l’auteur source ; ne pas exposer sa nouvelle identité. |
| `contenu` | Archive privée uniquement | Pas de migration vers message de don (V2), signalement ou audit public. |
| `visible_public` | Archive privée uniquement | L’ancienne visibilité n’autorise pas automatiquement une nouvelle publication. |
| `created_at` | Archive privée uniquement | Conserver la chronologie source. |
| `updated_at` | Archive privée uniquement | Conserver la chronologie source. |

### `doleances` — 15 lignes, 3 colonnes

| Colonne source | Cible / disposition | Transformation ou raison |
| --- | --- | --- |
| `id_doleance` | Correspondance d’import + archive | Identifiant de l’extension ; la cible Report est commune avec sa soumission parent, pas un deuxième objet. |
| `id_soumission` | Jointure vers soumissions | Jointure exacte ; parent absent ou type incorrect → anomalie, pas d’objet inventé. |
| `urgence` | Archive privée uniquement | Pas de champ équivalent dans Report ; ne pas traduire en statut ou en score. |

### `historique_statuts` — 17 lignes, 7 colonnes

| Colonne source | Cible / disposition | Transformation ou raison |
| --- | --- | --- |
| `id_historique` | Archive privée uniquement | Conserver l’historique administratif dans legacy ; ne pas simuler des actions communautaires passées. |
| `id_soumission` | Archive privée uniquement | Conserver la liaison vers le dossier source et sa correspondance éventuelle. |
| `ancien_statut` | Archive privée uniquement | État source, pas un événement métier cible. |
| `nouveau_statut` | Archive privée uniquement | État source, pas une validation de dépense, de projet ou de séance. |
| `id_user_modificateur` | Archive privée uniquement | Auteur historique, sans attribution de droits nouveaux. |
| `commentaire` | Archive privée uniquement | Texte historique potentiellement privé ; pas de copie brute dans un journal public. |
| `created_at` | Archive privée uniquement | Date source. Un AuditLog d’import sera créé à la date réelle de l’import, sans antidatage. |

### `notifications` — 0 lignes, 7 colonnes

| Colonne source | Cible / disposition | Transformation ou raison |
| --- | --- | --- |
| `id_notification` | Archive privée uniquement | Aucune ligne actuellement ; ne pas rejouer des notifications historiques. |
| `id_user` | Archive privée uniquement | Aucune ligne ; conserver la règle de correspondance User si des données apparaissent avant bascule. |
| `id_soumission` | Archive privée uniquement | Ancien lien administratif ; pas de lien vers une route PHP dans le nouveau produit. |
| `titre` | Archive privée uniquement | Pas d’envoi ou de traduction rétroactive automatique. |
| `message` | Archive privée uniquement | Pas d’envoi de SMS à l’import. |
| `lu` | Archive privée uniquement | État historique ; l’ancien booléen ne donne pas de date read_at précise. |
| `created_at` | Archive privée uniquement | Conserver dans l’archive si de nouvelles lignes sont ajoutées avant la bascule. |

### `pieces_jointes` — 9 lignes, 7 colonnes

| Colonne source | Cible / disposition | Transformation ou raison |
| --- | --- | --- |
| `id_piece_jointe` | Media.id + correspondance d’import | UUID stable ; ne créer la cible que si le fichier et l’objet parent sont importables. |
| `id_soumission` | Media.target | Résoudre la vraie cible Report ou Project. Aucun rattachement à une séance inventée. |
| `nom_fichier` | Archive privée uniquement | Le nom source peut contenir des données personnelles ; nouveau stockage avec clé opaque. |
| `chemin` | Source privée pour Media.original_key | Lecture sous la racine autorisée, présence et contenu vérifiés ; copie privée vers MinIO à l’étape 14, jamais une URL PHP recyclée. |
| `type_mime` | Media.mime_type après vérification | Recalculer depuis les octets ; la métadonnée historique seule ne suffit pas. |
| `taille_octets` | Media.size_bytes après vérification | Recalculer sur le fichier importé ; produire un rejet explicite si absent ou hors limites. |
| `created_at` | Media.created_at / historique source | Ne pas présenter comme reçu pendant une séance actuelle. received_at sera l’heure d’import ; purpose et statut à qualifier. |

### `projets` — 1 lignes, 8 colonnes

| Colonne source | Cible / disposition | Transformation ou raison |
| --- | --- | --- |
| `id_projet` | Correspondance d’import + archive | Un Project avec sa soumission, pas un deuxième projet par table. |
| `id_soumission` | Jointure vers soumissions | Le parent fournit titre, description, auteur et territoire. |
| `organisation_porteuse` | Archive privée uniquement | Ne crée pas un Partner (V2), un utilisateur ni une autorisation locale. |
| `budget_estime` | Candidat Project.goal_amount, arbitrage MIG-04 | Montant estimé, jamais un don ni un solde. Un budget ligne par ligne est requis pour goal_amount ; pas de ligne fictive. Décimales éventuelles à arbitrer sans arrondi silencieux. |
| `duree_mois` | Archive / qualification des dates du projet | Ne permet pas de déduire start_date et end_date sans date de départ validée. |
| `beneficiaires_estimes` | Archive privée uniquement | Pas de champ équivalent dans Project ; ne devient pas le nombre de membres. |
| `impact_attendu` | Archive / proposition de complément Project.description | Complément seulement après revue ; aucun résultat terrain déduit d’un impact attendu. |
| `plan_mise_en_oeuvre` | Archive / proposition de complément Project.description | Pas de séances automatiques ni de dépenses créées à partir du texte. |

### `services` — 5 lignes, 7 colonnes

| Colonne source | Cible / disposition | Transformation ou raison |
| --- | --- | --- |
| `id_service` | Archive privée uniquement | Conserver la clé et les relations historiques ; aucun Service dans le modèle communautaire. |
| `nom` | Archive privée uniquement | Le nom d’un service administratif ne désigne pas un quartier. |
| `description` | Archive privée uniquement | Description du service historique, hors MVP. |
| `contact_email` | Archive privée uniquement | Coordonnée historique ; aucune publication ni transfert dans les profils. |
| `contact_telephone` | Archive privée uniquement | Coordonnée historique ; ne pas créer un utilisateur à partir de ce contact. |
| `created_at` | Archive privée uniquement | Conserver la date d’origine dans l’archive. |
| `updated_at` | Archive privée uniquement | Conserver la date d’origine dans l’archive. |

### `soumissions` — 16 lignes, 22 colonnes

| Colonne source | Cible / disposition | Transformation ou raison |
| --- | --- | --- |
| `id_soumission` | Report.id / Project.id + correspondance d’import | Une cible conditionnelle selon type, seulement après qualification du dossier ; identifiant stable et traçable. |
| `reference` | Archive + rapport de correspondance | Référence DOL/PRJ historique ; ne jamais la transformer en référence de don. |
| `type` | Sélection du modèle cible | doleance → candidat Report ; projet → candidat Project. Aucun Event ou Donation déduit. |
| `id_user` | Report.author / Project.created_by | Résoudre via la correspondance User. Valeur absente → import bloqué ; ne pas attribuer artificiellement au modérateur. |
| `contact_nom` | Archive privée uniquement | Le nom saisi anonymement ne prouve pas une identité ; aucun compte créé depuis ce seul champ. |
| `contact_telephone` | Archive privée uniquement | Ne constitue pas un compte OTP ni une preuve de propriété du numéro. |
| `contact_email` | Archive privée uniquement | Pas de champ public équivalent ; ne pas injecter dans la description. |
| `titre` | Project.title / qualification de Report.description | Projet : limite 140. Signalement : pas de titre cible ; proposition de conserver titre + description si ≤ 280, sinon arbitrage, sans troncature. |
| `description` | Project.description / Report.description | Conserver le texte après contrôle des données personnelles ; limite Report 280 ; aucune publication automatique de l’ancien contenu. |
| `id_categorie` | Project.category / Report.category | Table explicite de correspondance des catégories ; absence de correspondance → qualification manuelle. |
| `region` | Region.name via référentiel validé | Libellé à rapprocher ; ne pas créer un territoire par rapprochement approximatif. |
| `commune` | Commune.name via référentiel validé | Résoudre dans la région ; le lieu d’un dossier ne définit pas la résidence de son auteur. |
| `quartier` | Report.quartier / Project.quartier | Correspondance avec le référentiel validé, puis contrôle géographique pour Report ; ne pas déduire un polygone de ce texte. |
| `latitude` | Report.location, composante latitude | Coupler à longitude, bornes valides, WGS84 ; absence → dossier à qualifier. Project n’a pas de position propre dans la spec. |
| `longitude` | Report.location, composante longitude | Point construit dans l’ordre longitude, latitude ; jamais remplacer une position manquante par le centre du quartier. |
| `statut` | Report.status / Project.status, arbitrage MIG-02 | Aucun ancien état administratif ne prouve une validation communautaire ; conserver en archive tant que le tableau d’états n’est pas validé. |
| `id_service_affecte` | Archive privée uniquement | Circuit d’affectation abandonné, pas de cible communautaire. |
| `id_agent_instructeur` | Archive privée uniquement | Ne devient ni créateur communautaire ni évaluateur. |
| `resume_ia` | Archive privée uniquement | Pas de champ IA dans le modèle MVP cible ; ne remplace pas la description originale. |
| `id_categorie_suggeree_ia` | Archive privée uniquement | Suggestion non validée ; ne devient pas automatiquement la catégorie cible. |
| `created_at` | Report.created_at / Project.created_at | Conserver après conversion de fuseau contrôlée ; exclure les imports des points et saisons courantes. |
| `updated_at` | Report.updated_at / Project.updated_at | Conserver la date historique ; tracer séparément l’opération d’import. |

### `soutiens` — 6 lignes, 4 colonnes

| Colonne source | Cible / disposition | Transformation ou raison |
| --- | --- | --- |
| `id_soutien` | Archive privée uniquement | Un soutien est un clic social, jamais un don, une voix ni une écriture comptable. |
| `id_soumission` | Archive privée uniquement | Conserver le parent historique ; aucune confirmation ReportConfirmation automatique. |
| `id_user` | Archive privée uniquement | Conserver la relation source ; pas de points ni de droits de vote issus du soutien. |
| `date_soutien` | Archive privée uniquement | Conserver la date historique ; aucun événement de classement nouveau. |

### `users` — 12 lignes, 13 colonnes

| Colonne source | Cible / disposition | Transformation ou raison |
| --- | --- | --- |
| `id_user` | User.id + correspondance d’import | UUID stable obtenu par une correspondance persistante ou déterministe ; jamais réutiliser l’entier comme UUID. Fusion de doublons seulement selon une règle validée. |
| `nom` | User.full_name | Combiner prénom + nom, espaces normalisés ; ne pas tronquer silencieusement si > 120 caractères. |
| `prenom` | User.full_name | Même transformation que nom ; conserver les deux valeurs dans legacy pour contrôle. |
| `email` | Archive privée uniquement | Le compte citoyen cible utilise le téléphone ; aucun email n’est requis dans User au § B4.1. |
| `telephone` | User.phone | Normalisation E.164 avec phonenumbers à l’étape 14 ; numéro invalide ou collision → ligne à résoudre. Aucun numéro inventé. La propriété reste à vérifier par OTP. |
| `mot_de_passe` | Non repris dans User.password | Mot de passe inutilisable pour les citoyens (§ B4.1). Les comptes staff seront provisionnés séparément avec TOTP ; aucun transfert automatique des anciens accès. |
| `role` | User.platform_role, proposition à valider | Aucun agent/admin historique ne devient automatiquement staff ou trésorier. Réaffectation explicitement validée ; compte citoyen proposé pour les comptes repris. |
| `id_service` | Archive privée uniquement | Ne permet de déduire ni résidence ni rôle local. |
| `email_verifie_at` | Archive privée uniquement | Une vérification email ne vérifie ni téléphone ni résidence. |
| `actif` | User.status | Proposition : actif → ACTIVE, inactif → SUSPENDED ; conserver l’interdiction d’écriture. Arbitrage MIG-03 avant import. |
| `doit_changer_mdp` | Archive privée uniquement | Ancien parcours de mot de passe ; sans objet pour la connexion OTP cible. |
| `created_at` | User.date_joined, proposition à valider | Préserver la date d’origine après conversion de fuseau vérifiée ; ne donne aucune ancienneté de résidence vérifiée. |
| `updated_at` | Archive privée uniquement | Aucun champ User.updated_at spécifié ; ne pas ajouter un champ uniquement pour cet import. |

### `verifications_kyc` — 4 lignes, 12 colonnes

| Colonne source | Cible / disposition | Transformation ou raison |
| --- | --- | --- |
| `id_verification` | Archive privée uniquement | Pas de modèle KYC citoyen dans le MVP ; conserver seulement dans l’archive à accès restreint selon la politique à valider. |
| `id_user` | Archive privée uniquement | Conserver la relation historique ; ne crée pas de Membership. |
| `type_piece` | Archive privée uniquement | Donnée d’identité non nécessaire au nouveau parcours citoyen. |
| `numero_piece` | Archive privée uniquement | Donnée sensible ; aucun transfert vers les profils ou journaux publics. |
| `piece_identite_recto` | Archive privée uniquement | Fichier privé ; ne pas le publier dans Media ou recopier automatiquement vers le nouveau stockage. |
| `piece_identite_verso` | Archive privée uniquement | Même règle que le recto. |
| `statut` | Archive privée uniquement | verifie ne devient jamais une résidence vérifiée ou un droit financier. |
| `id_user_verificateur` | Archive privée uniquement | Ancien agent ; aucun rôle de modérateur attribué par déduction. |
| `verifie_at` | Archive privée uniquement | Ne devient pas Membership.verified_at. |
| `motif_rejet` | Archive privée uniquement | Donnée privée historique sans cible communautaire. |
| `created_at` | Archive privée uniquement | Conserver la chronologie privée ; politique de conservation à fixer. |
| `updated_at` | Archive privée uniquement | Conserver la chronologie privée ; politique de conservation à fixer. |

## Données requises absentes de l’ancienne application

| Besoin cible | Constat | Traitement proposé, à valider |
| --- | --- | --- |
| Auteur de Report | 15 soumissions sans compte auteur | Pas de compte fictif ni de rattachement à un numéro non vérifié. Conserver le dossier en archive ou organiser une reprise explicitement autorisée. |
| Position obligatoire de Report | 11 soumissions sans paire GPS | Compléter après vérification terrain ; jamais utiliser arbitrairement le centre du quartier. |
| Photo obligatoire de Report | 11 soumissions sans pièce jointe | Vérifier les dossiers au cas par cas ; ne pas inventer une photo. |
| Téléphone de User | 2 numéros ne passent pas le précontrôle syntaxique | Correction avec le porteur avant import actif ; les 10 autres demandent encore phonenumbers et OTP. |
| Budget détaillé de Project | 1 budget global sans BudgetItem | Recueillir les lignes réelles ; conserver le dossier en archive jusqu’à qualification. |
| Quartiers et résidences | Libellés de lieux seulement, aucune adhésion | Import du référentiel réel via le CSV prévu par B21 ; adhésion effectuée par le citoyen. |
| Vérification de résidence | Ancien KYC d’identité | Aucune équivalence avec GPS, parrainage ou modération de résidence. |

Les groupes « sans auteur », « sans GPS » et « sans pièce jointe » peuvent se recouper : on ne les additionne pas pour déduire le nombre de dossiers importables.

## Statuts historiques : proposition à arbitrer (MIG-02)

| Ancien statut | Question pour une doléance / un projet |
| --- | --- |
| soumis | Le problème existe-t-il encore ? Le projet est-il toujours proposé et repris par un animateur ? |
| en_instruction, affecte | Instruction administrative ≠ confirmation citoyenne, vote ou collecte. |
| valide | Ancienne valeur sans preuve d’un vote communautaire ; pas de correspondance automatique. |
| en_cours | Le travail communautaire n’est pas démontré par le statut administratif. |
| termine | Une résolution ou réalisation cible exige les preuves correspondantes ; aucun point attribué à l’import. |
| rejete | Motif administratif à conserver ; ne pas appliquer automatiquement une sanction d’abus ou créer un projet annulé. |

Politique proposée : conserver ces dossiers en archive pendant la qualification, puis importer seulement ceux dont les champs obligatoires, la reprise et l’état cible ont été validés. La spec ne fixe pas encore cette correspondance ; ce choix n’est pas acté.

## Vérification de la couverture

`python scripts/migrate_legacy/verify_audit.py` compare chaque colonne du relevé réel aux lignes des tableaux ci-dessus. Résultat attendu : 12 tables, 105 colonnes, aucune colonne oubliée ni ajoutée.

Les contrôles d’intégrité, la répétabilité de `import_legacy`, les 20 contrôles manuels et les rapprochements après transformation de B18 restent à réaliser à l’étape 14. Ce document ne déclare pas cette migration terminée.
