# ai4s-mwf-selection

**AI4S 工作流与数据分析项目：环境微生物降解工业污染物 —— 人工选择实验论文复现**

用自建 skill **`sci-repro-viz`**（`skills/sci-repro-viz/SKILL.md`）复现
**Arias-Sánchez, Vessman, Haym, Alberti & Mitri (2024)** *Artificial selection improves pollutant degradation by bacterial communities*,
**Nature Communications 15, 7836**（DOI [10.1038/s41467-024-52190-z](https://doi.org/10.1038/s41467-024-52190-z)，CC BY 4.0）的核心定量结果，
并把全部统计量、图表、偏差记录与数据下载发布为静态报告站点。

- **仓库**：https://github.com/Luochen-zxj/ai4s-mwf-selection
- **在线报告（GitHub Pages）**：https://luochen-zxj.github.io/ai4s-mwf-selection/
- 论文：Arias-Sánchez et al. (2024) *Nat. Commun.* **15**:7836（开放获取）
- 数据：Zenodo [10.5281/zenodo.12784769](https://doi.org/10.5281/zenodo.12784769)（v1，4 个 Excel 工作簿，CC BY 4.0）
- 作者代码：Zenodo [10.5281/zenodo.12785807](https://doi.org/10.5281/zenodo.12785807)（仅含实验自动化脚本，无作图脚本）

> 打开仓库根目录的 `index.html` 即可离线浏览同一份报告。

## 一句话结论

选择处理第 18 轮 Top-5 菌群对金属加工液（MWF，工业污染物）的降解分数由第 0 轮的 61.74 ± 5.44 % 提升到 73.42 ± 7.38 %
（**+11.68 个百分点**，bootstrap 95 % CI [3.92, 18.20]，Welch p = 0.024，Mann-Whitney p = 0.036，Hedges g = 1.63）；
随机传代对照不提升（R18 65.57 ± 5.09 %，+3.83 pp，p = 0.28）。方向性结论与原文一致；同时逐项比对发现归档 v1 数据与原文正文/图中数字存在
可量化的版本差，报告全部如实列出。

## 仓库结构

```
ai4s-mwf-selection/
├── index.html, assets/, data/, .nojekyll   GitHub Pages 报告站点（由 skill 的 site 命令生成）
├── skills/sci-repro-viz/                   ★ 自建 SKILL（本项目的可复用工作流）
│   ├── SKILL.md                            任务目标、输入规范、统计与绘图步骤、质量检查、输出格式
│   ├── scripts/sci_repro.py                工作流 CLI：groups / trend / compare / site（+ zprime / dose）
│   ├── references/                         方法学与 site bundle 示例
│   └── requirements.txt
├── scripts/                                调用 SKILL 的复现脚本（按执行顺序）
│   ├── prepare_data.py                     Zenodo xlsx → results/tables/*.csv（只读输入 + SHA-256 清单）
│   ├── run_stats.py                        调 sci_repro.py groups / trend / compare → results/stats/*
│   ├── make_figures.py                     results/stats → results/figures/fig1…fig7 (.svg/.png)
│   └── build_site.py                       组装 bundle → sci_repro.py site → index.html
├── config/                                 published_values.csv（33 个原文基准值）、sources.md（来源与定义）
├── raw/                                    5 个只读原始文件（4 xlsx + 作者代码 zip）
├── results/                                tables/（21 张整洁 CSV）、stats/（全部统计 JSON）、figures/（7 图）
└── site_bundle/                            站点渲染中间产物（可重新生成）
```

## 自建 SKILL：`sci-repro-viz` 工作流设计

`sci-repro-viz`（v1.1.0）定义了一个「表格测量值 → 可审计的论文复现报告」工作流：

1. **输入规范**：原始数据只读；整洁表一行一个实验单元；每个派生数字带 n、均值 ± SD、公式与输入哈希。
2. **两组对比 `groups`**：给定分组列与数值列，输出 n、均值、SD（ddof=1）、中位数、极差、均值差（A − B）、
   bootstrap 95 % CI（组内重采样）、Welch/Student t、双侧 Mann-Whitney U（渐近正态 + 连续性 + 结校正，无结小样本另给精确 p）、
   Kolmogorov-Smirnov D/p、概率优超、Hedges g 及效应带。
3. **趋势检验 `trend`**：OLS 斜率/截距/R²、Spearman ρ/p、Pearson、Theil-Sen 斜率、成对 bootstrap 斜率 CI。
4. **发表值对照 `compare`**：按「观察 − 发表」的绝对差与可配置容差带（`--close` / `--partial`）逐项判为
   close / partial / discordant；百分、计数、p 值三套容差分别配置。
5. **站点渲染 `site`**：由 bundle 生成单页报告（摘要、KPI、章节、图、表、偏差记录、数据下载、provenance、脚注），含 `.nojekyll`。
6. **质量规则**：不修改原始数据、不修改发表值以凑近距离、所有偏差进入 `deviations` 并在页面公开、输出可追溯到具体命令与随机种子。

*本项目为完成「groups / trend / 可配置 compare 容差」需求，把 skill 从 v1.0.0 升级到 v1.1.0；全部数字均由该 CLI 产出，bootstrap 种子 20261219。*

## 调用 SKILL 的分析流程

在本目录下依次运行（Python ≥ 3.10，需 numpy / pandas / scipy / openpyxl / matplotlib）：

```bash
python scripts/prepare_data.py    # 1. 只读清洗 4 个 xlsx → results/tables 21 张 CSV + 输入 SHA-256 清单
python scripts/run_stats.py       # 2. 调 skill CLI：groups ×29、trend ×2、compare ×3 → results/stats
python scripts/make_figures.py    # 3. 7 张 SVG + PNG 图 → results/figures
python scripts/build_site.py      # 4. 调 skill site 命令 → index.html + assets/data
```

`run_stats.py` 的实际调用（节选）：

```bash
python skills/sci-repro-viz/scripts/sci_repro.py groups --input results/tables/c_r0sel_vs_r18sel.csv \
  --group-col group --value-col value --a-label round18_selection --b-label round0_selection \
  --boot 5000 --seed 20261219 --out results/stats/groups_r18sel_vs_r0sel.json

python skills/sci-repro-viz/scripts/sci_repro.py trend --input results/tables/top5_rounds.csv \
  --x-col round --y-col mean --group-col treatment --group-value Selection --boot 5000 --seed 20261219 \
  --out results/stats/trend_top5_selection.json

python skills/sci-repro-viz/scripts/sci_repro.py compare --observed results/stats/observed_percent.csv --observed-col observed \
  --published results/stats/published_percent.csv --published-col value --key metric \
  --close 0.5 --partial 2.0 --out results/stats/compare_percent.json
```

## 核心结果（全部来自 `results/stats/summary.json`）

### 1. 降解率对比（每轮 Top-5 菌群均值，%）

| 对比 | n | 均值差 (pp) | 95 % bootstrap CI | Welch p | MWU U / p | Hedges g |
|---|---|---|---|---|---|---|
| R18 Selection − R0 Selection | 5 vs 5 | **+11.68** | [3.92, 18.20] | 0.0235 | 23 / 0.0356 | 1.63 |
| R18 Selection − R18 Random | 5 vs 5 | +7.85 | [0.25, 14.43] | 0.0906 | 21 / 0.0937 | 1.12 |
| R18 Random − R0 Selection | 5 vs 5 | +3.83 | [−2.41, 9.35] | 0.2840 | 17 / 0.4020 | 0.66 |

- 水平：R0 61.74 ± 5.44 %，R18 Selection 73.42 ± 7.38 %，R18 Random 65.57 ± 5.09 %
- 趋势（19 轮 Top-5 均值）：Selection 斜率 +0.425 pp/轮（CI [−0.072, 0.909]），R² = 0.192，Spearman ρ = 0.460（p = 0.048）；Random 斜率 +0.093，ρ = 0.226（p = 0.35）
- Top-x 敏感性（x = 1…10，模仿原文 Fig. S1）：Selection − R0 全为正，x ≥ 4 时 Welch 与 MWU 均 p < 0.05；Selection − Random 仅 x = 4 时两种检验均 p < 0.05

### 2. 灭绝事件、污染对照与物种代表性

- 每轮灭绝事件：Selection 1.16 ± 1.17 vs Random 2.95 ± 1.81，Δ = −1.79（CI [−2.74, −0.84]，Welch p = 0.0010，MWU p = 0.0022，KS D = 0.526，p = 0.0092；原文 KS p = 0.013）
- 累计灭绝：22 vs 56（与作者表一致）；累计污染：58 vs 42（作者表 59 / 40，阴性对照无差异 Welch p = 0.35）
- 物种代表性（最后 5 轮每处理 50 个被平板群落，期望 18.18）：Selection 过代表 Ct、Af、Ac，低代表 At2、Ml；Random 过代表 Pr、Pf，低代表 Ac —— 与原文清单一致

### 3. 功能实验

- 搭便车者（祖先 Ct+Af+Ac+Ea 30.2 ± 4.5 %）：去 Ac 后 47.3 ± 3.5 %（+17.16 pp，Welch p = 0.0012，g = 3.67）；去 Ct 后 4.7 ± 1.2 %（−25.44 pp，p = 0.0009，g = −6.68）
- 单培养祖先（%）：Pf 66.3、Ct 57.7、At1 50.5、Kp 30.2、Ac 11.2、Pr 7.9、Sw 7.6、Ml 7.5、At2 4.0、Ea 2.1、Af 2.0
- 最佳群落 75.14 % vs Piccardi 2019 44.44 %（+30.69 pp，MWU p = 0.0077，g = 3.44）；第 18 周 vs 第 0 周 52.95 vs 39.22 %（MWU p = 0.0059）

### 4. 与原文发表值逐项对比（33 项）

| 量纲 | 项数 | close | partial | discordant | 容差 |
|---|---|---|---|---|---|
| 百分（%） | 21 | 18 | 2 | 1 | 0.5 / 2.0 pp |
| 计数 | 4 | 2 | 2 | 0 | 0 / 2 |
| p 值 | 8 | 4 | 1 | 3 | 0.01 / 0.03 |
| **合计** | **33** | **24** | **5** | **4** | |

**主要偏差与边界（完整 10 条见报告「偏差记录」与 `config/sources.md`）**

1. **归档 v1 数据与原文数字的版本差**：R0 Top-5 均值复算 61.74（原文 62.28）；R18 Random Top-5 均值复算 65.57（原文 63.47，唯一 discordant，+2.10 pp）；
   R18 Selection 73.42 ± 7.38 与原文逐位一致。污染总数 58 / 42 vs 作者表 59 / 40。因此原文三个 Wilcoxon p（0.012 / 0.033 / 0.85）无法由归档数据复现，
   本报告改报渐近 MWU（0.036 / 0.094 / 0.402）+ Welch t + KS + bootstrap CI，不报告自由度。
2. 「选择优于随机（R18）」在归档数据下为方向一致但边缘不显著（p = 0.094 vs 原文 0.033）。
3. 物种代表性算法为按报告阈值重建（实测 SD 12.0 vs 原文 11.8），仅做模式比较，不入数值 compare 表。
4. 技术重复（单培养 n = 4–12、搭便车者 n = 4）按独立观测计算；未复现 gLM 混合模型。
5. **未复现**：均匀度/生物量（Fig. 2b–e）、互作矩阵（Fig. 3d–e、Fig. 4）、线性模型（Fig. 5）、11 物种混合排名、测序与系统发育分析 —— 归档数据不含相应原始记录，作者代码档案不含作图脚本。

## 数据与许可

- 论文与原始数据：CC BY 4.0。引用请同时引用论文 DOI `10.1038/s41467-024-52190-z` 与数据 DOI `10.5281/zenodo.12784769`。
- `raw/` 内文件为 Zenodo 原始文件副本，未做任何修改；SHA-256 见 `results/tables/input_manifest.csv`。
- 本仓库的脚本与报告由 `sci-repro-viz` 1.1.0 生成，统计结果均为独立复算，不替代原文。
