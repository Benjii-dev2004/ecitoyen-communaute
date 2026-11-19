"""B21 et QRT-09 — import des quartiers réels depuis le fichier CSV du porteur du projet.

Colonnes : région, commune, quartier, latitude du centre, longitude du centre, polygone GeoJSON
(facultatif). Séparateur « , » ou « ; », virgule décimale acceptée. L'import est relançable :
un quartier déjà présent (même commune, même nom) est mis à jour, jamais dupliqué. Tout ou rien :
à la moindre erreur, rien n'est enregistré et chaque ligne fautive est signalée.
"""

import csv
import io
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field

from django.contrib.gis.geos import GEOSException, GEOSGeometry, MultiPolygon, Point, Polygon
from django.core.cache import cache
from django.db import transaction
from django.utils.text import slugify

from apps.audit import services as audit
from apps.geo.models import Commune, Quartier, Region
from apps.geo.services import MAP_CACHE_KEY, RESERVED_SLUGS

# Emprise du Niger, avec une marge : repère surtout les latitudes et longitudes inversées.
NIGER_LAT = (11.3, 23.6)
NIGER_LNG = (0.1, 16.1)
COLUMNS = {
    "region": "region",
    "commune": "commune",
    "quartier": "quartier",
    "latitude": "latitude",
    "latitude du centre": "latitude",
    "longitude": "longitude",
    "longitude du centre": "longitude",
    "polygone": "polygone",
    "polygone geojson": "polygone",
    "geojson": "polygone",
}
REQUIRED = ("region", "commune", "quartier", "latitude", "longitude")


class _Rollback(Exception):
    """Annule l'import (erreurs ou simulation)."""


@dataclass
class ImportReport:
    created: int = 0
    updated: int = 0
    unchanged: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _key(header: str) -> str:
    plain = unicodedata.normalize("NFKD", header).encode("ascii", "ignore").decode()
    return " ".join(plain.lower().replace("_", " ").split())


def _number(value: str) -> float:
    return float(value.strip().replace(",", "."))


def _boundary(text: str) -> MultiPolygon:
    geometry = GEOSGeometry(text)
    geometry.srid = 4326
    if isinstance(geometry, Polygon):
        geometry = MultiPolygon(geometry, srid=4326)
    if not isinstance(geometry, MultiPolygon):
        raise ValueError("type")
    if not geometry.valid:
        raise ValueError("invalid")
    return geometry


def _unique_slug(name: str, commune: str) -> str:
    base = slugify(name)[:120] or "quartier"
    candidates = [base, f"{base}-{slugify(commune)}"[:130]]
    for candidate in candidates:
        if candidate not in RESERVED_SLUGS and not Quartier.objects.filter(slug=candidate).exists():
            return candidate
    index = 2
    while Quartier.objects.filter(slug=f"{candidates[1]}-{index}").exists():
        index += 1
    return f"{candidates[1]}-{index}"


def _rows(text: str) -> tuple[list[dict[str, str]], list[str]]:
    sample = text[:4096]
    try:
        dialect: type[csv.Dialect] | csv.Dialect = csv.Sniffer().sniff(sample, delimiters=",;")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    header = next(reader, [])
    mapping = {
        index: COLUMNS[_key(name)] for index, name in enumerate(header) if _key(name) in COLUMNS
    }
    missing = [column for column in REQUIRED if column not in mapping.values()]
    if missing:
        return [], [f"Colonnes manquantes : {', '.join(missing)}."]
    rows: list[dict[str, str]] = []
    for values in reader:
        if not any(value.strip() for value in values):
            rows.append({})
            continue
        rows.append({mapping[i]: values[i] for i in mapping if i < len(values)})
    return rows, []


def _apply_row(line: int, row: dict[str, str], report: ImportReport) -> None:
    region_name = row.get("region", "").strip()
    commune_name = row.get("commune", "").strip()
    name = " ".join(row.get("quartier", "").split())
    if not (region_name and commune_name and name):
        report.errors.append(f"Ligne {line} : région, commune et quartier sont obligatoires.")
        return
    if len(region_name) > 80 or len(commune_name) > 80 or len(name) > 120:
        report.errors.append(f"Ligne {line} : nom trop long.")
        return
    try:
        lat, lng = _number(row.get("latitude", "")), _number(row.get("longitude", ""))
    except ValueError:
        report.errors.append(f"Ligne {line} : latitude ou longitude illisible.")
        return
    if not (NIGER_LAT[0] <= lat <= NIGER_LAT[1] and NIGER_LNG[0] <= lng <= NIGER_LNG[1]):
        report.errors.append(
            f"Ligne {line} : position hors du Niger (latitude et longitude inversées ?)."
        )
        return
    center = Point(lng, lat, srid=4326)
    boundary = None
    if row.get("polygone", "").strip():
        try:
            boundary = _boundary(row["polygone"])
        except (GEOSException, ValueError):
            report.errors.append(
                f"Ligne {line} : polygone GeoJSON invalide (Polygon ou MultiPolygon attendu)."
            )
            return
        if not boundary.contains(center):
            report.warnings.append(f"Ligne {line} : le centre est en dehors du polygone.")
    region, _ = Region.objects.get_or_create(name=region_name)
    commune, _ = Commune.objects.get_or_create(region=region, name=commune_name)
    quartier = Quartier.objects.filter(commune=commune, name=name).first()
    if quartier is None:
        Quartier.objects.create(
            commune=commune,
            name=name,
            slug=_unique_slug(name, commune_name),
            center=center,
            boundary=boundary,
        )
        report.created += 1
        return
    changed = quartier.center is None or not quartier.center.equals_exact(center, 1e-7)
    if boundary is not None:
        changed = changed or quartier.boundary is None or not quartier.boundary.equals(boundary)
        quartier.boundary = boundary
    if changed:
        quartier.center = center
        quartier.save(update_fields=["center", "boundary", "updated_at"])
        report.updated += 1
    else:
        report.unchanged += 1


def import_quartiers(lines: Iterable[str] | str, *, dry_run: bool = False) -> ImportReport:
    text = lines if isinstance(lines, str) else "".join(lines)
    text = text.removeprefix("﻿")
    report = ImportReport()
    rows, problems = _rows(text)
    if problems:
        report.errors.extend(problems)
        return report
    try:
        with transaction.atomic():
            for offset, row in enumerate(rows, start=2):
                if row:
                    _apply_row(offset, row, report)
            if report.errors or dry_run:
                raise _Rollback
            audit.record(
                "quartier.import",
                "geo.Quartier",
                "import",
                after={"created": report.created, "updated": report.updated},
            )
    except _Rollback:
        pass
    else:
        cache.delete(MAP_CACHE_KEY)
    return report
