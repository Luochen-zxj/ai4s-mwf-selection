# Sources and provenance — MWF disassembly-selection reproduction

## Paper

- **Title**: Artificial selection improves pollutant degradation by bacterial communities
- **Authors**: Flor I. Arias-Sánchez, Björn Vessman, Alice Haym, Géraldine Alberti, Sara Mitri
- **Journal**: *Nature Communications* 15, 7836 (2024)
- **Published**: 7 September 2024
- **DOI**: 10.1038/s41467-024-52190-z
- **License**: CC BY 4.0
- **URL**: https://www.nature.com/articles/s41467-024-52190-z

**System**: 11 bacterial species isolated from metalworking fluids (MWFs, an industrial
pollutant); 4-species communities degraded MWF (0.5 % v/v in salts + trace metals + 1 %
casamino acids). Degradation was measured on day 4 as chemical oxygen demand (COD):
`degradation_percent = (1 - COD4(sample)/COD4(abiotic control)) * 100`. Every round
29 communities per treatment were grown, the 10 best (selection) or 10 random (control)
were plated on selective media to count each species, and the selection treatment
re-assembled the next 29 communities from the disassembled pools. 18 rounds total.

## Data and code (read-only inputs, copied verbatim into `raw/`)

| File | Source | Size | SHA-256 (prefix) | License |
|---|---|---|---|---|
| `evolutionexperiment.xlsx` | Zenodo record 12784769 | 224 074 B | see `results/tables/input_manifest.csv` | CC BY 4.0 |
| `freerider.xlsx` | Zenodo record 12784769 | 21 875 B | see manifest | CC BY 4.0 |
| `interactions.xlsx` | Zenodo record 12784769 | 106 148 B | see manifest | CC BY 4.0 |
| `comparison_Piccardietal.xlsx` | Zenodo record 12784769 | 14 996 B | see manifest | CC BY 4.0 |
| `author_code_v1.0.0.zip` | Zenodo record 12785807 (`Mitri-lab/disassembly_selection_experiment` v1.0.0) | 189 065 B | see manifest | CC BY 4.0 |

- Data DOI: **10.5281/zenodo.12784769** ("Raw data used to generate all figures in the
  associated manuscript", version v1, 2024-07-19).
- Code DOI: **10.5281/zenodo.12785807**. The archive contains the experimental
  automation scripts (`selection_funcs_v010.py`, `get_*.py`); it does **not** contain
  the figure-generation scripts, so the analysis below re-derives every statistic from
  the archived Excel sheets and configures the comparison tolerances explicitly.
- Accessed: 2026-12-19. Both records were re-hashed after download (see manifest).

## Notes on definitions taken from the paper

- `degradation_percent` in `evolutionexperiment.xlsx` is the day-4 degradation relative
  to the abiotic control of that tube (`(1 - cod_day4/cod_day4_control) * 100`); the
  final community score used for selection additionally multiplies by the fraction of
  surviving species *f*. Figure 1b (the primary target here) uses `degradation_percent`
  directly, without *f* (paper Methods, Step 2; Fig. 1c legend).
- "Top 5 communities" = the five tubes with the highest `degradation_percent` within a
  treatment and round. The abiotic control tube (`community_identity = 0_0_0_0`) and
  the 29 communities are the 30 tubes listed per treatment and round.
- Extinction events per round = sum of `extinction_nsp` over the 29 community tubes of
  that treatment and round (the control tube excluded). Contamination events are
  computed the same way from `contamination_nsp`; the workbook's `Extincs_contams`
  sheet is used as an independent cross-check.
- Mono-culture degradation = `(1 - CODD3/CODD3Control) * 100` on `interactions.xlsx`
  sheet `CFUsCODs` rows with `NumberOfSpecies == 1`.
- Free-rider experiment = `freerider.xlsx` sheet `freerider`, column `Degradation`
  (4 technical wells per culture).
- Community comparison = `comparison_Piccardietal.xlsx` sheet `Degradation`
  (`Experiment` ∈ {Best, Piccardi et al 2019, Week 0, Week 18}).

## What is NOT reproduced

- 16S/whole-genome sequencing, CFU-based interaction matrices (Fig. 3D–E, Fig. 4),
  the linear model of Fig. 5, evenness / total population size panels (Fig. 2B–E),
  and the 11-species mixed community ranking (Fig. 3B) are outside this reproduction;
  the archived sheets do not contain the 4- and 11-species community rows.
