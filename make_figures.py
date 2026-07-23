"""Reproduce all four figures from the blog post
(openwoundresearch.blog/blog/2026/cert-fy2025-camps) from results.json.

Outputs (in figures/):
  error_type_table.png / .html        - great_tables: error-type mix, CAMPS vs Overall CERT
  error_type_chart.png / .vl.json     - altair: same, horizontal grouped bars
  provider_disagree_table.png / .html - great_tables: disagree rate by provider category
  provider_disagree_chart.png / .vl.json - altair: same, horizontal bars

Run:  pixi run -e figures python make_figures.py
"""

from __future__ import annotations

import json
from pathlib import Path

import altair as alt
import polars as pl
from great_tables import GT, loc, style

HERE = Path(__file__).resolve().parent
FIG = HERE / "figures"
FIG.mkdir(exist_ok=True)

results = json.loads((HERE / "results.json").read_text())

# Blog palette: CAMPS teal, Overall CERT amber.
TEAL = "#009688"
AMBER = "#FFA000"

SOURCE_NOTE = "Source: FY2025 Medicare FFS CERT Public Use File"


# =====================================================================
# 1 + 2. Error-type distribution (CAMPS vs Overall CERT)
# =====================================================================
ERROR_TYPES = [
    "Insufficient Documentation",
    "Medical Necessity",
    "Incorrect Coding",
    "No Documentation",
    "Other",
]
camps = results["camps_error_mix_pct"]
overall = results["overall_error_mix_pct"]
camps_rate = results["camps_disagree"]["rate"]
overall_rate = results["overall_disagree"]["rate"]

err = pl.DataFrame(
    [
        {"Error Category": e, "CAMPS": camps.get(e, 0.0), "Overall CERT": overall.get(e, 0.0)}
        for e in ERROR_TYPES
    ]
)

# --- table: sorted by Overall CERT descending, "None" for CAMPS zero, bold the
#     two elevated CAMPS cells (Medical Necessity, Incorrect Coding).
err_tbl = err.sort("Overall CERT", descending=True)
bold_rows = [i for i, r in enumerate(err_tbl.to_dicts())
             if r["Error Category"] in ("Medical Necessity", "Incorrect Coding")]
gt = (
    GT(err_tbl, rowname_col="Error Category")
    .tab_header(
        title="CAMPS vs. Overall CERT: Error Type Distribution",
        subtitle="Among claims with Disagree decisions, FY2025",
    )
    .fmt_percent(columns=["CAMPS", "Overall CERT"], scale_values=False, decimals=1)
    .sub_zero(columns="CAMPS", zero_text="None")
    .tab_style(style.text(weight="bold"), loc.body(columns="CAMPS", rows=bold_rows))
    .cols_align(align="right", columns=["CAMPS", "Overall CERT"])
    .tab_source_note(SOURCE_NOTE)
)
gt.save(str(FIG / "error_type_table.png"), scale=2)
(FIG / "error_type_table.html").write_text(gt.as_raw_html())
print("wrote figures/error_type_table.png + .html")

# --- chart: horizontal grouped bars, error types sorted by CAMPS share desc.
err_long = (
    err.unpivot(index="Error Category", on=["CAMPS", "Overall CERT"],
                variable_name="Sample", value_name="Percent")
    .with_columns((pl.col("Percent") / 100).alias("Share"))
)
err_sort = err.sort("CAMPS", descending=True)["Error Category"].to_list()
err_chart = (
    alt.Chart(err_long)
    .mark_bar()
    .encode(
        y=alt.Y("Error Category:N", sort=err_sort, title=None),
        yOffset=alt.YOffset("Sample:N", sort=["CAMPS", "Overall CERT"]),
        x=alt.X("Share:Q", title="Share of Errors", axis=alt.Axis(format=".0%")),
        color=alt.Color(
            "Sample:N",
            sort=["CAMPS", "Overall CERT"],
            scale=alt.Scale(domain=["CAMPS", "Overall CERT"], range=[TEAL, AMBER]),
            legend=alt.Legend(title="Sample"),
        ),
        tooltip=[
            "Error Category",
            "Sample",
            alt.Tooltip("Share:Q", format=".1%"),
        ],
    )
    .properties(
        width=560,
        height=300,
        title="Error Type Distribution: CAMPS vs. Overall CERT",
    )
    .configure_view(stroke=None)
    .configure_title(anchor="middle", fontSize=15)
)
err_chart.save(str(FIG / "error_type_chart.png"), scale_factor=2.0)
(FIG / "error_type_chart.vl.json").write_text(err_chart.to_json())
print("wrote figures/error_type_chart.png + .vl.json")


# =====================================================================
# 3 + 4. Disagree rate by provider category (>1 line item)
# =====================================================================
st = results["supertype_disagree_rates"]
main = results["supertype_main"]  # Podiatrist, Institutional, Physician, Advanced Practitioner
prov = pl.DataFrame(
    [
        {
            "Provider Category": k,
            "Line Items": st[k]["total_lines"],
            "Disagrees": st[k]["disagree"],
            "Disagree Rate": st[k]["disagree_rate"],
        }
        for k in main
    ]
).sort("Disagree Rate", descending=True)

# --- table
gt2 = (
    GT(prov, rowname_col="Provider Category")
    .tab_header(
        title="CAMPS Disagree Rate by Provider Category",
        subtitle="FY2025 CERT Sample (categories with >1 line item)",
    )
    .fmt_percent(columns="Disagree Rate", scale_values=False, decimals=1)
    .cols_align(align="right", columns=["Line Items", "Disagrees", "Disagree Rate"])
    .tab_source_note(SOURCE_NOTE)
)
gt2.save(str(FIG / "provider_disagree_table.png"), scale=2)
(FIG / "provider_disagree_table.html").write_text(gt2.as_raw_html())
print("wrote figures/provider_disagree_table.png + .html")

# --- chart: horizontal single-teal bars, sorted by rate desc.
prov_chart = (
    alt.Chart(prov.with_columns((pl.col("Disagree Rate") / 100).alias("Rate")))
    .mark_bar(color=TEAL)
    .encode(
        y=alt.Y("Provider Category:N", sort="-x", title=None),
        x=alt.X("Rate:Q", title="Disagree Rate", axis=alt.Axis(format=".0%")),
        tooltip=[
            "Provider Category",
            "Line Items",
            "Disagrees",
            alt.Tooltip("Rate:Q", format=".1%"),
        ],
    )
    .properties(
        width=560,
        height=240,
        title="CAMPS Disagree Rate by Provider Category",
    )
    .configure_view(stroke=None)
    .configure_title(anchor="middle", fontSize=15)
)
prov_chart.save(str(FIG / "provider_disagree_chart.png"), scale_factor=2.0)
(FIG / "provider_disagree_chart.vl.json").write_text(prov_chart.to_json())
print("wrote figures/provider_disagree_chart.png + .vl.json")
