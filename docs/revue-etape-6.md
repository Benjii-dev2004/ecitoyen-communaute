# Revue proposée — étape 6 : dons et transparence [B22.6]

Branche locale : `claude/etape-6-dons`, partie de l'étape 5 (commit `f78347e`). Rien n'est encore
validé dans cette branche ; aucun dépôt distant n'est configuré.

## Résultat

**Serveur**

- **Couche de paiement** (`apps/payments/providers.py`) : interface `PaymentProvider` (initier,
  vérifier, lire une notification, relevé du jour) et simulateur utilisé en développement et en
  test (DEC-078). L'implémentation iPayMoney arrive à l'étape 15.
- **Dons** (DON-01 à DON-10) : vers un quartier ouvert ou un projet en collecte, avec ou sans
  compte, clé d'unicité obligatoire (`Idempotency-Key`), frais couverts ou déduits (DEC-075),
  contribution à la plateforme, dix dons par heure et par numéro (DEC-079).
- **Crédit seulement après vérification** auprès de l'agrégateur (RG-DON-02). La notification est
  enregistrée une seule fois. Filets : consultation du statut et tâche `check_pending_donations`,
  puis expiration à 30 minutes (DEC-077). Les écritures du registre et le passage à « réussi »
  sont faits dans la même transaction (DEC-076).
- **Reçus** : SMS (montant, quartier, référence courte, lien) et reçu en ligne public sans numéro
  de téléphone (DON-07, DEC-082). Historique « Mes dons » (DON-08).
- **Remboursement** depuis le back-office, administrateurs seulement, avec motif obligatoire :
  écriture inverse publique et SMS (DON-10, DEC-080).
- **Réconciliation** quotidienne par agrégateur, avec alerte en cas d'écart (DEC-081).
- **Transparence** : registre public par quartier et par projet avec solde après chaque mouvement
  (TRA-01), totaux de la plateforme (TRA-02), indicateurs de confiance (TRA-03), empreintes
  quotidiennes et format de calcul (TRA-04), voir DEC-083.
- **Configuration publique** : montants suggérés, contributions suggérées et limites des dons,
  lus dans les paramètres (DON-04, RG-DON-01, RG-DON-09).
- Onze routes, toutes documentées dans l'OpenAPI, avec client Angular régénéré.

**Application**

- **Parcours P2** (`/q/<quartier>/donner`) : montant, puis opérateur et numéro pré-rempli, puis
  options (anonyme, couvrir les frais, soutenir la plateforme) et récapitulatif des frais estimés.
  Viennent ensuite « Payer », l'attente « Validez le paiement sur votre téléphone » avec la mention
  « Paiement simulé », la confirmation avec les lignes du registre, ou l'échec avec nouvel essai
  (DEC-084).
- **Coffre** (`/q/<quartier>/coffre`) : solde, indicateurs de confiance et registre public page
  après page.
- **Transparence** (`/transparence`), **Reçu** (`/recu/<référence>`, sans compte) et **Mes dons**
  (`/me/dons`).
- **Accès au don** depuis la page quartier (« Donner au coffre », caché pour un quartier en
  constitution), Agir, la carte « Mon quartier » de l'accueil et le profil.
- Textes en fr, ha et dje. Le haoussa et le zarma reprennent le français en attendant leur
  traduction.

## Comment tester

```powershell
.\scripts\dev.ps1 infra
.\scripts\dev.ps1 init
.\scripts\dev.ps1 backend
.\scripts\dev.ps1 worker
.\scripts\dev.ps1 beat
.\scripts\dev.ps1 frontend
```

Les quatre dernières commandes (`backend`, `worker`, `beat`, `frontend`) se lancent chacune dans
son propre terminal.

Ouvrir un quartier ouvert de la démonstration (par exemple « Cité de l'Espoir »), toucher
« Donner au coffre » et suivre le parcours. La confirmation arrive en 5 à 6 secondes. Un total
débité qui se termine par 13 échoue ; un total qui se termine par 99 reste en attente (README,
« Faire un don simulé »).

Contrôles automatiques : `.\scripts\dev.ps1 test-backend`, `.\scripts\dev.ps1 test-frontend`,
`.\scripts\dev.ps1 e2e`.

## Vérifications faites le 20 novembre 2026

| Contrôle | Résultat |
| --- | --- |
| Ruff, format, mypy strict, `makemigrations --check` | Sans erreur |
| pytest | 155 réussis, couverture 98 % ; paiements 90 à 100 % par fichier, transparence 93 à 100 %, registre 99 à 100 % |
| Vitest et compilation de production | 26 tests réussis ; aucun avertissement de budget ; JavaScript compressé 332 Kio (limite 500) |
| Playwright | 27 réussis, dont 5 nouveaux pour les dons et la transparence |
| Essai réel (serveur, worker, application) | Don simulé de 1 000 FCFA confirmé en 6 s par la notification du worker et inscrit au registre (CA-DON-01) ; renvoi de la même clé sans nouveau don (CA-DON-03) ; SMS « Don de 1 000 FCFA pour Cite de l'Espoir recu. Ref 65J3MRMP » avec lien du reçu (CA-DON-04). Parcours P2 complet dans le navigateur à 375 px, puis reçu, coffre et transparence. |

Critères d'acceptation :

| Critère | Test |
| --- | --- |
| CA-DON-01 | Don visible dans le registre public moins de 10 s après confirmation : `test_ca_don_01_…` et essai réel |
| CA-DON-02 | Deux confirmations identiques ne créditent qu'une fois : `test_ca_don_02_…` |
| CA-DON-03 | Double clic sur « Payer » : `test_ca_don_03_…` côté serveur, Playwright côté application (une seule requête, clé UUID) |
| CA-DON-04 | Le SMS indique le montant, le quartier et la référence courte : `test_ca_don_01_…` et essai réel |

## Points ouverts

- **Taux de frais réels** de l'agrégateur, à mettre dans le paramètre `fees.estimated_rates`
  (1,5 % provisoire, DEC-075).
- **Format de l'empreinte** (séparateur « | », DEC-034) : il est maintenant affiché sur la page
  Transparence. Il reste à valider.
- **Points gagnés en fin de don** : ils arrivent avec les points (étape 10). **Bouton « Donner »
  d'un projet** : il arrive avec les projets (étape 7). L'API accepte déjà les dons à un projet.
- **Écrans complets du back-office** pour la réconciliation et les remboursements : étape 13.
- **Traduction en haoussa et en zarma** : à fournir et à faire relire.
