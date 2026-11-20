# Revue proposée — étape 5 : registre [B22.5]

Branche locale : `claude/etape-5-registre`, partie de l'étape 4 (avec les finitions de
l'interface, commit `4bac030`). Aucune étape n'est encore fusionnée dans `main` ; aucun dépôt
distant n'est configuré.

## Résultat

Le service du registre existait depuis l'étape 2 (DEC-033) : seule porte d'écriture, verrou
consultatif global, solde jamais négatif pour un coffre ou un projet, numérotation sans trou,
chaînage SHA-256, protections SQL. Cette étape le complète :

- **Contrôle d'intégrité complet** (`apps/ledger/integrity.py`). Toute la chaîne est recalculée
  à partir des lignes : numérotation, chaînage, lignes, sommes, empreintes, soldes des coffres
  et des projets. Chaque empreinte quotidienne déjà publiée doit toujours correspondre (DEC-071).
- **Empreinte du jour** (TRA-04, B11). La tâche « Contrôle d'intégrité et empreinte du jour » est
  activée à 00 h 05, heure de Niamey. Elle publie le dernier numéro et la dernière empreinte de la
  veille, arrêtés à minuit à Niamey (DEC-072).
- **Alerte immédiate aux administrateurs** en cas d'anomalie : journal d'audit, notification et
  événement critique. Dans ce cas, aucune empreinte n'est publiée.
- **Contrôle à la demande** : `.\scripts\dev.ps1 verify-ledger`.

## Comment tester

```powershell
.\scripts\dev.ps1 infra
.\scripts\dev.ps1 init
.\scripts\dev.ps1 verify-ledger
```

Avec les données de démonstration, la commande répond : « Registre intact : 310 transaction(s) ».
Dans le back-office, la section « Transparence » liste les empreintes quotidiennes publiées.

Contrôles automatiques : `.\scripts\dev.ps1 test-backend`.

## Vérifications faites le 20 novembre 2026

| Contrôle | Résultat |
| --- | --- |
| Ruff, format, mypy strict, `makemigrations --check` | Sans erreur |
| pytest | 129 réussis, couverture 98,3 % ; registre et transparence entre 93 et 100 % (B20 : 90 % exigés pour le registre) |
| Essai réel (base de développement) | 310 transactions de démonstration vérifiées ; empreinte du 19 novembre publiée (n° 310) ; relance sans effet |

Tests du registre exigés par B20 (`backend/tests/test_ledger.py`, en plus de ceux de l'étape 2) :

- **Transaction déséquilibrée** : refusée par le service et par la base (étape 2).
- **Modification ou suppression** : refusée par la base (étape 2). Une falsification directe,
  qui contourne les déclencheurs, est détectée par le contrôle : ligne modifiée, empreinte
  changée, type changé, lignes retirées, transaction supprimée.
- **Solde jamais négatif**, y compris avec deux paiements simultanés sur de vraies connexions :
  l'un passe, l'autre est refusé (`INSUFFICIENT_FUNDS`), et le solde final est exact.
- **Numérotation sans trou** avec six rédacteurs simultanés (30 transactions : n° 1 à 30) et une
  chaîne vérifiable de bout en bout.
- **Empreinte du jour** : publiée une seule fois, arrêtée à minuit à Niamey. En cas d'anomalie,
  rien n'est publié, les administrateurs sont alertés une seule fois, et une empreinte publiée
  qui ne correspond plus est détectée.

## Points ouverts

- Valider le format de l'empreinte (séparateur « | », DEC-034) avant sa publication sur la page
  Transparence (étape 6).
- La réconciliation avec l'agrégateur arrive avec les paiements (étape 6) ; l'export du registre
  depuis le back-office arrive avec l'étape 13.
- Alerte par SMS ou WhatsApp à l'équipe : avec la supervision (étape 15).
