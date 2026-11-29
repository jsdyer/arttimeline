#!/usr/bin/env python3
"""Refresh the Montréal contemporary-art museum's public-domain selection."""
import argparse
import csv
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import re
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
URL = "https://www.donneesquebec.ca/recherche/dataset/428fc380-dff4-4bf7-913d-3d719ecdff00/resource/13936111-6215-4b82-902c-065fd578585a/download/oeuvres-mac-domaine-public-international.csv"
DATASET = "https://www.donneesquebec.ca/recherche/dataset/collection-musee-art-contemporain-de-montreal-oeuvres-du-domaine-public"


def refresh(path=None):
    if path:
        raw = Path(path).read_bytes()
    else:
        request = urllib.request.Request(URL, headers={"User-Agent": "CoolCode.ca Art Timeline"})
        with urllib.request.urlopen(request, timeout=90) as response:
            raw = response.read()
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    required = {"id", "titre", "libelleNomsArtistes", "numero", "dateProduction", "images"}
    if not required.issubset(reader.fieldnames or []):
        raise ValueError("Museum data is missing required fields")
    stamp = datetime.now(timezone.utc).isoformat()
    records = []
    for row in reader:
        if not row["id"] or not row["titre"]:
            continue
        years = re.findall(r'(?<!\d)(?:1\d{3}|20\d{2})(?!\d)', row["dateProduction"])
        start = int(years[0]) if len(years) == 1 else None
        image_kit = row["images"].strip()
        if not image_kit.startswith("https://macrepertoire.macm.org/"):
            image_kit = DATASET
        records.append({"key": "mac:" + row["id"], "id": row["id"], "provider": "mac", "title": row["titre"], "artist": row["libelleNomsArtistes"] or "Artist unrecorded", "date": row["dateProduction"] or "Date unrecorded", "start": start, "end": start, "place": row.get("lieuProduction") or "Not recorded", "medium": row.get("materiaux") or "Not recorded", "type": row.get("categorie", ""), "department": row.get("departement", ""), "dimensions": row.get("dimensions", ""), "credit": "Collection Musée d’art contemporain de Montréal", "accession": row["numero"], "publicDomain": True, "rights": "Artwork is listed in the museum's public-domain selection; image download terms are supplied by the museum.", "image": "", "source": image_kit, "api": DATASET, "retrievedAt": stamp, "retrievedFrom": URL, "sourceKind": "Musée d’art contemporain de Montréal public-domain CSV", "sourceUpdatedAt": None})
    if len(records) < 100 or len({r['key'] for r in records}) != len(records):
        raise ValueError("Museum selection is incomplete or contains duplicate identifiers")
    target = ROOT / "web/data/mac.json"
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=target.parent, delete=False) as handle:
        json.dump({"retrievedAt": stamp, "source": DATASET, "records": records}, handle, ensure_ascii=False, separators=(",", ":"))
        temporary = Path(handle.name)
    temporary.replace(target)
    print(f"Saved {len(records)} Montréal museum records")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", help="Use a downloaded museum CSV")
    refresh(parser.parse_args().file)
