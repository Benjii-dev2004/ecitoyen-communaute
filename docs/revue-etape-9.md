# Revue proposée — étape 9 : signalements [B22.9]

Branche locale : `claude/etape-9-signalements`, partie de l'étape 8 (commit `dd766db`). Rien n'est
encore validé dans cette branche ; aucun dépôt distant n'est configuré.

## Décisions du porteur

- **Abus (RG-SIG-06)** : 3 rejets pour abus bloquent 30 jours ; le compte repart ensuite de zéro
  (DEC-113).
- **Séance (SEA-10)** : une séance validée résout ses signalements liés, ses photos « après » font
  preuve (DEC-114).
- **Auteur** : jamais affiché publiquement (DEC-115).
- **Confirmation** : à moins de 500 m du lieu, position vérifiée (DEC-116).

## Résultat

**Serveur**

- **Création** (SIG-01, RG-SIG-01, RG-SIG-04) : catégorie, position, description facultative ;
  quartier déduit du lieu ; 10 par jour au plus ; clé d'envoi pour les envois rejoués hors ligne.
- **Publication** : le signalement devient public quand sa photo est vérifiée par le worker (photo
  déjà utilisée refusée, photo prise à plus de 500 m signalée au modérateur) (DEC-117).
- **Confirmations** (SIG-02, RG-SIG-03) : « moi aussi » sur place ; la 3e fait passer à « confirmé »
  ; l'auteur et les confirmateurs sont prévenus.
- **Résolution** (SIG-05, RG-SIG-05) : par un animateur du quartier ou un modérateur, photo « après »
  obligatoire ; ou par une séance validée.
- **Modération** (RG-SIG-02, RG-SIG-06) : actions du back-office « Rejeter le signalement » (abus,
  personne visible, hors sujet) et « Marquer comme doublon » ; un rejet retire les photos publiques.
- **Liste et carte** (SIG-04) : filtres par statut, catégorie, quartier et zone visible.

**Application**

- **P5** : Agir, « Signaler un problème » : photo, catégorie, position automatique et ajustable,
  description.
- **Page signalement** : photo, étapes du suivi, « Moi aussi, je le vois », résolution avec photo
  « après », séance liée.
- **Carte** : couche des signalements, couleur par statut, fiche au toucher.
- **Listes** : `/signalements` filtrable, section sur la page quartier, « Mes signalements » dans
  Moi.
- **Séance** : l'animateur choisit les signalements qu'elle traite.
- **Hors ligne** (B14) : signalement, photo et confirmations attendent sur le téléphone ;
  « Pas de réseau : votre signalement sera envoyé dès le retour de la connexion. »

**Corrections trouvées en testant**

- File hors ligne : après une coupure pendant l'envoi de la photo, le téléphone oubliait que le
  signalement était déjà créé.
- Formulaires de signalement et de séance : à 375 px, les cartes de catégorie dépassaient à droite
  (DEC-125).
- Carte sans quartier référencé : l'encadré d'information empêchait de toucher les points.

## Comment tester

```powershell
.\scripts\dev.ps1 infra
.\scripts\dev.ps1 init
.\scripts\dev.ps1 backend
.\scripts\dev.ps1 worker
.\scripts\dev.ps1 frontend
```

Les commandes `backend`, `worker` et `frontend` se lancent chacune dans son propre terminal.

1. Se connecter avec un numéro de démonstration, avec l'indicatif (`+227 00 00 00 03`).
2. Agir, « Signaler un problème » : photo, catégorie, position, puis « Envoyer le signalement ».
3. Depuis un autre compte, ouvrir le signalement et toucher « Moi aussi, je le vois » (à moins de
   500 m du lieu).
4. Avec un animateur du quartier : ajouter une photo « après », puis « Marquer comme résolu ».
5. Carte : les signalements de la zone visible apparaissent ; toucher un point ouvre sa fiche.
6. Back-office, **Signalements** : actions « Rejeter le signalement » et « Marquer comme doublon ».

Contrôles automatiques : `.\scripts\dev.ps1 test-backend`, `.\scripts\dev.ps1 test-frontend`,
`.\scripts\dev.ps1 e2e`.

## Vérifications faites

| Contrôle | Résultat |
| --- | --- |
| Ruff, format, mypy strict, `makemigrations --check` | Sans erreur |
| pytest | 226 réussis, couverture 98 % ; voir le point ouvert sur la réconciliation |
| Vitest et compilation de production | 57 tests réussis ; aucun avertissement de budget ; JavaScript initial 190 Ko compressé, JavaScript complet 466 Kio (limite 500) |
| Playwright | 47 réussis, dont 7 nouveaux : P5, P5 hors ligne, « moi aussi », résolution, carte, séance, liste |
| Essai réel (serveur, worker, MinIO) | 20 contrôles sur 20 : invisible avant la photo, photo vérifiée puis publiée, ni nom ni numéro de l'auteur, photo réutilisée refusée, confirmation à 1,1 km refusée, 3e confirmation « confirmé » et 4 personnes prévenues, résolution refusée sans photo « après » puis acceptée, séance liée puis annulée, carte de la zone |
| Navigateur à 375 px | Formulaire, page signalement, page quartier, Mes signalements, carte |

Critères d'acceptation :

| Critère | Test |
| --- | --- |
| CA-SIG-01 | `test_ca_sig_01_third_confirmation_confirms`, Playwright, essai réel |
| CA-SIG-02 | `test_ca_sig_02_no_resolution_without_an_after_photo`, Playwright, essai réel |

Chaque nouvelle route a au moins un test « autorisé » et un test « interdit ».

## Points ouverts

- **Test fragile** : `test_b5_daily_reconciliation` (dons, étape 6) a échoué une fois pendant la
  suite complète, puis réussi à quatre relances, dont une suite complète. Cause non trouvée ; ce
  code n'a pas changé à cette étape.
- **Poids de l'application** : 466 Kio sur 500 pour la totalité du JavaScript, contre 444 à
  l'étape 8. Il reste environ 34 Kio pour les étapes 10 à 13.
- **Points gagnés** et indicateur « Résolution » du classement : étape 10.
- **Doublons proches détectés automatiquement** (SIG-06) et export pour les mairies (SIG-07) : V2.
- **Données de développement** : la base contient les signalements et séances « Essai réel étape 9 »
  au quartier « Les Acacias ».
- **Toujours en attente** : traduction en haoussa et en zarma, taux de frais réels (DEC-075), format
  de l'empreinte (DEC-034), séance jamais clôturée.
