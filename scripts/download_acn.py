"""Download Caltech ACN-Data sessions, one JSON file per month.
 
Usage (from the project root):
    python -m scripts.download_acn
 
Months that already have a file in data/ are skipped, so the script can be
re-run safely after an interruption.
"""
import json
import os
import time
from datetime import datetime, timezone
from email.utils import format_datetime
from zoneinfo import ZoneInfo
 
import requests
 
from scripts.secrets_local import token
 
BASE_URL = "https://ev.caltech.edu/api/v1/"
SITE = "caltech"
LA = ZoneInfo("America/Los_Angeles")
MAX_PAGES = 300
DATA_DIR = "data"
 
MONTHS = [
    (2018, 9), (2018, 10), (2018, 11), (2018, 12),
    (2019, 1), (2019, 2), (2019, 3), (2019, 4), (2019, 5), (2019, 6),
    (2019, 7), (2019, 8), (2019, 9), (2019, 10),
]
 
 
def month_bounds_gmt(year, month):
    """Local midnight on the 1st of this month and of next month, as API-formatted GMT strings."""
    start = datetime(year, month, 1, tzinfo=LA)
    end = datetime(year + (month == 12), month % 12 + 1, 1, tzinfo=LA)
    return (format_datetime(start.astimezone(timezone.utc), usegmt=True),
            format_datetime(end.astimezone(timezone.utc), usegmt=True))
 
 
def month_path(year, month):
    return os.path.join(DATA_DIR, f"{SITE}_{year}{month:02d}.json")
 
 
def get_page(url, params=None):
    response = requests.get(url, params=params, auth=(token, ""))
    if response.status_code != 200:
        raise RuntimeError(f"Request failed with status {response.status_code}: {response.url}")
    return response.json()
 
 
def download_month(year, month):
    """Download every session that started in this local calendar month."""
    start_gmt, end_gmt = month_bounds_gmt(year, month)
    where = f'connectionTime>="{start_gmt}" and connectionTime<"{end_gmt}"'
 
    data = get_page(BASE_URL + f"sessions/{SITE}", params={"where": where})
    total = data["_meta"]["total"]
    sessions = list(data["_items"])
 
    pages = 1
    while data["_links"].get("next"):
        if pages >= MAX_PAGES:
            raise RuntimeError(f"Exceeded {MAX_PAGES} pages for {year}-{month:02d}")
        time.sleep(0.3)
        data = get_page(BASE_URL + data["_links"]["next"]["href"])
        sessions.extend(data["_items"])
        pages += 1
 
    if len(sessions) != total:
        raise RuntimeError(f"{year}-{month:02d}: got {len(sessions)} sessions, expected {total}")
    return sessions
 
 
def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    for year, month in MONTHS:
        path = month_path(year, month)
        if os.path.exists(path):
            print(f"{year}-{month:02d}: already downloaded, skipping")
            continue
        sessions = download_month(year, month)
        with open(path, "w") as f:
            json.dump(sessions, f, indent=2)
        print(f"{year}-{month:02d}: saved {len(sessions)} sessions to {path}")
 
 
if __name__ == "__main__":
    main()