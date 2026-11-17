# eCitoyen Niger — communautés de quartier

Plateforme citoyenne : quartiers, coffres transparents, projets, séances et classement. Nouveau projet autonome selon [SPEC v2.0](docs/SPEC.md).

## État du projet

**Étape 0 — audit et correspondance des données préparés pour validation.** Le socle applicatif de l’étape 1 n’est pas encore développé. Il n’y a donc pas de commande de lancement de l’application ou d’URL de démonstration à ce stade.

Architecture prévue : Python 3.13, Django/Django Ninja, PostgreSQL/PostGIS, Ionic/Angular/Capacitor, Celery, Redis, MinIO et Django Admin/Unfold. Les versions et le plan détaillés sont dans la SPEC ; aucune variante n’est substituée.

## Documents de départ

- [Règles de développement](AGENTS.md)
- [Audit de l’existant](docs/audit-existant.md)
- [Correspondance des 105 colonnes](docs/migration-mapping.md)
- [Décisions et points ouverts](docs/decisions.md)
- [Revue de l’étape 0](docs/revue-etape-0.md)
- [Schéma MySQL réel, sans données](docs/legacy/mysql-schema.sql)
- [Mesures agrégées](docs/legacy/mysql-audit.json)

## Vérifier l’étape 0

Depuis ce nouveau dossier :

```powershell
python scripts/migrate_legacy/verify_audit.py
& 'C:/wamp64/bin/php/php8.4.15/php.exe' -n -l scripts/migrate_legacy/audit_mysql.php
git diff --check
```

Python 3.13 ou supérieur suffit pour le vérificateur documentaire sans dépendance ; le backend restera en 3.13 conformément à la spec.

Pour refaire un relevé réel en lecture seule, dans **un nouveau dossier de sortie** non versionné :

```powershell
& 'C:/wamp64/bin/php/php8.4.15/php.exe' -d xdebug.mode=off scripts/migrate_legacy/audit_mysql.php 'C:/wamp64/www/ecitoyen-niger - Copie/config/database.php' 'local/audit-mysql-nouveau'
```

La configuration de connexion n’est jamais copiée ni affichée. Le script refuse d’écraser ses fichiers de sortie. Les mesures ne contiennent pas de lignes individuelles. En cas d’échec de connexion, aucune valeur d’identification n’est affichée.

## Organisation prévue à l’étape 1

`backend/` : Django et tests ; `frontend/` : Ionic/Angular ; `infra/` : Docker Compose ; `scripts/migrate_legacy/` : audit et migration ; `docs/` : spécification et documentation.

Les commandes du socle, du worker, de Celery Beat, des migrations, de la génération OpenAPI et de l’application seront ajoutées et vérifiées à l’étape 1. PostgreSQL local sera exposé sur le port 5433, conformément à B19.

Les secrets et données brutes restent hors Git. Les conventions de la partie 0 s’appliquent : noms techniques en anglais, documentation en français, interface fr/ha/dje. Le passage à chaque étape suivante suit la validation de B22.
