# Revue proposée — étape 8 : séances [B22.8]

Branche locale : `claude/etape-8-seances`, partie de l'étape 7 (commit `0ab126e`). Rien n'est
encore validé dans cette branche ; aucun dépôt distant n'est configuré.

## Décisions du porteur

- **Photo envoyée en retard (SPEC-04)** : elle est gardée et marquée « en retard ». S'il ne manque
  qu'elle, l'animateur peut clôturer et un modérateur accepte ou rejette la séance (DEC-098).
- **Comptes de moins de 24 h** : ils comptent pour les 5 présences de clôture, pas pour le score du
  quartier (DEC-099).

## Résultat

**Serveur**

- **Séances** (SEA-01) : création par un animateur, modification, annulation, membres et abonnés
  prévenus. Une séance compte au classement si le quartier est ouvert, si elle est créée 24 h avant
  et dans la limite de 3 par semaine (DEC-103).
- **Inscription** (SEA-02) et **rappels** la veille et 1 h avant (SEA-03), sans SMS entre 21 h et
  7 h (DEC-106).
- **QR rotatif** (SEA-04, RG-SEA-03) : code à 6 chiffres renouvelé toutes les 30 s, affiché à
  l'animateur seulement, jamais journalisé. Un code de plus de 60 s et un pointage à plus de 300 m
  sont refusés (DEC-100).
- **Présence hors ligne** (SEA-05) : le code est vérifié à l'heure déclarée, dans la fenêtre de la
  séance et dans les 24 h (DEC-101).
- **Photos** (SEA-06) : mêmes contrôles qu'à l'étape 7. Une photo déjà utilisée est refusée, une
  photo prise à plus de 500 m est signalée au modérateur sans être rejetée (DEC-107).
- **Clôture** (RG-SEA-07) : 5 présences, 2 photos avant et 2 après reçues à temps.
- **Revue croisée** (SEA-08, RG-SEA-09, RG-SEA-10) : évaluateur vérifié depuis 30 jours, d'un autre
  quartier de la commune, réservation de 24 h. Une revue valide valide la séance ; deux invalides
  la rejettent ; deux avis contraires partent chez le modérateur (DEC-104).
- **Modération** (SEA-09) : action dédiée au back-office, avec motif et note (DEC-105).
- **Tâches planifiées** activées : statuts, rappels et file des revues.

**Application**

- **P3** : formulaire avec point sur la carte, page séance, QR plein écran, liste de contrôle avant
  la clôture.
- **P4** : inscription, scan du QR à la caméra ou saisie du code, résultat clair.
- **P7** : file des revues, puis évaluation avec photos, lieu, verdict, note et commentaire.
- **Hors ligne** (B14) : file locale des présences et des photos, envoi automatique au retour du
  réseau, service worker pour ouvrir l'application sans connexion.
- **Photos allégées sur le téléphone**, en gardant leur date et leur position (DEC-102).
- Séances sur la page quartier, « Mes séances » dans Moi, actions ouvertes dans Agir.

**Correction hors périmètre, trouvée pendant les tests** (DEC-109) : des jetons de connexion tout
neufs étaient refusés au hasard (401) quand l'horloge reculait. L'horloge de WSL a reculé de 2,5 s
pendant la mesure ; deux serveurs légèrement décalés auraient produit le même effet en production.
L'expiration reste contrôlée.

## Comment tester

```powershell
.\scripts\dev.ps1 infra
.\scripts\dev.ps1 init
.\scripts\dev.ps1 backend
.\scripts\dev.ps1 worker
.\scripts\dev.ps1 beat
.\scripts\dev.ps1 frontend
```

Les commandes `backend`, `worker`, `beat` et `frontend` se lancent chacune dans son propre terminal.

1. Se connecter avec le numéro d'un animateur de la démonstration (back-office, « Adhésions »).
2. Agir, « Proposer une séance », avec un début dans quelques minutes, puis « Afficher le QR ».
3. Depuis un autre compte, « Pointer ma présence » et saisir le code. La position doit être à moins
   de 300 m du lieu.
4. Pour tester la caméra, utiliser `localhost` ou HTTPS.

Le détail est dans le README, section « Organiser une séance ».

Contrôles automatiques : `.\scripts\dev.ps1 test-backend`, `.\scripts\dev.ps1 test-frontend`,
`.\scripts\dev.ps1 e2e`.

## Vérifications faites

| Contrôle | Résultat |
| --- | --- |
| Ruff, format, mypy strict, `makemigrations --check` | Sans erreur |
| pytest | 209 réussis, couverture 98 % ; module des séances 99 % |
| Vitest et compilation de production | 51 tests réussis ; aucun avertissement de budget ; JavaScript initial 190 Ko compressé, JavaScript complet 443 Kio (limite 500) |
| Playwright | 39 réussis, dont 8 nouveaux : P3, P4, refus à distance, hors ligne, QR, photos en retard, P7, compte non éligible |
| Essai réel (serveur, worker, MinIO) | Séance créée, 12 membres prévenus ; code refusé à un simple membre ; pointage à 500 m et code de plus de 60 s refusés ; 4 photos traitées, photo réutilisée refusée ; clôture refusée à 4 présences, acceptée à 5 ; revue valide : séance validée, 6 personnes prévenues |
| Hors ligne (version de production) | Service worker actif ; page de pointage ouverte sans réseau |
| Navigateur à 375 px | Agir, formulaire et carte, page séance, QR, pointage |

Critères d'acceptation :

| Critère | Test |
| --- | --- |
| CA-SEA-01 | `test_ca_sea_01_code_older_than_60_seconds_is_refused`, essai réel |
| CA-SEA-02 | `test_ca_sea_02_presence_500_m_away_is_refused`, Playwright, essai réel |
| CA-SEA-03 | `test_ca_sea_03_four_presences_cannot_close`, essai réel |
| CA-SEA-04 | `test_ca_sea_04_photo_used_for_another_session_is_refused`, essai réel |

Chaque nouvelle route a au moins un test « autorisé » et un test « interdit ».

## Points ouverts

- **Séance jamais clôturée** : elle reste « en cours », la spécification ne prévoit pas de délai.
- **Points gagnés** (inscription, présence, revue) : étape 10. **Lien avec les signalements résolus**
  (SEA-10) : étape 9.
- **Caméra** : elle exige HTTPS ou `localhost`. Sur un téléphone en Wi-Fi local, utiliser la saisie
  du code. Les permissions Android arrivent avec l'APK (étape 15).
- **B14 à compléter** : brouillons locaux des formulaires et mode « économie de données ».
- **Poids de l'application** : 443 Kio sur 500 pour la totalité du JavaScript ; à surveiller aux
  prochaines étapes (le JavaScript initial, seul visé par B14, est à 190 Ko).
- **Données de développement** : la base contient les séances « Essai réel étape 8 » (validée) et
  « Essai visuel étape 8 » (annulée), au quartier « Les Acacias ».
- **Toujours en attente de validation** : demande d'annulation de projet sans refus possible, taux
  de frais réels (DEC-075), format de l'empreinte (DEC-034), traduction en haoussa et en zarma.
