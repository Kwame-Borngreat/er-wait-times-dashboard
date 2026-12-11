"""
Download the latest CMS Hospital Care Compare files used by the dashboard.

Source: CMS Provider Data Catalog (https://data.cms.gov/provider-data/),
public U.S. government data. The script asks the catalog's metastore API for
each dataset's current download link, so it keeps working after CMS refreshes.

Usage:
    python scripts/download_data.py
    python scripts/build_dataset.py
"""

import json
import os
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")

DATASETS = {
    "yv7e-xc69": "Timely_and_Effective_Care-Hospital.csv",
    "apyc-v239": "Timely_and_Effective_Care-State.csv",
    "isrn-hqyy": "Timely_and_Effective_Care-National.csv",
    "xubh-q36u": "Hospital_General_Information_2.csv",
}
META_URL = "https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/{}"


def fetch_json(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.load(r)


def main():
    os.makedirs(RAW, exist_ok=True)
    releases = {}
    for dataset_id, filename in DATASETS.items():
        meta = fetch_json(META_URL.format(dataset_id))
        url = meta["distribution"][0]["downloadURL"]
        target = os.path.join(RAW, filename)
        print(f"{meta['title']}  (updated {meta['modified']})\n  -> {target}")
        urllib.request.urlretrieve(url, target)
        releases[filename] = {"title": meta["title"], "modified": meta["modified"], "url": url}
    with open(os.path.join(RAW, "releases.json"), "w", encoding="utf-8") as f:
        json.dump(releases, f, indent=2)


if __name__ == "__main__":
    main()
