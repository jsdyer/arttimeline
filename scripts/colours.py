"""Prepare a compact index from Chicago's published API dump without extracting it."""
import argparse
import hashlib
import json
import re
import tarfile
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "https://artic-api-data.s3.amazonaws.com/artic-api-data.tar.bz2"
FIELDS = ("id", "image_id", "title", "artist_title", "date_display", "date_start",
          "credit_line", "medium_display", "is_public_domain")


def painting(row):
    colour = row.get("color")
    if (row.get("artwork_type_title") != "Painting"
            or row.get("is_public_domain") is not True
            or type(row.get("id")) is not int or row["id"] <= 0
            or not re.fullmatch(r"[a-f0-9-]{36}", row.get("image_id") or "")
            or type(row.get("date_start")) is not int
            or not all(row.get(k) for k in ["date_display", "title", "credit_line"])
            or not isinstance(colour, dict)):
        return None
    if not all(type(colour.get(k)) is int and 0 <= colour[k] <= bound
               for k, bound in (("h", 360), ("s", 100), ("l", 100))):
        return None
    return {**{key: row.get(key) for key in FIELDS},
            "color": {k: colour[k] for k in "hsl"}}


def collect(path):
    rows = {}
    with tarfile.open(path, "r|bz2") as archive:
        for entry in archive:
            if not entry.isfile() or not re.search(r"/json/artworks/[0-9]+\.json$", entry.name):
                continue
            if entry.size > 4 * 1024 * 1024:
                raise ValueError("Unusually large artwork record")
            blob = archive.extractfile(entry).read()
            if b'"Painting"' not in blob:
                continue
            work = painting(json.loads(blob))
            if work:
                if work["id"] in rows:
                    raise ValueError("Duplicate artwork")
                rows[work["id"]] = work
    if len(rows) < 100 or len({r["date_start"] // 10 for r in rows.values()}) < 3:
        raise ValueError(f"Insufficient coverage ({len(rows)} paintings), keeping previous index")
    return [rows[k] for k in sorted(rows)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Use a local copy of the official tar.bz2")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        archive = args.archive or Path(tmp) / "artic-api-data.tar.bz2"
        if not args.archive:
            urllib.request.urlretrieve(SOURCE, archive)
        records = collect(archive)
        with archive.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        data = {"source": SOURCE, "sha256": digest,
                "indexedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "records": records}
        out = ROOT / "web/data/colours.json"
        temp = out.with_suffix(".tmp")
        temp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace(
            '},{"id":', '},\n{"id":') + "\n", encoding="utf-8")
        temp.replace(out)
        print(f"Indexed {len(records)} public-domain paintings from the Art Institute of Chicago")


if __name__ == "__main__":
    main()
