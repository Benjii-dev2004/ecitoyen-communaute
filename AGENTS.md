# AGENTS.md — eCitoyen Niger communautaire

Ce dépôt est un nouveau projet distinct de l’application PHP historique. Lire docs/SPEC.md intégralement avant toute implémentation.

Noms techniques en anglais ; interface en français, haoussa et zarma ; documentation en français (partie 0, règle 8).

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
