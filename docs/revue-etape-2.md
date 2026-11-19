# Revue proposée — étape 2 : modèle de données [B22.2]

Branche locale : `claude/etape-2-modele-donnees`, partie de `codex/etape-1-socle` (l'étape 1 n'est
pas encore fusionnée dans `main`). Ce fichier prépare la description de la PR ; aucun dépôt distant
n'est configuré.

## Résultat

**Entités MVP du § B4**, réparties dans les 17 modules du § B3 :

| Module | Entités |
| --- | --- |
| Comptes | User (photo, points), AuthSession, OtpCode |
| Géographie | Region, Commune, Quartier (centre et limites PostGIS en géographie WGS84) |
| Communautés | Membership, Vouch, Follow |
| Registre | LedgerAccount, LedgerTransaction, LedgerLine, vue des soldes |
| Dons et paiements | Donation, Payout, WebhookEvent, ReconciliationReport |
| Projets | Project, BudgetItem, AllocationRequest |
| Dépenses | Expense, ExpenseApproval |
| Séances | Event, EventParticipant, EventReview |
| Signalements | Report, ReportConfirmation |
| Médias | Media (cible générique) |
| Votes | Poll, PollOption, PollParticipation, PollVote (sans lien entre votant et choix) |
| Classement | Season, QuartierScore, PointEvent, Badge, UserBadge, QuartierBadge |
| Notifications | Notification, SmsMessage |
| Audit, paramètres, transparence | AuditLog, Setting, DailyDigest |

Les entités V2 ne sont pas créées (DEC-031).

**Protections du registre et de l'audit** (migrations SQL dédiées, B5) :
- Aucune modification ni suppression, refusée par la base et par le modèle.
- Toute transaction déséquilibrée ou de moins de deux lignes est refusée à la validation.
- Aucune ligne ne peut valoir zéro.
- Le solde est toujours lu dans une vue, jamais stocké.

**Service du registre** : seule porte d'entrée, avec contrôles, verrou global, solde jamais négatif,
numérotation sans trou et chaînage SHA-256 (DEC-033, DEC-034).

**Données de démarrage** (B21, présentes aussi en production) :
- Les quatre comptes système.
- Les 17 paramètres d'A8.17.
- Les six badges.
- Niamey et ses cinq communes.
- Les 14 tâches planifiées, désactivées jusqu'à leur étape (DEC-036).

**Back-office de base** : chaque entité est consultable en français. L'argent, les votes, la
sécurité, l'audit et les scores y sont en lecture seule (DEC-039).

**`seed_demo`** crée, par défaut :
- 20 quartiers et 200 habitants fictifs ;
- des rôles et des dons passés par le registre ;
- des projets avec allocations ;
- des dépenses à tous les statuts ;
- des séances validées, des signalements et deux votes ;
- deux saisons classées (DEC-041).

La commande refuse de s'exécuter si `DEBUG` est faux et ne fait rien si les données existent déjà.

## Comment tester

```powershell
.\scripts\dev.ps1 infra
.\scripts\dev.ps1 init
.\scripts\dev.ps1 seed
.\scripts\dev.ps1 admin
.\scripts\dev.ps1 backend
```

Ouvrir <http://localhost:8000/admin/> avec le compte créé par `admin`, puis vérifier :

- **Registre** : les comptes et leurs soldes, les transactions et leurs lignes. Aucun bouton
  d'ajout ni de modification.
- **Classement et points** : les deux saisons et leurs scores.
- **Votes** : les bulletins, sans aucun votant.

Contrôles automatiques : `.\scripts\dev.ps1 test-backend`.

## Vérifications faites le 19 novembre 2026

| Contrôle | Résultat |
| --- | --- |
| Migrations | Appliquées sur la base de développement, puis sur une base vide par la suite de tests ; `makemigrations --check` sans changement |
| Ruff, format, mypy strict | Sans erreur (code, configuration et tests) |
| pytest | 46 réussis, couverture 98,9 % |
| `seed_demo` (base de développement) | 20 quartiers, 200 utilisateurs, 182 dons, 59 séances, 71 signalements, 42 dépenses, 14 projets ; 310 transactions du registre, chaîne d'empreintes intacte, aucun solde négatif, aucune transaction déséquilibrée ; deuxième exécution sans effet |
| Back-office | Toutes les listes et fiches s'ouvrent avec les données de démo (test automatique et contrôle visuel) ; ajout et modification refusés sur le registre, les dons, les votes, l'audit et les points |

Tests ajoutés (`backend/tests/test_data_model.py`) :

- **Données de démarrage** : comptes système, paramètres, badges, communes et tâches désactivées.
- **Registre** :
  - numérotation et chaînage, et huit cas de transaction refusée ;
  - solde jamais négatif, écriture hors du service refusée ;
  - modifications et suppressions SQL bloquées, transaction déséquilibrée refusée par la base.
- **Journal d'audit** : en ajout seul.
- **Contraintes du modèle** et secret du vote.
- **`seed_demo`** : refus si `DEBUG` est faux, puis cohérence complète du jeu créé.
- **Back-office** : toutes les pages, et le registre en lecture seule.

## Points ouverts

- Séparateur de l'empreinte du registre à valider (DEC-034).
- SPEC-03 (texte des SMS contenant un code) à trancher à l'étape 3 ; texte masqué dans le
  back-office en attendant.
- Protection contre TRUNCATE avec les rôles de la base de production (DEC-035).
- Badges : définitions seulement, attribution en V2 (DEC-037).
- Points SPEC-01, SPEC-02, SPEC-04 à SPEC-06 toujours à arbitrer avant leurs modules.
- Sous Windows, Ubuntu WSL s'arrête quand il est inactif : relancer `infra` si la base ne répond
  plus (README).
