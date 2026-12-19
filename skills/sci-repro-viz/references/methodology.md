# Methodology notes for `sci-repro-viz`

## Z'-factor (Zhang, Chung & Oldenburg, 1999)

For a control-based screen with positive (p) and negative (n) controls measured
on independent wells:

```
Z' = 1 - 3 * (SD_p + SD_n) / |mean_p - mean_n|
```

- SD uses the sample standard deviation (n - 1 denominator).
- 1 is ideal; ≥ 0.5 = excellent assay; 0–0.5 = marginal; < 0 = unusable.
- Z' rewards a large signal window relative to control noise on **both** sides.
- Confidence interval: percentile bootstrap, resampling wells within each control
  group independently (B = 5000 by default, fixed seed recorded in output).
- Because Z' is computed on well-level scalars, the choice of readout matters.
  Pre-specify one primary readout; report alternatives only as sensitivity
  analyses and never select the readout that "looks best" as primary.

## Dose-response summary

- Group wells by nominal dose; report n, mean, SD, median, fold-change vs the
  dose-zero baseline, and normalised response `(mean - mean0) / (mean_max - mean0)`.
- Lowest effective dose: smallest dose whose mean exceeds `mean0 + 3 * SD0` and
  20 % of the top-dose response, and where all higher doses also exceed that bar.
  This is a descriptive threshold rule, not a significance claim.
- 4PL fit (optional, exploratory): `y = bottom + (top - bottom) / (1 + 10^((logEC50 - x) * hill))`
  with x = log10(dose), dose > 0. Report EC50 in dose units with bootstrap CI and
  R². If the fit fails or hits bounds, report `null`.

## QC checklist

- Row count matches the expected design (e.g. 96-well plate).
- Required columns present; no duplicate keys.
- Missing / non-numeric values counted per column.
- Zero-cell or zero-signal units listed explicitly.
- Robust outliers per group (modified z = 0.6745·|x − median| / MAD > 3.5).
- Per-unit variability is part of the result, not noise to be deleted.

## Agreement bands (reproduction scorecard)

| |Δ| = |observed − published| | label |
|---|---|---|
| ≤ 0.05 | close |
| ≤ 0.10 | partial |
| > 0.10 | discordant |

These thresholds are reporting conventions, not claims of statistical identity.

## Chart rules

- SVG, no external fonts or libraries needed at view time.
- Label axes with units; state n in the caption or panel title.
- Colour palette: deep green `#0f5c4a` (reproduced), ink `#14251f`,
  gold `#c58b2a` (published), clay red `#b4452f` (positive controls),
  muted teal `#4f8a7b` (negative controls), paper `#f5f1e8`.
- Every figure has a caption that states what is plotted, n, and the summary
  statistic; error bars are defined in the caption.

## Provenance

Record for each dataset: absolute path, SHA-256, row count, and modification
time. Record software: Python version, package versions, external pipeline name
and exact version string. The report page should let a reader download the
tables used in every figure.
