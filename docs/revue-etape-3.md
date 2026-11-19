# Revue proposée — étape 3 : authentification [B22.3]

Branche locale : `claude/etape-3-authentification`, partie de l'étape 2 (`claude/etape-2-modele-donnees`,
non fusionnée dans `main`). Ce fichier prépare la description de la PR ; aucun dépôt distant n'est
configuré.

## Résultat

**Connexion par code SMS** (AUTH-01, AUTH-02, AUTH-04, B7) :
- `POST /auth/otp/request` normalise le numéro (E.164, Niger et diaspora). Il contrôle les limites
  d'envoi (3 SMS par numéro en 15 min, 10 demandes par adresse IP par heure), crée le code et
  confie le SMS au worker. La réponse est la même que le numéro ait un compte ou non.
- `POST /auth/otp/verify` accepte 5 essais au plus, pour un code valable 5 minutes et à usage
  unique. La comparaison se fait en temps constant. Un numéro inconnu crée le compte ; le nom est
  demandé ensuite.
- Le code n'est jamais stocké en clair, ni écrit dans les journaux, ni transmis dans la file des
  tâches. C'est la réponse proposée à SPEC-03 (DEC-043).

**Sessions** (RG-AUTH-05) :
- Jeton d'accès JWT de 15 minutes. Jeton de rafraîchissement de 256 bits dans un cookie HttpOnly
  SameSite=Strict, dont seule l'empreinte est enregistrée.
- Chaque renouvellement remplace la session. Un jeton déjà utilisé révoque toutes les sessions de
  la personne.
- `POST /auth/logout` ferme la session de l'appareil.

**Actions sensibles** (RG-AUTH-08) : `POST /auth/action-otp/request` et `/verify` délivrent un
jeton d'action de 5 minutes, lié à une seule action et à un seul objet, utilisable une fois.
`require_action_token` est prêt pour les dépenses, les allocations et les rôles (étapes 11 et 13).

**Profil** (AUTH-03) : `GET` et `PATCH /me` exposent et modifient le nom et la langue, et
affichent les points, les badges, ainsi que le quartier et le rôle local quand ils existent. Un
compte suspendu consulte mais ne modifie rien, avec un message qui l'explique (RG-AUTH-06).

**Staff** (AUTH-08, RG-ROL-06) :
- Le back-office exige le téléphone, le mot de passe et un code TOTP, dans tous les
  environnements.
- La commande `setup_totp` associe l'application d'authentification. La clé n'est jamais affichée
  dans le back-office.
- La session se ferme après 2 h d'inactivité. Chaque connexion est inscrite au journal d'audit,
  chaîné par empreintes (B17).

**Tâche « Nettoyage »** activée : codes et sessions expirés, SMS de plus de 90 jours (DEC-054).

**Application — parcours P1** (A11.3, A11.5) :
- Choix de la langue, trois écrans de présentation, numéro, code à 6 chiffres (validation
  automatique, nouvel envoi après 30 s), nom, puis accueil. « Découvrir d'abord » permet de visiter
  sans compte.
- Session reprise au démarrage. Le jeton d'accès reste en mémoire et se renouvelle seul, une fois
  à la fois.
- Page « Moi » : profil, points, badges, quartier (bientôt), modification du nom, déconnexion. La
  langue choisie est enregistrée dans le compte pour les SMS.
- En développement, l'encadré « Mode démonstration » remplit le code simulé d'un geste (DEC-044).

## Comment tester

```powershell
.\scripts\dev.ps1 infra
.\scripts\dev.ps1 init
.\scripts\dev.ps1 admin
```

Puis, dans quatre terminaux : `backend`, `worker`, `beat` et `frontend`.

1. Ouvrir <http://localhost:4200> : la langue, puis les trois écrans de présentation.
2. « Créer mon compte », saisir un numéro (par exemple `90 12 34 56`), puis « Recevoir le code ».
3. Dans l'encadré « Mode démonstration », « Utiliser le code reçu ». Indiquer un nom : retour à
   l'accueil avec un message de bienvenue.
4. Onglet « Moi » : nom, numéro, points. Recharger la page : la session est conservée. « Se
   déconnecter ».
5. Back-office : <http://localhost:8000/admin/> avec le numéro, le mot de passe et le code de
   l'application d'authentification.

Contrôles automatiques : `.\scripts\dev.ps1 test-backend`, `test-frontend`, `e2e`.

## Vérifications faites le 19 novembre 2026

| Contrôle | Résultat |
| --- | --- |
| Ruff, format, mypy strict, `makemigrations --check` | Sans erreur (`dev.ps1 test-backend`) |
| pytest | 93 réussis, couverture 98,7 % (dont 47 pour l'authentification) |
| Tests unitaires de l'application | 18 réussis (session, renouvellement unique, accès aux écrans, catalogues) |
| Compilation de production | Sans avertissement de budget ; JavaScript complet compressé : 233 Kio (limite 500) |
| Playwright (mobile) | 11 réussis : parcours P1, code refusé, mode démonstration, session reprise, visite sans compte, 360 px |
| Essai réel (serveur, worker, application) | Nouveau numéro : présentation, code simulé reçu en 2 s, nom, accueil, session conservée après rechargement. Compte de démonstration : connexion et quartier retrouvé. Journaux du serveur et du worker sans code ni numéro. Compte d'essai supprimé ensuite. |

Critères d'acceptation couverts par des tests automatiques (`backend/tests/test_auth.py`,
`frontend/e2e/auth.spec.ts`) :

- **CA-AUTH-01** : parcours complet, de la langue à l'accueil, en moins de 60 s hors délai du SMS.
- **CA-AUTH-02** : le 6e essai est refusé, même avec le bon code.
- **CA-AUTH-03** : la réutilisation d'un jeton de rafraîchissement déconnecte tous les appareils.
- **CA-AUTH-04** : aucun code, jeton ni numéro complet dans les journaux, et aucun code dans la
  base ni dans la file des tâches.

Chaque route a au moins un test « autorisé » et un test « interdit » (B20).

## Points ouverts

- Valider DEC-043 comme réponse à SPEC-03.
- Routes `/me/…` d'historique et photo de profil : avec leurs modules (dons, séances,
  signalements, points, médias).
- Adresse IP derrière le proxy et stockage sécurisé Android : étape 15 (DEC-047, DEC-049).
- Textes des SMS et de l'application en haoussa et en zarma : traduction native à fournir.
