"""Pull the FY2025 Medicare FFS CERT Public Use File from the CMS Open Data API
and freeze it locally as CSV + Parquet with a provenance record.

Data source: data.cms.gov "Medicare Fee-for-Service Comprehensive Error Rate Testing"
(Public Use File, Free). The `/data` endpoint below is the *latest* version, which is
reporting year 2025 (claims submitted 1 Jul 2023 - 30 Jun 2024).

Run:  pixi run -e figures python pull_cert_data.py
"""

from __future__ import annotations

import datetime as _dt
import json
import sys
import urllib.request
from pathlib import Path

import polars as pl

DATASET_UUID = "6395b458-2f89-4828-8c1a-e1e16b723d48"
DATASET_PAGE = (
    "https://data.cms.gov/provider-compliance/fee-for-service-error-rate-improper-payment/"
    "medicare-fee-for-service-comprehensive-error-rate-testing"
)
API_BASE = f"https://data.cms.gov/data-api/v1/dataset/{DATASET_UUID}/data"
STATS_URL = f"https://data.cms.gov/data-api/v1/dataset/{DATASET_UUID}/data-viewer/stats"

# Known-good invariants for the RY2025 file (guards against a silent upstream change).
EXPECTED_ROWS = 163_940
EXPECTED_FIRST_ROW = {
    "claim_control_number": "2534105",
    "Part": "2. DME MAC",
    "DRG": "",
    "HCPCS Procedure Code": "K0739",
    "Provider Type": "Medical supply company not included in 51, 52, or 53",
    "Type of Bill": "",
    "Review Decision": "Agree",
    "Error Code": "-",
}

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
PAGE_SIZE = 5000


def _get_json(url: str) -> object:
    with urllib.request.urlopen(url, timeout=120) as resp:
        return json.load(resp)


def fetch_all() -> list[dict]:
    rows: list[dict] = []
    offset = 0
    while True:
        chunk = _get_json(f"{API_BASE}?size={PAGE_SIZE}&offset={offset}")
        if not chunk:
            break
        rows.extend(chunk)
        offset += len(chunk)
        print(f"  pulled {offset:,} rows", file=sys.stderr)
        if len(chunk) < PAGE_SIZE:
            break
    return rows


def main() -> int:
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    stats = _get_json(STATS_URL)
    found = stats["data"]["found_rows"]
    print(f"API reports found_rows = {found:,}")

    rows = fetch_all()
    assert len(rows) == found, f"pulled {len(rows)} != found_rows {found}"
    assert len(rows) == EXPECTED_ROWS, (
        f"row count {len(rows):,} != expected {EXPECTED_ROWS:,} - the upstream file changed; "
        "verify before using."
    )
    assert rows[0] == EXPECTED_FIRST_ROW, (
        "first record no longer matches the frozen reference - the upstream file changed."
    )

    df = pl.DataFrame(rows)
    csv_path = DATA_DIR / "cert_ffs_2025.csv"
    parquet_path = DATA_DIR / "cert_ffs_2025.parquet"
    df.write_csv(csv_path)
    df.write_parquet(parquet_path)

    provenance = {
        "dataset_name": "Medicare Fee-for-Service Comprehensive Error Rate Testing",
        "dataset_page": DATASET_PAGE,
        "api_endpoint": API_BASE,
        "dataset_uuid": DATASET_UUID,
        "reporting_year": 2025,
        "claims_period": "2023-07-01 to 2024-06-30",
        "privacy_note": "CMS suppresses HCPCS codes with <=10 claims in the FFS universe.",
        "row_count": len(rows),
        "columns": df.columns,
        "accessed": _dt.date.today().isoformat(),
        "publisher": "Centers for Medicare & Medicaid Services",
        "license": "Public domain (U.S. Government work); Public Use File.",
    }
    (DATA_DIR / "provenance.json").write_text(json.dumps(provenance, indent=2))

    print(f"Wrote {csv_path} ({csv_path.stat().st_size/1e6:.1f} MB)")
    print(f"Wrote {parquet_path} ({parquet_path.stat().st_size/1e6:.1f} MB)")
    print(f"Wrote {DATA_DIR / 'provenance.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
