# FY2025 Medicare FFS CERT Analysis of CAMPS Products

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.21521234.svg)](https://doi.org/10.5281/zenodo.21521234)
[![License: CC BY 4.0](https://img.shields.io/badge/License-CC%20BY%204.0-blue.svg)](LICENSE)

A citable, fully reproducible methods note behind a set of FY2025 CERT statistics on CAMPS
(Cellular, Acellular, and Matrix-like Products / skin substitutes). It documents the data
source, the CAMPS code set, the metric definitions, and two ways to reproduce every number:
an authoritative Python script and a step-by-step Excel recipe.

## Headline results

- CAMPS disagree rate **16.0%** vs **14.1%** for the overall Medicare FFS CERT sample.
- Among denied CAMPS claims: Medical Necessity **30.0%** (vs 17.3%), Incorrect Coding
  **23.3%** (vs 17.4%), zero No Documentation.
- 173 unique claims / 188 line items / 26 HCPCS codes in the FY2025 public sample.

These are **count-based** rates over sampled claim lines. They are not the CMS headline
**6.55%** national improper payment rate, which is dollar-weighted. See `methods_note.pdf`.

## Data source

CMS "Medicare Fee-for-Service Comprehensive Error Rate Testing" Public Use File (reporting
year 2025), from the CMS open data portal:

- Landing page: https://data.cms.gov/provider-compliance/fee-for-service-error-rate-improper-payment/medicare-fee-for-service-comprehensive-error-rate-testing
- Open Data API (latest = RY2025): https://data.cms.gov/data-api/v1/dataset/6395b458-2f89-4828-8c1a-e1e16b723d48/data

The frozen copy used here is in `data/` (CSV + Parquet) with `data/provenance.json`. CMS
suppresses HCPCS codes with 10 or fewer claims in the universe; results describe the public
sample.

## Contents

| File | What it is |
|------|-----------|
| `methods_note.qmd` / `.pdf` | The citable methods note (render with Quarto/Typst). |
| `pull_cert_data.py` | Pulls the file from the CMS Open Data API; freezes CSV + Parquet + provenance. |
| `cert_camps_analysis.py` | Authoritative reproduction; asserts every headline value; writes `results.json`. |
| `cert_camps_analysis.ipynb` | Narrative notebook companion (same steps, rendered table + chart). |
| `make_figures.py` | Rebuilds all four blog figures: `error_type_table`, `error_type_chart`, `provider_disagree_table`, `provider_disagree_chart` (great_tables PNG+HTML, altair PNG+vl.json). |
| `build_notebook.py` | Regenerates the notebook from source. |
| `results.json` | Machine-readable results (single source for the note, table, and chart). |
| `data/` | Frozen input (CSV, Parquet) + `provenance.json`. |
| `figures/` | Generated table and chart. |

## Reproduce

Uses the self-contained [Pixi](https://pixi.sh) environment defined in `pixi.toml`. Run `pixi install`
once, then:

```bash
pixi run python pull_cert_data.py        # 1. fetch + freeze
pixi run python cert_camps_analysis.py   # 2. reproduce + assert
pixi run python make_figures.py          # 3. table + chart
pixi run python build_notebook.py        # 4. (re)build notebook
pixi run jupyter nbconvert --to notebook --execute --inplace cert_camps_analysis.ipynb
pixi run quarto render methods_note.qmd  # 5. PDF
```

A passing `cert_camps_analysis.py` run is itself the verification: it fails loudly if any
headline number drifts.

## How to cite

Derived analysis (this note):

> Tunyiswa Z. FY2025 Medicare FFS CERT Analysis of CAMPS Products: Data Source and Methods.
> Open Wound Research; 2026. doi:10.5281/zenodo.21521234

Underlying data:

> Centers for Medicare and Medicaid Services. Medicare Fee-for-Service Comprehensive Error
> Rate Testing, Public Use File, reporting year 2025. CMS; 2026. (accessed 23 July 2026).

## License

- Code, note, and figures: [CC-BY-4.0](LICENSE).
- Data in `data/`: U.S. Government public-domain CMS Public Use File, redistributed unmodified.
