"""Assemble cert_camps_analysis.ipynb (narrative companion) with nbformat.

Run:  pixi run -e figures python build_notebook.py
Then: pixi run -e figures jupyter nbconvert --to notebook --execute --inplace cert_camps_analysis.ipynb
"""

import nbformat as nbf
from pathlib import Path

HERE = Path(__file__).resolve().parent
nb = nbf.v4.new_notebook()
md = nbf.v4.new_markdown_cell
code = nbf.v4.new_code_cell
cells = []

cells.append(md(
    "# FY2025 Medicare FFS CERT: analysis of CAMPS products\n\n"
    "**Narrative companion to `cert_camps_analysis.py`.** This notebook reproduces every "
    "figure in the methods note from the frozen CERT Public Use File.\n\n"
    "**Data source.** CMS *Medicare Fee-for-Service Comprehensive Error Rate Testing* Public "
    "Use File (data.cms.gov), reporting year 2025 (claims 1 Jul 2023 - 30 Jun 2024). The file "
    "is line-item level: one row per reviewed claim line, with a `Review Decision` of `Agree` "
    "(paid/denied correctly) or `Disagree` (improper). Pulled and frozen by `pull_cert_data.py`.\n\n"
    "**CAMPS code set.** Cellular, Acellular, and Matrix-like Products are isolated by HCPCS:\n"
    "- Application codes **A2001-A2013** (regex `^A20(0[1-9]|1[0-3])`)\n"
    "- Product codes **Q41xx-Q49xx** (regex `^Q4[1-9]`)\n\n"
    "**Metric note.** The *disagree rate* here is the share of sampled **line items** with a "
    "`Disagree` decision (a count-based rate). This is **not** the CMS headline **6.55%** "
    "improper payment rate, which is *dollar-weighted* (share of dollars, not claims)."
))

cells.append(code(
    "import json\n"
    "import polars as pl\n"
    "from great_tables import GT, loc, style\n"
    "import altair as alt\n\n"
    "df = pl.read_parquet('data/cert_ffs_2025.parquet')\n"
    "print(f'{df.height:,} line items total')\n"
    "df.head(3)"
))

cells.append(md(
    "## Isolate CAMPS\n"
    "Two OR'd regex filters on the HCPCS code."
))
cells.append(code(
    "HCPCS = 'HCPCS Procedure Code'\n"
    "is_camps = pl.col(HCPCS).str.contains(r'^A20(0[1-9]|1[0-3])') | pl.col(HCPCS).str.contains(r'^Q4[1-9]')\n"
    "camps = df.filter(is_camps)\n"
    "n_claims = camps.select(pl.col('claim_control_number').n_unique()).item()\n"
    "n_lines = camps.height\n"
    "n_hcpcs = camps.select(pl.col(HCPCS).n_unique()).item()\n"
    "print(f'{n_claims} unique claims, {n_lines} line items, {n_hcpcs} unique HCPCS codes')"
))

cells.append(md("## Disagree rate: CAMPS vs. all Medicare FFS"))
cells.append(code(
    "def disagree_rate(frame):\n"
    "    n = frame.height\n"
    "    d = frame.filter(pl.col('Review Decision') == 'Disagree').height\n"
    "    return d, n, round(100 * d / n, 1)\n\n"
    "cd, cn, crate = disagree_rate(camps)\n"
    "ad, an, arate = disagree_rate(df)\n"
    "print(f'CAMPS:   {cd}/{cn} = {crate}%')\n"
    "print(f'Overall: {ad}/{an} = {arate}%')"
))

cells.append(md(
    "## Error mix among denied (Disagree) claims\n"
    "Distribution of `Error Code` among the `Disagree` line items only."
))
cells.append(code(
    "def error_mix(frame):\n"
    "    dis = frame.filter(pl.col('Review Decision') == 'Disagree')\n"
    "    t = dis.height\n"
    "    return {r['Error Code']: round(100 * r['len'] / t, 1)\n"
    "            for r in dis.group_by('Error Code').len().sort('len', descending=True).to_dicts()}\n\n"
    "camps_err = error_mix(camps)\n"
    "overall_err = error_mix(df)\n"
    "print('CAMPS  :', camps_err)\n"
    "print('Overall:', overall_err)"
))

cells.append(md(
    "### Error-type table and chart (great_tables + altair)\n"
    "These reproduce the blog's error-type figures. CAMPS in teal, Overall CERT in amber."
))
cells.append(code(
    "TEAL, AMBER = '#009688', '#FFA000'\n"
    "ERROR_TYPES = ['Insufficient Documentation', 'Medical Necessity', 'Incorrect Coding', 'No Documentation', 'Other']\n"
    "err = pl.DataFrame([\n"
    "    {'Error Category': e, 'CAMPS': camps_err.get(e, 0.0), 'Overall CERT': overall_err.get(e, 0.0)}\n"
    "    for e in ERROR_TYPES\n"
    "])\n"
    "err_tbl = err.sort('Overall CERT', descending=True)\n"
    "bold = [i for i, r in enumerate(err_tbl.to_dicts()) if r['Error Category'] in ('Medical Necessity', 'Incorrect Coding')]\n"
    "(GT(err_tbl, rowname_col='Error Category')\n"
    "   .tab_header('CAMPS vs. Overall CERT: Error Type Distribution', 'Among claims with Disagree decisions, FY2025')\n"
    "   .fmt_percent(columns=['CAMPS', 'Overall CERT'], scale_values=False, decimals=1)\n"
    "   .sub_zero(columns='CAMPS', zero_text='None')\n"
    "   .tab_style(style.text(weight='bold'), loc.body(columns='CAMPS', rows=bold))\n"
    "   .tab_source_note('Source: FY2025 Medicare FFS CERT Public Use File'))"
))
cells.append(code(
    "err_long = (err.unpivot(index='Error Category', on=['CAMPS', 'Overall CERT'],\n"
    "                        variable_name='Sample', value_name='Percent')\n"
    "               .with_columns((pl.col('Percent')/100).alias('Share')))\n"
    "err_sort = err.sort('CAMPS', descending=True)['Error Category'].to_list()\n"
    "alt.Chart(err_long).mark_bar().encode(\n"
    "    y=alt.Y('Error Category:N', sort=err_sort, title=None),\n"
    "    yOffset=alt.YOffset('Sample:N', sort=['CAMPS', 'Overall CERT']),\n"
    "    x=alt.X('Share:Q', title='Share of Errors', axis=alt.Axis(format='.0%')),\n"
    "    color=alt.Color('Sample:N', sort=['CAMPS', 'Overall CERT'],\n"
    "                    scale=alt.Scale(domain=['CAMPS', 'Overall CERT'], range=[TEAL, AMBER]),\n"
    "                    legend=alt.Legend(title='Sample')),\n"
    "    tooltip=['Error Category', 'Sample', alt.Tooltip('Share:Q', format='.1%')],\n"
    ").properties(width=520, height=280, title='Error Type Distribution: CAMPS vs. Overall CERT').configure_view(stroke=None)"
))

cells.append(md("## Disagree rate by provider category"))
cells.append(code(
    "SUPERTYPE = {'Nurse Practitioner': 'Advanced Practitioner', 'Physician Assistant': 'Advanced Practitioner',\n"
    "    'OPPS, Laboratory (an FI), Ambulatory (Billing an FI)': 'Institutional',\n"
    "    'Critical Access Hospital (CAH) Outpatient Services': 'Institutional',\n"
    "    'Inpatient Rehabilitation Hospitals': 'Institutional', 'Inpatient Rehab Unit': 'Institutional',\n"
    "    'Podiatry': 'Podiatrist', 'Physical Therapist in Private Practice': 'Physical Therapist',\n"
    "    'Unknown Provider Type': 'Unknown'}\n"
    "MAIN = ['Podiatrist', 'Institutional', 'Physician', 'Advanced Practitioner']\n"
    "st = camps.with_columns(\n"
    "    pl.col('Provider Type').replace_strict(SUPERTYPE, default='Physician').alias('supertype'))\n"
    "prov = (st.group_by('supertype')\n"
    "          .agg(pl.len().alias('Line Items'), (pl.col('Review Decision')=='Disagree').sum().alias('Disagrees'))\n"
    "          .with_columns((100*pl.col('Disagrees')/pl.col('Line Items')).round(1).alias('Disagree Rate'))\n"
    "          .filter(pl.col('supertype').is_in(MAIN))\n"
    "          .rename({'supertype': 'Provider Category'})\n"
    "          .sort('Disagree Rate', descending=True))\n"
    "(GT(prov, rowname_col='Provider Category')\n"
    "   .tab_header('CAMPS Disagree Rate by Provider Category', 'FY2025 CERT Sample (categories with >1 line item)')\n"
    "   .fmt_percent(columns='Disagree Rate', scale_values=False, decimals=1)\n"
    "   .tab_source_note('Source: FY2025 Medicare FFS CERT Public Use File'))"
))
cells.append(code(
    "alt.Chart(prov.with_columns((pl.col('Disagree Rate')/100).alias('Rate'))).mark_bar(color=TEAL).encode(\n"
    "    y=alt.Y('Provider Category:N', sort='-x', title=None),\n"
    "    x=alt.X('Rate:Q', title='Disagree Rate', axis=alt.Axis(format='.0%')),\n"
    "    tooltip=['Provider Category', 'Line Items', 'Disagrees', alt.Tooltip('Rate:Q', format='.1%')],\n"
    ").properties(width=520, height=220, title='CAMPS Disagree Rate by Provider Category').configure_view(stroke=None)"
))

cells.append(md(
    "## Interpretation\n\n"
    "CAMPS claims were denied at a modestly higher rate than Medicare FFS as a whole "
    "(**16.0%** vs **14.1%** of sampled line items). The *mix* of denial reasons differs more "
    "than the rate: **Medical Necessity** (30.0% vs 17.3%) and **Incorrect Coding** (23.3% vs "
    "17.4%) are both markedly elevated, while **No Documentation** is absent for CAMPS. Denials "
    "concentrate in institutional (Part A) settings and among podiatrists.\n\n"
    "Again: these are **count-based** rates over the sampled CERT claims, not the dollar-weighted "
    "national improper payment rate (6.55%)."
))

nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python"},
}
out = HERE / "cert_camps_analysis.ipynb"
nbf.write(nb, out)
print(f"wrote {out}")
