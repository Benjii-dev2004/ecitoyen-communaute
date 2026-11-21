# Revue proposée — étape 7 : médias et projets [B22.7]

Branche locale : `claude/etape-7-projets`, partie de l'étape 6 (commit `c02bd37`). Rien n'est
encore validé dans cette branche ; aucun dépôt distant n'est configuré.

## Résultat

**Médias (B16, B8)**

- **Envoi direct** : l'application demande une adresse d'envoi (`POST /media/uploads`) ; le serveur
  vérifie d'abord les droits selon l'entité visée. Le fichier part ensuite directement dans l'espace
  privé, par un formulaire signé qui impose le type et 10 Mo au plus, puis l'application confirme
  l'envoi (`POST /media/{id}/confirm`). L'heure de référence est celle du serveur (DEC-086).
- **Traitement par le worker** : il vérifie le type réel, puis lit l'heure de prise de vue et la
  position (gardées en base, jamais publiées). Il retire toutes les métadonnées et publie un WebP de
  1 600 px avec une miniature de 320 px (DEC-087).
- **Photo réutilisée refusée** : empreinte perceptuelle de 64 bits, refus à 6 bits d'écart ou moins
  avec une photo de preuve déjà sur la plateforme, même réduite ou réenregistrée (DEC-088).
- **Suivi et nettoyage** : l'application suit le traitement (`GET /media/{id}`). Les médias jamais
  confirmés sont supprimés après 24 h, les médias refusés après 30 jours (DEC-089).

**Projets (A8.5)**

- **Brouillon** : un animateur crée un brouillon dans son quartier (titre, catégorie, description,
  dates, budget ligne par ligne). L'objectif est toujours la somme des lignes (RG-PRJ-01,
  CA-PRJ-01).
- **Cycle de vie** (PRJ-02, DEC-092) :
  - à la soumission, un projet d'au moins 100 000 FCFA passe « en vote » (RG-PRJ-02) ; les autres
    passent « en collecte », 3 au plus par quartier (RG-PRJ-03) ;
  - puis le projet passe « en cours », et enfin « terminé ».
- **Allocations du coffre** (RG-PRJ-04, DEC-093) : un trésorier demande, un second trésorier décide
  avec le code reçu par SMS. Le mouvement coffre → projet et la décision sont enregistrés dans la
  même transaction, avec une clé d'unicité.
- **Clôture** avec au moins 2 photos « après » (RG-PRJ-05). Le reste des fonds retourne au coffre
  et le solde du projet tombe à zéro (CA-PRJ-02).
- **Annulation** (RG-PRJ-06) : l'animateur la demande avec un motif, un trésorier la confirme. Le
  reste des fonds retourne au coffre et les donateurs sont prévenus par SMS et dans l'application.
- **Back-office** : l'argent, le statut et le budget y sont en lecture seule (DEC-096).

**Application**

- **Page projet** (`/p/<adresse>`) :
  - progression animée (PRJ-03) et budget ligne par ligne ;
  - photos avant et après, avec envoi et refus expliqué ;
  - allocations avec confirmation par code SMS ;
  - registre du projet ;
  - actions de l'équipe (soumettre, démarrer, terminer, annuler).
- **Formulaire de projet** : l'objectif se recalcule à chaque saisie et le seuil de vote est
  signalé. La couverture s'ajoute après la création du brouillon.
- **Projets sur la page quartier**, et « Créer un projet » ouvert aux animateurs dans Agir.
- **Don à un projet** : il réutilise le parcours P2 ; un projet clos propose de donner au coffre
  du quartier à la place (RG-DON-03).

## Comment tester

```powershell
.\scripts\dev.ps1 infra
.\scripts\dev.ps1 init
.\scripts\dev.ps1 backend
.\scripts\dev.ps1 worker
.\scripts\dev.ps1 frontend
```

Les commandes `backend`, `worker` et `frontend` se lancent chacune dans son propre terminal.

Se connecter avec le numéro d'un animateur de la démonstration (back-office, section
« Adhésions »), puis :

1. Ouvrir son quartier et toucher « Nouveau projet ».
2. Chiffrer quelques lignes, créer le brouillon, ajouter une photo et le soumettre.
3. Envoyer deux fois la même photo : la seconde est refusée.

Contrôles automatiques : `.\scripts\dev.ps1 test-backend`, `.\scripts\dev.ps1 test-frontend`,
`.\scripts\dev.ps1 e2e`.

## Vérifications faites le 20 novembre 2026

| Contrôle | Résultat |
| --- | --- |
| Ruff, format, mypy strict, `makemigrations --check` | Sans erreur |
| pytest | 178 réussis, couverture 98 % ; projets et médias 99 % (82 à 100 % par fichier) |
| Vitest et compilation de production | 33 tests réussis ; aucun avertissement de budget ; JavaScript compressé 356 Kio (limite 500) |
| Playwright | 31 réussis, dont 4 nouveaux : page projet et don au projet, budget et objectif, allocation avec code SMS, photo refusée |
| Essai réel (serveur, worker, MinIO) | Brouillon créé ; objectif recalculé de 34 000 à 36 000 FCFA (CA-PRJ-01) ; photo envoyée directement à MinIO (HTTP 204), traitée par le worker et publiée en WebP ; la même photo, réduite, est refusée (`PHOTO_ALREADY_USED`) ; soumission « en collecte ». Page projet vérifiée dans le navigateur à 375 px. |

Critères de fin d'étape :

| Critère | Test |
| --- | --- |
| CA-PRJ-01 | `test_ca_prj_01_budget_line_change_updates_the_goal`, Playwright « l'objectif suit », essai réel |
| CA-PRJ-02 | `test_ca_prj_02_completion_returns_the_rest_to_the_coffre` : solde du projet à zéro, reliquat au registre du coffre |
| Photo réutilisée rejetée | `test_b8_reused_photo_is_rejected`, Playwright, essai réel |

Chaque nouvelle route a au moins un test « autorisé » et un test « interdit ».

## Points ouverts

- **Projets « en vote »** : ils attendent le module des votes (étape 11).
- **Demande d'annulation** : la spécification ne prévoit ni son refus par un trésorier, ni son
  retrait par l'animateur. Elle reste donc en attente jusqu'à sa confirmation.
- **Stockage en production** : l'envoi direct depuis le navigateur demande des règles d'origine
  (CORS) et un fournisseur S3, à régler à l'étape 15. En aperçu sur un téléphone du même Wi-Fi,
  l'adresse d'envoi locale (127.0.0.1) n'est pas joignable.
- **Données de développement** : l'essai réel a laissé dans la base de développement un projet
  « Essai réel étape 7 » (quartier « Les Baobabs ») avec une photo.
- **Toujours en attente de validation** : taux de frais réels (DEC-075), format de l'empreinte
  (DEC-034), traduction en haoussa et en zarma.
