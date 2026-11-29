"""Создаёт CSV-снимок метаданных Open Library для исследования."""

import argparse
import csv
import hashlib
import json
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

QUERY = "subject_key:chess_problems"
FIELDS = ("key", "title", "first_publish_year", "edition_count")
URL = "https://openlibrary.org/search.json"


def download(destination):
    records = []
    total = None
    while total is None or len(records) < total:
        args = urlencode({
            "q": QUERY, "fields": ",".join(FIELDS), "sort": "key",
            "limit": 100, "offset": len(records),
        })
        request = Request(f"{URL}?{args}", headers={
            "User-Agent": "Books-LR4-V6/1.0 (educational prototype)",
        })
        with urlopen(request, timeout=22) as response:
            result = json.load(response)
        if total is None:
            total = result["numFound"]
        if total > 1000 or result["numFound"] != total:
            raise ValueError("Размер выдачи изменился или превысил 1000.")
        if not result["docs"]:
            raise ValueError("Каталог вернул пустую страницу до конца выдачи.")
        records.extend(result["docs"])
        time.sleep(1.25)

    destination.mkdir(parents=True, exist_ok=True)
    csv_path = destination / "openlibrary_chess_problems.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)
    metadata = {
        "source": URL, "query": QUERY, "sort": "key", "fields": FIELDS,
        "collected_at": datetime.now().astimezone().isoformat(
            timespec="seconds"
        ),
        "rows": len(records),
        "sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
    }
    (destination / "source.json").write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    print(download(parser.parse_args().destination))
