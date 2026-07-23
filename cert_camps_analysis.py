"""Reproduce the FY2025 CERT / CAMPS statistics from the frozen Public Use File.

This is the authoritative, scripted reproduction. It isolates Cellular, Acellular,
and Matrix-like Products (CAMPS) from the CERT line-item data by HCPCS code, then
computes the disagree rates, error-type mix, and provider/Part breakdowns. Every
headline number is checked with an assertion against the known-good value, so any
drift (data change, code change) fails loudly.

CAMPS code set:
  - Application codes A2001-A2013 : regex ^A20(0[1-9]|1[0-3])
  - Product codes     Q41xx-Q49xx : regex ^Q4[1-9]

Metric definitions:
  - "disagree rate" = share of sampled *line items* with Review Decision == "Disagree"
    (a count-based rate). This is NOT the CMS headline 6.55% improper payment rate,
    which is dollar-weighted.
  - "error mix"    = distribution of Error Code among the Disagree line items only.

Run:  pixi run -e figures python cert_camps_analysis.py
Reads data/cert_ffs_2025.parquet (or --csv path); writes results.json.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parent
DEFAULT_PARQUET = HERE / "data" / "cert_ffs_2025.parquet"

CAMPS_APPLICATION = r"^A20(0[1-9]|1[0-3])"  # A2001-A2013
CAMPS_PRODUCT = r"^Q4[1-9]"  # Q41xx-Q49xx

COL = {
    "claim": "claim_control_number",
    "part": "Part",
    "hcpcs": "HCPCS Procedure Code",
    "provider": "Provider Type",
    "decision": "Review Decision",
    "error": "Error Code",
}

# Provider "supertype" rollup (mirrors analysis_002.ipynb). "Unknown Provider Type"
# is left as its own "Unknown" bucket rather than forced into a provider category, and
# it plus any other n=1 singleton bucket are dropped from the headline supertype
# comparison (see SUPERTYPE_MAIN). This keeps Institutional at the published 24.2%.
SUPERTYPE = {
    "Nurse Practitioner": "Advanced Practitioner",
    "Physician Assistant": "Advanced Practitioner",
    "OPPS, Laboratory (an FI), Ambulatory (Billing an FI)": "Institutional",
    "Critical Access Hospital (CAH) Outpatient Services": "Institutional",
    "Inpatient Rehabilitation Hospitals": "Institutional",
    "Inpatient Rehab Unit": "Institutional",
    "Podiatry": "Podiatrist",
    "Physical Therapist in Private Practice": "Physical Therapist",
    "Unknown Provider Type": "Unknown",
}
# The four buckets with enough line items to report a meaningful rate.
SUPERTYPE_MAIN = ("Podiatrist", "Institutional", "Physician", "Advanced Practitioner")


def supertype_expr(colname: str) -> pl.Expr:
    expr = pl.when(pl.col(colname).is_in(
        [k for k, v in SUPERTYPE.items() if v == "Advanced Practitioner"]
    )).then(pl.lit("Advanced Practitioner"))
    for label in ("Institutional", "Podiatrist", "Physical Therapist", "Unknown"):
        keys = [k for k, v in SUPERTYPE.items() if v == label]
        expr = expr.when(pl.col(colname).is_in(keys)).then(pl.lit(label))
    return expr.otherwise(pl.lit("Physician")).alias("provider_supertype")


def pct(n: int, d: int) -> float:
    return round(100 * n / d, 1) if d else 0.0


def disagree_rate(df: pl.DataFrame) -> tuple[int, int, float]:
    n = df.height
    d = df.filter(pl.col(COL["decision"]) == "Disagree").height
    return d, n, pct(d, n)


def error_mix(df: pl.DataFrame) -> dict[str, float]:
    dis = df.filter(pl.col(COL["decision"]) == "Disagree")
    total = dis.height
    counts = (
        dis.group_by(COL["error"]).len().sort("len", descending=True)
    )
    return {row[COL["error"]]: pct(row["len"], total) for row in counts.to_dicts()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parquet", default=str(DEFAULT_PARQUET))
    ap.add_argument("--csv", default=None, help="Read from CSV instead of parquet")
    ap.add_argument("--out", default=str(HERE / "results.json"))
    args = ap.parse_args()

    df = pl.read_csv(args.csv) if args.csv else pl.read_parquet(args.parquet)

    is_camps = (
        pl.col(COL["hcpcs"]).str.contains(CAMPS_APPLICATION)
        | pl.col(COL["hcpcs"]).str.contains(CAMPS_PRODUCT)
    )
    camps = df.filter(is_camps)

    # --- counts ---
    n_claims = camps.select(pl.col(COL["claim"]).n_unique()).item()
    n_lines = camps.height
    n_hcpcs = camps.select(pl.col(COL["hcpcs"]).n_unique()).item()

    # --- Part split ---
    part_split = {
        r[COL["part"]]: pct(r["len"], n_lines)
        for r in camps.group_by(COL["part"]).len().to_dicts()
    }

    # --- disagree rates ---
    camps_d, camps_n, camps_rate = disagree_rate(camps)
    all_d, all_n, all_rate = disagree_rate(df)

    # --- error mix (among disagrees) ---
    camps_errors = error_mix(camps)
    overall_errors = error_mix(df)

    # --- provider shares ---
    provider_shares = {
        r[COL["provider"]]: pct(r["len"], n_lines)
        for r in camps.group_by(COL["provider"]).len().sort("len", descending=True).to_dicts()
    }

    # --- supertype disagree rates ---
    camps_st = camps.with_columns(supertype_expr(COL["provider"]))
    supertype_rates = {}
    for r in (
        camps_st.group_by("provider_supertype")
        .agg(
            pl.len().alias("total"),
            (pl.col(COL["decision"]) == "Disagree").sum().alias("disagree"),
        )
        .sort("provider_supertype")
        .to_dicts()
    ):
        supertype_rates[r["provider_supertype"]] = {
            "total_lines": r["total"],
            "disagree": r["disagree"],
            "disagree_rate": pct(r["disagree"], r["total"]),
        }

    # --- disagree rate by Part ---
    part_rates = {}
    for r in (
        camps.group_by(COL["part"])
        .agg(
            pl.len().alias("total"),
            (pl.col(COL["decision"]) == "Disagree").sum().alias("disagree"),
        )
        .sort(COL["part"])
        .to_dicts()
    ):
        part_rates[r[COL["part"]]] = {
            "total_lines": r["total"],
            "disagree": r["disagree"],
            "disagree_rate": pct(r["disagree"], r["total"]),
        }

    # --- top error-driving products (among CAMPS disagrees) ---
    top_error_products = [
        {"hcpcs": r[COL["hcpcs"]], "errors": r["len"]}
        for r in (
            camps.filter(pl.col(COL["decision"]) == "Disagree")
            .group_by(COL["hcpcs"]).len().sort("len", descending=True)
            .to_dicts()
        )
    ]

    results = {
        "n_claims": n_claims,
        "n_line_items": n_lines,
        "n_unique_hcpcs": n_hcpcs,
        "part_split_pct": part_split,
        "camps_disagree": {"disagree": camps_d, "n": camps_n, "rate": camps_rate},
        "overall_disagree": {"disagree": all_d, "n": all_n, "rate": all_rate},
        "camps_error_mix_pct": camps_errors,
        "overall_error_mix_pct": overall_errors,
        "provider_shares_pct": provider_shares,
        "supertype_disagree_rates": supertype_rates,
        "supertype_main": list(SUPERTYPE_MAIN),
        "part_disagree_rates": part_rates,
        "top_error_products": top_error_products,
        "code_set": {"application": "A2001-A2013", "product": "Q41xx-Q49xx"},
    }

    # ---- assertions: known-good headline values (fail loudly on drift) ----
    assert n_claims == 173, n_claims
    assert n_lines == 188, n_lines
    assert n_hcpcs == 26, n_hcpcs
    assert camps_rate == 16.0, camps_rate
    assert all_rate == 14.1, all_rate
    assert camps_errors.get("Medical Necessity") == 30.0, camps_errors
    assert camps_errors.get("Incorrect Coding") == 23.3, camps_errors
    assert "No Documentation" not in camps_errors, camps_errors
    assert overall_errors.get("Medical Necessity") == 17.3, overall_errors
    assert overall_errors.get("Incorrect Coding") == 17.4, overall_errors
    assert provider_shares.get("Podiatry") == 21.8, provider_shares
    assert part_rates["3. Part A(Excluding Inpatient Hospital PPS)"]["disagree_rate"] == 24.2
    assert part_rates["1. Part B"]["disagree_rate"] == 14.2
    assert supertype_rates["Podiatrist"]["disagree_rate"] == 24.4, supertype_rates
    assert supertype_rates["Institutional"]["disagree_rate"] == 24.2, supertype_rates
    assert supertype_rates["Physician"]["disagree_rate"] == 9.8, supertype_rates
    assert supertype_rates["Advanced Practitioner"]["disagree_rate"] == 9.8, supertype_rates

    Path(args.out).write_text(json.dumps(results, indent=2))

    print("All headline numbers reproduced and asserted. Summary:")
    print(f"  CAMPS: {n_claims} claims / {n_lines} line items / {n_hcpcs} HCPCS")
    print(f"  disagree rate: CAMPS {camps_rate}%  vs  overall {all_rate}%")
    print(f"  CAMPS error mix: {camps_errors}")
    print(f"  wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
