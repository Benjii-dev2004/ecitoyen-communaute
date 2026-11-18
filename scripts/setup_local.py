"""Crée une configuration locale privée, sans écraser un fichier existant."""
from pathlib import Path
import secrets

root = Path(__file__).resolve().parent.parent
target = root / ".env"
if target.exists():
    raise SystemExit(".env existe déjà ; aucune modification.")
password = secrets.token_urlsafe(32)
values = {key: secrets.token_urlsafe(48) for key in
          ("DJANGO_SECRET_KEY", "JWT_SECRET", "OTP_PEPPER", "S3_SECRET_KEY")}
values["POSTGRES_PASSWORD"] = password
values["DATABASE_URL"] = f"postgis://ecitoyen:{password}@127.0.0.1:5433/ecitoyen"
lines = []
for line in (root / ".env.example").read_text(encoding="utf-8").splitlines():
    key = line.partition("=")[0]
    lines.append(f"{key}={values[key]}" if key in values else line)
with target.open("x", encoding="utf-8", newline="\n") as stream:
    stream.write("\n".join(lines) + "\n")
target.chmod(0o600)
print("Configuration locale créée. Aucun secret affiché.")
