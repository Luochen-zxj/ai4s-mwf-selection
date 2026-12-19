---
name: sci-repro-viz
description: Reproducible scientific data analysis, benchmark comparison, and static report-site generation. Use when a study must be reproduced or audited from tabular measurements (CSV) exported by image-analysis pipelines (e.g. CellProfiler) or other instruments — compute assay-quality statistics such as Z'-factor with bootstrap confidence intervals, fit dose-response summaries, compare reproduced numbers against published benchmarks with tolerance bands, run two-group contrasts (bootstrap CI, Welch/Student t, Mann-Whitney, KS, Hedges g) and trend fits (OLS, Spearman, Theil-Sen), validate data contracts, and render a self-contained GitHub Pages-ready report with downloadable tables and provenance. Do not use to fabricate measurements, hide deviations from the published protocol, or claim image-level associations are causal.
---

# Sci Reproducible Data Analysis & Visualization (`sci-repro-viz`)

A dependency-light toolkit for turning a table of measurements into an auditable,
publication-grade reproduction report.

## When to use

- You have a CSV/TSV table (one row per experimental unit or per well/image) and a
  published quantitative benchmark to verify.
- You need defensible summary statistics: Z'-factor, effect sizes, bootstrap CIs,
  dose-response summaries, minimum effective dose.
- You need to deliver a static site (GitHub Pages) that states what was reproduced,
  what deviated, and how every number was computed.

## Core rules (non-negotiable)

1. **Raw data are read-only.** Never overwrite the input CSV. Every output records
   the input path and SHA-256 hash.
2. **Pre-specify the primary readout** in the study spec before looking at results;
   secondary/sensitivity readouts are labeled as exploratory.
3. **Every derived number carries n and uncertainty.** Report mean ± SD, bootstrap
   95% CI, and the exact formula used.
4. **Published vs reproduced are separate columns.** Never edit a published value
   to make a match look closer. Report Δ and classify agreement transparently.
5. **Deviations are first-class content.** Protocol changes (runtime version,
   path rewrites, sharding, metric choice) go into `deviations` and appear on the
   report page.
6. **Units stay honest.** Pixel-derived values are reported as pixels unless a
   validated calibration exists.

## Commands

Run with any Python ≥ 3.10 that has `numpy` and (optionally) `scipy`:

```bash
python scripts/sci_repro.py zprime   --input wells.csv --well-col well --value-col readout \
                                     --role-col role --neg-label negative --pos-label positive \
                                     --boot 5000 --seed 20261219 --out zprime.json
python scripts/sci_repro.py dose     --input wells.csv --dose-col dose --value-col readout \
                                     --role-col role --dose-label dose --neg-label dose_zero \
                                     --out dose_response.json
python scripts/sci_repro.py groups   --input contrast.csv --group-col group --value-col value \
                                     --a-label treated --b-label control --boot 5000 --seed 20261219 \
                                     --out groups.json
python scripts/sci_repro.py trend    --input series.csv --x-col round --y-col value \
                                     [--group-col treatment --group-value Selected] \
                                     --boot 5000 --seed 20261219 --out trend.json
python scripts/sci_repro.py compare  --observed observed_zprime.csv --observed-col z_prime \
                                     --published published_zprime.csv --published-col published_zprime \
                                     --key assay --close 0.05 --partial 0.10 --out comparison.json
python scripts/sci_repro.py site     --bundle site_bundle --out site
```

### `zprime`

Computes Cohen's Z'-factor on a well-level readout:

```
Z' = 1 − 3·(SD_pos + SD_neg) / |mean_pos − mean_neg|      (sample SD, ddof = 1)
```

Outputs JSON with: group summaries, signal window, noise, Z', bootstrap 95% CI
(resampling wells with replacement inside each control group), population-SD
sensitivity value, Welch t-test p, Mann-Whitney U p, ROC-AUC of positive vs
negative controls, and a Zhang band (`excellent` ≥ 0.5, `marginal` 0–0.5,
`failed` < 0).

### `dose`

Summarises each dose level (n, mean, SD, median, fold change vs the dose-0
baseline, normalised response), finds the **lowest dose above baseline** (mean
greater than baseline mean + 3·SD and above 20 % of the top-dose response,
sustained across all higher doses), and fits a 4-parameter logistic curve on
log10(dose) for dose > 0 with a bootstrap 95 % CI for EC50. Fits that do not
converge are reported as `null` with a note instead of being forced.

### `groups`

Compares two independent groups on one numeric column. Reports n, mean, SD,
median, min, max for each group, the difference in means and medians with
bootstrap 95 % CIs (resampling within each group, fixed seed), Welch t-test
(t, df, p), Student t-test, two-sided Mann-Whitney U (normal approximation with
continuity and tie correction, plus exact p when there are no ties and
n1·n2 ≤ 400), two-sample Kolmogorov-Smirnov D and p, probability of superiority
(U/n1n2), and Hedges' g with a `negligible|small|medium|large` band.
For paired designs or more than two groups, split the contrasts and state the
multiple-comparison plan in the report.

### `trend`

For an ordered series (e.g. round vs. per-round summary) reports Spearman ρ and
p, Pearson r and p, OLS slope/intercept/R², Theil-Sen slope with its 95 % CI,
and a pairs-bootstrap 95 % CI of the OLS slope. Optional `--group-col/--group-value`
restricts the series to one facet.

### `compare`

Joins observed and published tables by key and adds `delta`, `abs_delta`,
`pct_delta`, and an agreement label with configurable absolute tolerances in the
metric's own unit: `--close` (default 0.05) → `close`, `--partial` (default
0.10) → `partial`, otherwise `discordant`. Percent-scale metrics should pass
tolerances in percentage points (e.g. `--close 0.5 --partial 2.0`); p-values
need a separate table with tolerances in probability units (e.g. 0.01 / 0.03).

### `site`

Takes a **bundle directory** containing:

```text
site_bundle/
├── site.json          # report metadata, abstract, KPIs, sections, downloads, deviations, provenance
├── assets/            # SVG figures, styles, images referenced by the sections
└── data/              # CSV/JSON tables linked from the page
```

and renders a responsive static site into `--out` (plus `.nojekyll` for GitHub
Pages). All CSS/JS are inline so the site works without a CDN. `site.json`
schema:

```json
{
  "title": "…", "kicker": "…", "subtitle": "…",
  "meta": [{"label": "…", "value": "…"}],
  "abstract": ["paragraph 1", "paragraph 2"],
  "kpis": [{"label": "…", "value": "…", "sub": "…", "tone": "good|warn|bad|neutral"}],
  "sections": [{"id": "results", "nav": "结果", "title": "…", "lead": "…", "html": "…"}],
  "downloads": [{"label": "…", "href": "data/…", "desc": "…"}],
  "deviations": [{"item": "…", "detail": "…"}],
  "provenance": [{"label": "…", "value": "…"}],
  "footnote": "…",
  "generated": "ISO-8601 timestamp"
}
```

`sections[].html` is trusted HTML written by the analyst; it may contain tables
(`<table>`), figures (`<figure class="fig-card"><img src="assets/…">`), callouts
(`<div class="callout">`), and code blocks (`<pre><code>`).

## Required report content

1. Question and pre-specified readout.
2. Data & pipeline provenance (input hashes, row counts, software versions).
3. Main quantitative result with uncertainty (tables/figures).
4. Reproduction scorecard: reproduced vs published, Δ, agreement band.
5. QC (missing values, outliers, zero-count units, per-unit variability).
6. Deviations from the published protocol.
7. Limitations and what the result does **not** establish.
8. Downloads for every table used in the figures.

## References

- `references/methodology.md` — formulas, QC checklist, chart rules.
- `references/site_bundle_example.json` — minimal valid bundle.
- `requirements.txt` — `numpy`, `scipy` (matplotlib only for chart builders).
