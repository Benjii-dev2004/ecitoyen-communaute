"""QRT-02 — recherche des quartiers sans tenir compte des accents (« Cite » trouve « Cité »)."""

from django.contrib.postgres.operations import UnaccentExtension
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("geo", "0003_niamey")]

    operations = [UnaccentExtension()]
