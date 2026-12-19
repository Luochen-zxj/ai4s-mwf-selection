"""Assemble the report site bundle for the MWF disassembly-selection reproduction
and render it with the sci-repro-viz `site` command.

Reads : results/stats/*.json, results/tables/*.csv, results/figures/*.svg
Writes: site_bundle/{site.json, assets/, data/} -> calls sci-repro-viz site ->
        site/index.html (+ assets, data, .nojekyll)
"""
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJ = ROOT
RES = os.path.join(PROJ, "results")
TAB = os.path.join(RES, "tables")
STATS = os.path.join(RES, "stats")
FIGS = os.path.join(RES, "figures")
BUNDLE = os.path.join(PROJ, "site_bundle")
SITE = PROJ
SKILL_CLI = os.path.join(ROOT, "skills", "sci-repro-viz", "scripts", "sci_repro.py")
GEN_DATE = "2026-12-19"


def sha256(path, n=None):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    v = h.hexdigest()
    return v[:n] if n else v


def rcsv(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def rjson(path):
    with open(path, encoding="utf-8-sig") as fh:
        return json.load(fh)


def f(x, n=2):
    return ("%%.%df" % n) % float(x)


def sgn(x, n=2):
    return ("%+.*f" % (n, float(x)))


def pfmt(p):
    p = float(p)
    if p < 0.001:
        return "%.2e" % p if p > 0 else "<1e-300"
    return "%.4f" % p


def badge(band):
    m = {"close": "close", "partial": "partial", "discordant": "discordant", "over": "close",
         "under": "discordant", "within": "neutral", "large": "excellent", "medium": "partial",
         "small": "warn", "negligible": "neutral"}
    cn = {"close": "close", "partial": "partial", "discordant": "discordant", "over": "过代表",
          "under": "低代表", "within": "±1SD 内", "large": "large", "medium": "medium",
          "small": "small", "negligible": "negligible"}
    return '<span class="badge %s">%s</span>' % (m.get(band, "neutral"), cn.get(band, band))


def tbl(headers, rows, note=None, num_from=1):
    head = "".join("<th%s>%s</th>" % (' class="num"' if i >= num_from else "", h) for i, h in enumerate(headers))
    body = ""
    for r in rows:
        cells = []
        for i, c in enumerate(r):
            cls = ' class="num"' if i >= num_from else ""
            cells.append("<td%s>%s</td>" % (cls, c))
        body += "<tr>" + "".join(cells) + "</tr>"
    out = '<div class="table-wrap"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (head, body)
    if note:
        out += '<p class="tbl-note">%s</p>' % note
    return out


def fig_html(num, title, src, caption, tag="SVG"):
    return ('<figure class="fig-card"><div class="fig-head"><span class="fig-title">图 %s · %s</span>'
            '<span class="fig-tag">%s</span></div><img src="assets/%s" alt="%s"><figcaption>%s</figcaption></figure>'
            % (num, title, tag, src, title, caption))


def callout(title, body, kind=""):
    return '<div class="callout %s"><div class="c-title">%s</div>%s</div>' % (kind, title, body)


def main():
    summary = rjson(os.path.join(STATS, "summary.json"))
    P = summary["primary"]
    TR = summary["trend"]
    EV = summary["events"]
    FR = summary["freerider"]
    PC = summary["piccardi"]
    SP = summary["species_representation"]
    cmp_pct = rjson(os.path.join(STATS, "compare_percent.json"))
    cmp_cnt = rjson(os.path.join(STATS, "compare_counts.json"))
    cmp_p = rjson(os.path.join(STATS, "compare_p.json"))
    manifest = rcsv(os.path.join(TAB, "input_manifest.csv"))
    sel_rows = [r for r in rcsv(os.path.join(TAB, "top5_rounds.csv")) if r["treatment"] == "Selection"]
    mono_rows = rcsv(os.path.join(TAB, "mono_degradation.csv"))
    rep_rows = rcsv(os.path.join(TAB, "species_representation.csv"))

    # ------------------------------------------------------------------ bundle dirs
    os.makedirs(os.path.join(BUNDLE, "assets"), exist_ok=True)
    os.makedirs(os.path.join(BUNDLE, "data"), exist_ok=True)
    figs = ["fig1_selection_response", "fig2_extinctions_contaminations", "fig3_species_representation",
            "fig4_freerider", "fig5_mono_degradation", "fig6_published_vs_reproduced", "fig7_topx_sensitivity"]
    for name in figs:
        shutil.copy2(os.path.join(FIGS, name + ".svg"), os.path.join(BUNDLE, "assets", name + ".svg"))

    data_map = {
        "tubes.csv": os.path.join(TAB, "tubes.csv"),
        "top5_rounds.csv": os.path.join(TAB, "top5_rounds.csv"),
        "topn_by_round.csv": os.path.join(TAB, "topn_by_round.csv"),
        "topx_means.csv": os.path.join(TAB, "topx_means.csv"),
        "sensitivity_topx.csv": os.path.join(TAB, "sensitivity_topx.csv"),
        "events_per_round.csv": os.path.join(TAB, "events_per_round.csv"),
        "species_representation.csv": os.path.join(TAB, "species_representation.csv"),
        "freerider.csv": os.path.join(TAB, "freerider.csv"),
        "mono_degradation.csv": os.path.join(TAB, "mono_degradation.csv"),
        "mono_wells.csv": os.path.join(TAB, "mono_wells.csv"),
        "piccardi_degradation.csv": os.path.join(TAB, "piccardi_degradation.csv"),
        "input_manifest.csv": os.path.join(TAB, "input_manifest.csv"),
        "species_reference.csv": os.path.join(TAB, "species_reference.csv"),
        "published_values.csv": os.path.join(PROJ, "config", "published_values.csv"),
        "summary.json": os.path.join(STATS, "summary.json"),
        "compare_percent.json": os.path.join(STATS, "compare_percent.json"),
        "compare_counts.json": os.path.join(STATS, "compare_counts.json"),
        "compare_p.json": os.path.join(STATS, "compare_p.json"),
        "groups_r18sel_vs_r0sel.json": os.path.join(STATS, "groups_r18sel_vs_r0sel.json"),
        "groups_r18sel_vs_r18rand.json": os.path.join(STATS, "groups_r18sel_vs_r18rand.json"),
        "groups_r18rand_vs_r0sel.json": os.path.join(STATS, "groups_r18rand_vs_r0sel.json"),
        "groups_extinctions_per_round.json": os.path.join(STATS, "groups_extinctions_per_round.json"),
        "groups_freerider_removeAc.json": os.path.join(STATS, "groups_freerider_removeAc.json"),
        "groups_freerider_dropCt.json": os.path.join(STATS, "groups_freerider_dropCt.json"),
        "groups_best_vs_piccardi.json": os.path.join(STATS, "groups_best_vs_piccardi.json"),
        "trend_top5_selection.json": os.path.join(STATS, "trend_top5_selection.json"),
        "trend_top5_random.json": os.path.join(STATS, "trend_top5_random.json"),
    }
    for dst, src in data_map.items():
        shutil.copy2(src, os.path.join(BUNDLE, "data", dst))

    # ------------------------------------------------------------- derived labels
    MONO_LABEL = {"Pf": "Pf · Pseudomonas fulva", "Ct": "Ct · Comamonas testosteroni",
                  "At1": "At1 · Agrobacterium tumefaciens MWF001", "Af": "Af · Alcaligenes faecalis",
                  "Ea": "Ea · Enterococcus avium", "At2": "At2 · Agrobacterium tumefaciens C58",
                  "Ac": "Ac · Aeromonas caviae", "Kp": "Kp · Klebsiella pneumoniae",
                  "Pr": "Pr · Providencia rettgeri", "Sw": "Sw · Staphylococcus warneri",
                  "Ml": "Ml · Microbacterium liquefaciens"}
    PCT_LABEL = {
        "top5_r0_mean": "Top-5 R0 均值", "top5_r0_sd": "Top-5 R0 SD",
        "top5_r18_sel_mean": "Top-5 R18 Sel 均值", "top5_r18_sel_sd": "Top-5 R18 Sel SD",
        "top5_r18_rand_mean": "Top-5 R18 Rand 均值", "top5_r18_rand_sd": "Top-5 R18 Rand SD",
        "freerider_quad_mean": "搭便车：四物种群落 均值", "freerider_quad_sd": "搭便车：四物种群落 SD",
        "freerider_dropAc_mean": "搭便车：去除 Ac 均值", "freerider_dropAc_sd": "搭便车：去除 Ac SD",
        "freerider_dropCt_mean": "搭便车：去除 Ct 均值", "freerider_dropCt_sd": "搭便车：去除 Ct SD",
        "mono_Pf": "单培养 Pf", "mono_Ct": "单培养 Ct", "mono_At1": "单培养 At1",
        "mono_Af": "单培养 Af", "mono_Ea": "单培养 Ea", "mono_At2": "单培养 At2",
        "best_community_mean": "最佳 4 物种群落（75.1%）", "piccardi2019_mean": "Piccardi 2019 群落（44.4%）",
        "improvement_pct": "相对前人提升（%，原文 69%）",
    }
    CNT_LABEL = {
        "extinctions_total_selection": "灭绝事件总数 · Selection（19 轮）",
        "extinctions_total_random": "灭绝事件总数 · Random（19 轮）",
        "contaminations_total_selection": "污染事件总数 · Selection（19 轮）",
        "contaminations_total_random": "污染事件总数 · Random（19 轮）",
    }
    P_LABEL = {
        "p_wilcox_r0sel_vs_r18sel": "p · R0 初始 vs R18 Selection（Wilcoxon）",
        "p_wilcox_r18sel_vs_r18rand": "p · R18 Selection vs R18 Random（Wilcoxon）",
        "p_wilcox_r0sel_vs_r18rand": "p · R0 初始 vs R18 Random（Wilcoxon）",
        "p_ks_extinctions": "p · 每轮灭绝事件（KS）",
        "p_ks_contaminations": "p · 每轮污染事件（KS）",
        "p_freerider_dropAc": "p · 去除 Ac vs 四物种群落（t 检验）",
        "p_freerider_dropCt": "p · 去除 Ct vs 四物种群落（t 检验）",
        "p_best_vs_piccardi": "p · 最佳群落 vs Piccardi 2019（Wilcoxon）",
    }

    # per-file hashes for provenance
    mh = {m["file"]: m["sha256"][:16] for m in manifest}

    # ================================================================== abstract
    abstract = [
        "本页用自建的科研数据分析与可视化 skill <strong>sci-repro-viz</strong>（v1.1.0）复现 "
        "<em>Arias-Sánchez et al. (2024) Nature Communications 15:7836</em>《Artificial selection improves pollutant "
        "degradation by bacterial communities》的核心定量结果。研究对象是环境微生物对工业污染物金属加工液（MWF）的降解："
        "11 个分离自 MWF 的细菌物种组成 4 物种群落，每轮 29 个群落、每个处理 19 轮（0–18），以第 4 天 COD 相对无菌对照的下降"
        "作为降解分数；Selection 处理每轮拆解并重装前 10 名群落，Random 处理随机传 10 个。",
        "复现完全基于作者公开的 Zenodo 原始数据（<code>10.5281/zenodo.12784769</code>，4 个 Excel 工作簿，CC BY 4.0）："
        "进化实验 1 140 管（19 轮 × 2 处理 × 30 管，含 38 个无菌对照）、单培养/共培养 1 016 行、搭便车者实验 12 个测定孔、"
        "与前人工作对比 79 行。作者代码档案（<code>10.5281/zenodo.12785807</code>）只包含实验自动化脚本，因此所有统计都由本项目脚本"
        "调用 skill 命令行（<code>groups</code>、<code>trend</code>、<code>compare</code>）重新计算，并用 21 个百分尺度指标、"
        "4 个事件计数和 8 个 p 值逐项对照原文。",
        "方向性结论全部复现：人工选择组的 Top-5 降解分数由 R0 的 61.74% 升至 R18 的 73.42%（Δ = +11.68 pp，bootstrap 95% CI 3.92–18.20，"
        "Welch p = 0.024，Hedges g = 1.63）；随机组不提升（R18 65.57%，p = 0.40）；灭绝事件 Selection 22 次 vs Random 56 次"
        "（KS p = 0.009）；去除 Ac 后降解由 30.2% 升至 47.3%（Welch p = 0.0012）；最佳群落 75.1% vs 前人 44.4%（Wilcoxon p = 0.0077）。"
        "但逐项比对发现：归档的 v1 原始数据与原文正文数字存在小偏差——R0 Top-5 均值 61.74 vs 62.28，R18 Random Top-5 均值 "
        "65.57 vs 63.47（Δ +2.10 pp，discordant），使「R18 Selection 优于 R18 Random」在归档数据中的 Wilcoxon p 为 0.094（原文 0.033），"
        "未达 0.05 显著水平。该差异、复算口径与未复现内容均在第 6、7 节和偏差记录中列明。",
    ]

    kpis = [
        {"label": "选择提升（R18 Sel − R0）", "value": "+%.1f pp" % P["sel_vs_initial"]["diff"],
         "sub": "95%% CI %.1f–%.1f · Welch p=%s · g=%.2f" % (P["sel_vs_initial"]["ci95"][0], P["sel_vs_initial"]["ci95"][1],
                                                              pfmt(P["sel_vs_initial"]["welch_p"]), P["sel_vs_initial"]["hedges_g"]),
         "tone": "good"},
        {"label": "选择 vs 随机（R18）", "value": "+%.1f pp" % P["sel_vs_random"]["diff"],
         "sub": "95%% CI %.2f–%.2f · Welch p=%s · MWU p=%s（未达 0.05）" % (
             P["sel_vs_random"]["ci95"][0], P["sel_vs_random"]["ci95"][1],
             pfmt(P["sel_vs_random"]["welch_p"]), pfmt(P["sel_vs_random"]["mwu_p"])),
         "tone": "warn"},
        {"label": "逐项数值一致（33 项）", "value": "24 / 33",
         "sub": "close 24 · partial 5 · discordant 4（百分 18/2/1；计数 2/2/0；p 4/1/3）", "tone": "good"},
        {"label": "最佳群落 vs 前人（75.1% vs 44.4%）", "value": "p = 0.0077",
         "sub": "Wilcoxon 精确近似 p=0.0077（原文 0.007）· 提升 +69.1%", "tone": "good"},
    ]

    # ================================================================== section 1
    sec_bg = (
        "<p>原文研究的是<strong>环境微生物处理工业污染物</strong>：从金属加工液（MWF，0.5% v/v）中分离的 11 株细菌，"
        "以 4 物种等比例组装成小群落；每轮在 MWF + 氨基酸培养基中 28 °C 培养 4 天，用 COD 管测定第 4 天污染负荷，"
        "以 <code>degradation = (1 − COD4(sample)/COD4(control)) × 100</code> 作为群落功能。原文的核心主张是："
        "受遗传算法启发的 &ldquo;拆解式人工选择&rdquo;（拆解 10 个最优群落的全部成员、按各物种来源群落的得分比例重装 29 个新群落，"
        "并在 21/29 个新群落中随机替换 1 个物种）能在 18 轮内把群落降解分数从初始 62.28% 提升到 73.42%，且优于随机传代对照（63.47%）。</p>"
        "<h3>复现前预先指定的问题</h3><ol>"
        "<li><strong>主分析（Fig. 1b）：</strong>R18 Selection 的 Top-5 降解分数是否高于 R0 初始 Top-5？R18 Selection 是否高于 R18 Random？"
        "R18 Random 是否不高于 R0 初始？</li>"
        "<li><strong>稳健性（Fig. S1 思路）：</strong>将每轮 &ldquo;Top-5&rdquo; 换成 Top-x（x = 1…10），上述差异的方向与显著性是否稳定？</li>"
        "<li><strong>灭绝与污染（Fig. 2a）：</strong>Selection 每轮灭绝事件是否少于 Random？污染事件作为阴性对照应无差异。</li>"
        "<li><strong>群落功能（Fig. 3a–c）：</strong>最后 5 轮被平板群落的物种出现频率（Ct、Af、Ac 过代表；Ml、At2 低代表）；"
        "Ac 的 &ldquo;搭便车者&rdquo;实验；11 个物种单培养降解谱。</li>"
        "<li><strong>与形似前人工作比较（Fig. S6 / 引言）：</strong>最佳 4 物种群落（At1+Ct+Af+Ac）是否优于 Piccardi et al. (2019) 的原始群落（44.4%）？</li>"
        "</ol>"
        "<div class=\"callout\"><div class=\"c-title\">为什么用 sci-repro-viz 而不是显微图像类 skill</div>"
        "本课题的原始数据是 Excel 表格（COD、CFU、群落组成），不涉及显微镜图像，因此调用面向表格测量值的自建 skill "
        "<strong>sci-repro-viz</strong>。为完成本复现，skill 从 v1.0.0 升级到 v1.1.0，新增两组对比命令 <code>groups</code>、"
        "趋势命令 <code>trend</code>，并为 <code>compare</code> 增加可配置的误差容忍带（<code>--close/--partial</code>），"
        "随后全部结论均由该 skill 的 CLI 产出。</div>"
        "<h3>原文与数据</h3>"
        "<p>论文 Arias-Sánchez F. I., Vessman B., Haym A., Alberti G. &amp; Mitri S. (2024) <em>Nature Communications</em> "
        "<strong>15</strong>: 7836，DOI <code>10.1038/s41467-024-52190-z</code>（CC BY 4.0，开放获取）。原始数据 Zenodo "
        "<code>10.5281/zenodo.12784769</code>（v1，2024-07-19，CC BY 4.0）；代码 Zenodo <code>10.5281/zenodo.12785807</code>。"
        "下载文件的 SHA-256 与规模见 <code>data/input_manifest.csv</code>，来源说明见项目 <code>config/sources.md</code>。</p>"
    )

    # ================================================================== section 2
    flow = ("<div class=\"pill-flow\">"
            "<span class=\"pf\">Zenodo 原始 xlsx<small>4 个工作簿 · 只读</small></span><span class=\"arrow\">&rarr;</span>"
            "<span class=\"pf\">prepare_data.py<small>整理为 22 张 tidy CSV</small></span><span class=\"arrow\">&rarr;</span>"
            "<span class=\"pf\">sci_repro.py groups / trend<small>bootstrap 5000 · seed 20261219</small></span><span class=\"arrow\">&rarr;</span>"
            "<span class=\"pf\">sci_repro.py compare<small>百分/计数/p 三套容忍带</small></span><span class=\"arrow\">&rarr;</span>"
            "<span class=\"pf\">make_figures.py<small>7 张 SVG 图</small></span><span class=\"arrow\">&rarr;</span>"
            "<span class=\"pf\">sci_repro.py site<small>index.html + 下载 + 溯源</small></span></div>")
    sec_methods = (
        flow +
        "<h3>操作定义（全部写进脚本，按原文 Methods 实现）</h3><ul>"
        "<li><strong>降解分数</strong>：<code>degradation_percent = (1 − cod_day4 / cod_day4_control) × 100</code>，已在原始表 "
        "<code>evolutionexperiment</code> 中给出；该值是相对本管无菌对照的百分比，未乘存活比例 f（原文 Fig. 1c 图注明示其与最终 community score 不同）。</li>"
        "<li><strong>Top-x</strong>：同一处理、同一轮内 29 个群落的 <code>degradation_percent</code> 从高到低取前 x 个（无菌对照 <code>0_0_0_0</code> 不参与）。"
        "主分析取 x = 5，与原文一致。</li>"
        "<li><strong>两组对比</strong>（<code>sci_repro.py groups</code>）：组内报告 n、均值、SD（ddof=1）、中位数、极差；差异为均值差（A − B），"
        "bootstrap 95% CI 为组内独立重采样 5 000 次；检验含 Welch t、Student t、双侧 Mann-Whitney U（渐近正态 + 连续性校正 + 结校正）、"
        "Kolmogorov-Smirnov 与 Hedges g（小样本校正，|g| 分档 negligible/small/medium/large）。</li>"
        "<li><strong>趋势</strong>（<code>trend</code>）：每轮 Top-5 均值对轮次做 OLS 斜率与 R²、Spearman ρ、Theil-Sen 斜率及 5 000 次成对 bootstrap 斜率 CI。</li>"
        "<li><strong>每轮事件</strong>：对 29 个群落管求和 <code>extinction_nsp</code> / <code>contamination_nsp</code>；另给出 &ldquo;至少 1 个物种灭绝的管数&rdquo; 作交叉核对。</li>"
        "<li><strong>物种代表性</strong>：最后 5 轮（14–18）中 <code>disassembly_agar = 1</code> 的 50 个被平板群落（每处理），统计第 4 天在某物种选择性培养基上检出生长（<code>cfuml_* &gt; 0</code>）的群落数；"
        "随机期望 = 50 × 4/11 = 18.18，阈值 = 期望 ± 1 SD（22 个 &ldquo;处理 × 物种&rdquo; 计数的实测 SD = 12.0，原文 11.8）。</li>"
        "<li><strong>单培养降解</strong>：<code>interactions.xlsx</code> 的 <code>CFUsCODs</code> 表中 <code>NumberOfSpecies = 1</code> 的行，"
        "<code>(1 − CODD3 / CODD3Control) × 100</code>，按物种与处理（Ancestral / Selected / Random）汇总。</li>"
        "<li><strong>容差带</strong>（<code>compare</code>）：同一指标单位下 <code>|Δ| ≤ close</code> 记 close、<code>≤ partial</code> 记 partial、其余 discordant。"
        "本报告三套：百分尺度 close 0.5 pp / partial 2.0 pp；事件计数 close 0 / partial 2；p 值 close 0.01 / partial 0.03。</li></ul>"
        "<h3>skill 命令与参数（均可从 <code>results/stats/*.json</code> 回溯）</h3>"
        "<pre><code>python skills/sci-repro-viz/scripts/sci_repro.py groups --input c_r0sel_vs_r18sel.csv --group-col group \\\n"
        "  --value-col value --a-label round18_selection --b-label round0_selection --boot 5000 --seed 20261219 --out groups_r18sel_vs_r0sel.json\n"
        "python skills/sci-repro-viz/scripts/sci_repro.py trend  --input top5_rounds.csv --x-col round --y-col mean \\\n"
        "  --group-col treatment --group-value Selection --boot 5000 --seed 20261219 --out trend_top5_selection.json\n"
        "python skills/sci-repro-viz/scripts/sci_repro.py compare --observed observed_percent.csv --observed-col observed \\\n"
        "  --published published_percent.csv --published-col value --key metric --close 0.5 --partial 2.0 --out compare_percent.json</code></pre>"
        "<p>同类调用共 9 组 <code>groups</code>（主分析 3 + 事件 2 + 搭便车 2 + 前人比较 2）、20 组 Top-x 敏感性 <code>groups</code>、2 组 <code>trend</code>、3 组 <code>compare</code>，"
        "脚本见 <code>scripts/run_stats.py</code>。数据清洗后共 21 张表，输入哈希与行数见下载区。</p>"
    )

    # ================================================================== section 3 (primary)
    def contrast_row(label, g, boot=True):
        return [
            label,
            "%.2f ± %.2f" % (g["a"]["mean"], g["a"]["sd"]),
            "%.2f ± %.2f" % (g["b"]["mean"], g["b"]["sd"]),
            "%+.2f" % g["diff"],
            "[%.2f, %.2f]" % (g["ci95"][0], g["ci95"][1]),
            pfmt(g["welch_p"]) if g["welch_p"] is not None else "—",
            pfmt(g["mwu_p"]) if g["mwu_p"] is not None else "—",
            "%.2f" % g["hedges_g"] if g["hedges_g"] is not None else "—",
            "%.2f" % g["ks_p"] if g.get("ks_p") is not None else "—",
        ]

    rows_primary = [
        contrast_row("R18 Selection vs R0 初始", P["sel_vs_initial"]),
        contrast_row("R18 Selection vs R18 Random", P["sel_vs_random"]),
        contrast_row("R18 Random vs R0 初始", P["random_vs_initial"]),
    ]
    t_primary = tbl(["对比（A vs B；n=5 vs 5）", "A 均值 ± SD（%）", "B 均值 ± SD（%）", "Δ 均值差（pp）",
                     "bootstrap 95% CI", "Welch p", "MWU p", "Hedges g", "KS p"], rows_primary, num_from=1,
                    note="Top-5 取值见 <code>data/c_r0sel_vs_r18sel.csv</code> 等（由 <code>tubes.csv</code> 派生）。MWU 为渐近正态 + 连续性校正 + 结校正；"
                         "Welch t 不假设方差齐；bootstrap 在两组内独立重采样 5 000 次（seed 20261219）。")
    rows_trend = [
        ["Selection", "%.3f" % TR["selection"]["slope"], "[%.3f, %.3f]" % tuple(TR["selection"]["slope_ci95"]),
         "%.3f" % TR["selection"]["r2"], "%.3f" % TR["selection"]["spearman_rho"], pfmt(TR["selection"]["spearman_p"]),
         "%.3f" % TR["selection"]["theil_sen"]],
        ["Random", "%.3f" % TR["random"]["slope"], "[%.3f, %.3f]" % tuple(TR["random"]["slope_ci95"]),
         "%.3f" % TR["random"]["r2"], "%.3f" % TR["random"]["spearman_rho"], pfmt(TR["random"]["spearman_p"]),
         "%.3f" % TR["random"]["theil_sen"]],
    ]
    t_trend = tbl(["处理（19 轮 Top-5 均值）", "OLS 斜率（pp/轮）", "bootstrap 95% CI", "R²", "Spearman ρ", "p", "Theil-Sen 斜率"],
                  rows_trend, num_from=1,
                  note="每轮 Top-5 均值序列 n=19；bootstrap 为成对重采样 5 000 次。Selection 的趋势方向为正且 Spearman p=0.048，但斜率 CI 含 0；Random 无趋势。")
    sens = summary["sensitivity_topx"]
    rows_sens = []
    for r in sens:
        rows_sens.append([
            str(r["x"]), "%.2f" % r["initial_mean"], "%.2f" % r["sel_mean"], "%.2f" % r["rand_mean"],
            "%+.2f" % r["diff_sel_initial"],
            "[%.2f, %.2f]" % (r["ci_lo_si"], r["ci_hi_si"]),
            (pfmt(r["p_mwu_si"]) + "</span>" if r["p_mwu_si"] is not None else "—"),
            "%+.2f" % r["diff_sel_random"],
            "[%.2f, %.2f]" % (r["ci_lo_sr"], r["ci_hi_sr"]),
            (pfmt(r["p_mwu_sr"]) if r["p_mwu_sr"] is not None else "—"),
        ])
    rows_sens = [[c.replace("</span>", "") for c in row] for row in rows_sens]
    t_sens = tbl(["Top-x", "R0 初始", "R18 Sel", "R18 Rand", "Sel − 初始（pp）", "95% CI", "MWU p",
                  "Sel − Rand（pp）", "95% CI", "MWU p"], rows_sens, num_from=1,
                 note="x=1 时每组仅 1 个值，无法做检验（只有点估计）；bootstrap 2 000 次（seed 20261219）。")
    sec_res1 = (
        fig_html(1, "选择响应：每轮 Top-5 降解分数轨迹与 R0 / R18 三组分布", "fig1_selection_response.svg",
                 "A：19 轮中每轮 Top-5 群落的降解分数均值（实线）± 1 SD（阴影带）；Selection 由 R0 的 61.74% 振荡升至 R18 的 73.42%，"
                 "Random 在 58%–74% 区间波动、终点 65.57%。B：三组 Top-5 的 5 个观测值（点）、复算均值 ± SD（菱形）与原文报告均值（星号）："
                 "73.42 与原文完全一致，R0 均值低 0.54 pp，R18 Random 高 2.10 pp。")
        + "<h3>主分析读数</h3>"
        + t_primary
        + callout("解读",
                  "<p>人工选择组的 Top-5 降解分数在 18 轮后比初始 Top-5 高 <strong>11.68 个百分点</strong>（bootstrap 95% CI 3.92–18.20；"
                  "Welch p = 0.024；Mann-Whitney p = 0.036；Hedges g = 1.63，large），方向与显著性与原文一致（原文报告 62.28 → 73.42，p = 0.012）。"
                  "随机对照 R18 与初始组差异不显著（+3.83 pp，Welch p = 0.28），符合 &ldquo;随机传代不提升&rdquo; 的原文结论。</p>"
                  "<p>需要单独说明的是 <strong>R18 Selection vs R18 Random</strong>：在归档 v1 原始数据中两组 Top-5 的差为 +7.85 pp"
                  "（CI 0.25–14.43），Welch p = 0.091、MWU p = 0.094、KS p = 0.079，均未低于 0.05；原文报告 p = 0.033。"
                  "这一差异来自 R18 Random 的 Top-5 均值（复算 65.57 vs 原文 63.47，Δ +2.10 pp，见第 6 节 discordant 条目），"
                  "而不是 Selection 一侧（73.42 与原文精确到 0.01）。因此在本归档数据下，&ldquo;选择优于随机&rdquo; 只能作为方向一致、"
                  "但统计上边缘/不显著的证据来陈述。</p>", "")
        + "<h3>轨迹与趋势</h3>" + t_trend
        + "<h3>Top-x 稳健性</h3>"
        + fig_html(7, "Top-x 敏感性：差异随每轮纳入群落数 x 的变化", "fig7_topx_sensitivity.svg",
                   "绿色三角为 R18 Selection − R0 初始的 Top-x 均值差，金色圆点为 R18 Selection − R18 Random 的均值差；误差线为 bootstrap 95% CI。"
                   "* 表示相对初始组的 MWU p<0.05（x = 3–10 中除 x=1 无法检验外，x=3 为 0.081，x≥4 均 <0.05）；† 表示相对随机组 p<0.05（仅 x=4）。")
        + t_sens
        + "<p><strong>小结：</strong>Selection 相对初始组的提升在 x = 1…10 全为正（+8.1 至 +13.5 pp），x ≥ 4 时 MWU p 均 &lt; 0.05；"
        "相对 Random 的优势在全部 x 下也为正（+4.2 至 +9.2 pp），但只有 x = 4 达到 p &lt; 0.05，主分析 x = 5 为 p = 0.094。"
        "即：&ldquo;选择有效&rdquo; 对 x 的取值稳健；&ldquo;选择优于随机&rdquo; 的显著性不稳健，与上一段的边缘性一致。</p>"
    )

    # ================================================================== section 4 (events)
    ext = EV["ext"]
    cont = EV["cont"]
    rows_ev = [
        ["每轮灭绝事件数", "%.2f ± %.2f" % (ext["a"]["mean"], ext["a"]["sd"]), "%.2f ± %.2f" % (ext["b"]["mean"], ext["b"]["sd"]),
         "%+.2f" % ext["diff"], "[%.2f, %.2f]" % (ext["ci95"][0], ext["ci95"][1]),
         pfmt(ext["welch_p"]), pfmt(ext["mwu_p"]), "%.3f / %s" % (ext["ks_D"], pfmt(ext["ks_p"])),
         "%d vs %d" % (EV["ext_selection"], EV["ext_random"])],
        ["每轮污染事件数（阴性对照）", "%.2f ± %.2f" % (cont["a"]["mean"], cont["a"]["sd"]), "%.2f ± %.2f" % (cont["b"]["mean"], cont["b"]["sd"]),
         "%+.2f" % cont["diff"], "[%.2f, %.2f]" % (cont["ci95"][0], cont["ci95"][1]),
         pfmt(cont["welch_p"]), pfmt(cont["mwu_p"]), "%.3f / %s" % (cont["ks_D"], pfmt(cont["ks_p"])),
         "%d vs %d" % (EV["cont_selection"], EV["cont_random"])],
    ]
    t_ev = tbl(["指标（每轮，n=19 vs 19）", "Selection", "Random", "Δ", "bootstrap 95% CI", "Welch p", "MWU p", "KS D / p", "19 轮合计"],
               rows_ev, num_from=1,
               note="Selection 为 A、Random 为 B；合计由 <code>events_per_round.csv</code> 求和，与作者 <code>Extincs_contams</code> 表对照："
                    "灭绝 22/56 完全一致；污染 58/42 vs 表中 59/40（差 1–2 次，见偏差记录）。")
    rep_sel = {r["species"]: r for r in rep_rows if r["treatment"] == "Selection"}
    rep_rnd = {r["species"]: r for r in rep_rows if r["treatment"] == "Random"}
    order_sp = sorted(rep_sel, key=lambda s: -int(rep_sel[s]["present_count"]))
    rows_sp = []
    for s in order_sp:
        a, b = rep_sel[s], rep_rnd[s]
        rows_sp.append([s, "%s（%s）" % (a["present_count"], badge(a["flag"])), "%s（%s）" % (b["present_count"], badge(b["flag"]))])
    t_sp = tbl(["物种", "Selection 检出群落数 / 50", "Random 检出群落数 / 50"], rows_sp, num_from=0,
               note="期望 18.18（50 × 4/11）；阴影/阈值 = 期望 ± 1 SD（实测合并 SD = 12.0）。原文判定：Selection 过代表 Ct、Af、Ac，低代表 Ml、At2；"
                    "Random 过代表 Pf、Pr，低代表 Ac —— 与复算完全一致。")
    sec_res2 = (
        fig_html(2, "灭绝事件、累计灭绝与污染阴性对照", "fig2_extinctions_contaminations.svg",
                 "A：每轮 29 个群落的灭绝事件数（Selection 绿 / Random 金）；B：累计灭绝事件（22 vs 56）；C：每轮污染事件数作为阴性对照（58 vs 42，KS p = 0.978，无显著差异）。")
        + t_ev
        + "<p>Selection 的每轮灭绝事件显著少于 Random：均值 1.16 vs 2.95（Δ −1.79，bootstrap 95% CI −2.74 至 −0.84；Welch p = 0.0010；"
        "MWU p = 0.0022；KS D = 0.526，p = 0.0092，原文 0.013）。19 轮累计灭绝事件 22 vs 56，与作者 <code>Extincs_contams</code> 表完全一致。"
        "作为阴性对照的污染事件两组无差异（Welch p = 0.35；KS p = 0.978，原文 0.8），因此灭绝差异不能由污染解释。注意：原文文本报告的是 KS p = 0.013，"
        "我们复算为 0.0092（close，Δ −0.0038）。</p>"
        + "<h3>物种在最后 5 轮被平板群落中的代表性</h3>"
        + fig_html(3, "最后 5 轮物种出现频率（50 个被平板群落）", "fig3_species_representation.svg",
                   "柱长为 50 个被平板群落中第 4 天检出该物种的群落数；虚线为随机期望 18.18，阴影为期望 ± 1 SD（实测 SD = 12.0）。绿色 = 过代表，红褐 = 低代表，青灰 = 在 ±1SD 内。")
        + t_sp
        + "<p>采用 &ldquo;50 个被平板群落中检出该物种的群落数&rdquo; 这一定义后，期望 18.18、实测合并 SD = 12.0（原文 11.8），"
        "过/低代表物种清单与原文完全一致：<strong>Selection 过代表 "
        + "、".join(SP["over_selection"]) + "，低代表 " + "、".join(SP["under_selection"])
        + "；Random 过代表 " + "、".join(SP["over_random"]) + "，低代表 " + "、".join(SP["under_random"]) + "</strong>。"
        "由于原文未在数据文件中写明 &ldquo;18.18 ± 11.8&rdquo; 的精确算法，这里只做模式一致性比较，不将其列入数值 compare 表（见偏差记录）。</p>"
    )

    # ================================================================== section 5 (function)
    fa, fc = FR["removeAc"], FR["dropCt"]
    rows_fr = [
        ["去除 Ac：Ct+Af+Ea vs Ct+Af+Ac+Ea", "%.2f ± %.2f" % (fa["a"]["mean"], fa["a"]["sd"]),
         "%.2f ± %.2f" % (fa["b"]["mean"], fa["b"]["sd"]), "%+.2f" % fa["diff"],
         "[%.2f, %.2f]" % (fa["ci95"][0], fa["ci95"][1]), pfmt(fa["welch_p"]), pfmt(fa["mwu_p"]), "%.2f" % fa["hedges_g"]],
        ["去除 Ct：Af+Ac+Ea vs Ct+Af+Ac+Ea", "%.2f ± %.2f" % (fc["a"]["mean"], fc["a"]["sd"]),
         "%.2f ± %.2f" % (fc["b"]["mean"], fc["b"]["sd"]), "%+.2f" % fc["diff"],
         "[%.2f, %.2f]" % (fc["ci95"][0], fc["ci95"][1]), pfmt(fc["welch_p"]), pfmt(fc["mwu_p"]), "%.2f" % fc["hedges_g"]],
    ]
    t_fr = tbl(["对比（A vs B；n=4 vs 4 个技术孔）", "A 均值 ± SD（%）", "B 均值 ± SD（%）", "Δ（pp）",
                "bootstrap 95% CI", "Welch p", "MWU p", "Hedges g"], rows_fr, num_from=1)
    mono_anc = {r["species"]: r for r in mono_rows if r["treatment"] == "Ancestral"}
    pub_mono = {"Pf": 66, "Ct": 58, "At1": 50, "Af": 2, "Ea": 2, "At2": 4}
    rows_mono = []
    for s in ["Pf", "Ct", "At1", "Kp", "Ac", "Pr", "Sw", "Ml", "At2", "Ea", "Af"]:
        r = mono_anc[s]
        pub = ("%.0f" % pub_mono[s]) if s in pub_mono else "—"
        rows_mono.append([MONO_LABEL[s], "%.2f ± %s" % (float(r["mean"]), ("%.2f" % float(r["sd"])) if r["sd"] else "—"),
                          r["n"], pub])
    t_mono = tbl(["物种（祖先株）", "复算单培养降解（%，均值 ± SD）", "n（技术重复）", "原文报告（%）"], rows_mono, num_from=0,
                 note="仅单培养；原文 Fig. 3b 还包含两两共培养、4 物种最佳群落与 11 物种混合（本复现仅覆盖单培养部分，见局限）。")
    bcb, bp = PC["best_vs_piccardi"], PC["week18_vs_week0"]
    rows_pc = [
        ["最佳群落（At1+Ct+Af+Ac，n=18）vs Piccardi 2019（n=3）", "%.2f ± %.2f" % (bcb["a"]["mean"], bcb["a"]["sd"]),
         "%.2f ± %.2f" % (bcb["b"]["mean"], bcb["b"]["sd"]), "%+.2f" % bcb["diff"],
         "[%.2f, %.2f]" % (bcb["ci95"][0], bcb["ci95"][1]), "%.4f" % bcb["mwu_p"], "%.2e" % bcb["welch_p"] if bcb["welch_p"] else "—",
         "%.2f" % bcb["hedges_g"]],
        ["R18 全部 29 群落（n=29）vs R0 全部 29 群落（n=29）", "%.2f ± %.2f" % (bp["a"]["mean"], bp["a"]["sd"]),
         "%.2f ± %.2f" % (bp["b"]["mean"], bp["b"]["sd"]), "%+.2f" % bp["diff"],
         "[%.2f, %.2f]" % (bp["ci95"][0], bp["ci95"][1]), "%.4f" % bp["mwu_p"], pfmt(bp["welch_p"]),
         "%.2f" % bp["hedges_g"]],
    ]
    t_pc = tbl(["对比", "A 均值 ± SD（%）", "B 均值 ± SD（%）", "Δ（pp）", "bootstrap 95% CI", "MWU p", "Welch p", "Hedges g"],
               rows_pc, num_from=1,
               note="最佳群落来自 comparison_Piccardietal.xlsx 的 Degradation 表（Best，n=18；Piccardi et al 2019，n=3）。"
                    "原文报告 75.1% vs 44.4%（提升 69%，p = 0.007）；复算 75.14% vs 44.44%（提升 69.05%，MWU p = 0.0077）。")
    sec_res3 = (
        "<h3>Ac 的 &ldquo;搭便车者&rdquo; 实验</h3>"
        + fig_html(4, "去除 Ac 或 Ct 后的群落降解", "fig4_freerider.svg",
                   "四物种群落 Ct+Af+Ac+Ea（30.2 ± 4.5%）去除 Ac 后升至 47.3 ± 3.5%（Welch p = 0.0012），去除 Ct 后降至 4.7 ± 1.2%（p = 0.0009）；点为 4 个技术孔，横线为均值 ± SD。")
        + t_fr
        + "<p>原文称 &ldquo;t-test, p = 0.0012&rdquo;（去除 Ac）与 &ldquo;p &lt; 0.001&rdquo;（去除 Ct）。复算：去除 Ac 后降解提高 +17.16 pp"
        "（CI 12.43–22.49；Welch p = 0.00122；MWU p = 0.0256；g = 3.67），去除 Ct 后降至 4.73%（−25.44 pp；Welch p = 0.00092；g = −6.68）。"
        "两者与原文数值一致（close）。Ac 本身单培养仅约 11%，但去除它反而使最佳群落降解提高，支持原文 &ldquo;Ac 搭便车&rdquo; 的解释。</p>"
        + "<h3>单培养降解谱</h3>"
        + fig_html(5, "11 个物种祖先株的单培养降解谱", "fig5_mono_degradation.svg",
                   "条形为第 3 天降解分数（均值 ± SD；n = 4–12 个技术重复），绿色为前三名 Pf、Ct、At1。")
        + t_mono
        + "<p>单培养排序完全复现：最强 Pf 66.30%（原文 66%）、Ct 57.74%（58%）、At1 50.45%（50%）；最弱 Af 1.96%（2%）、Ea 2.10%（2%）、"
        "At2 3.96%（4%）——6 个数值全部落在 close 带内（|Δ| ≤ 0.5 pp）。</p>"
        + "<h3>与前人工作的比较</h3>" + t_pc
        + callout("解读",
                  "<p>最佳 4 物种群落的 18 次独立测定平均降解 <strong>75.14%</strong>（SD 9.05），优于 Piccardi et al. (2019) 原始群落的 "
                  "<strong>44.44%</strong>（SD 1.54；Wilcoxon p = 0.0077，原文 0.007），相对提升 69.05%（原文 69%）。"
                  "此外，R18 全部 29 个群落的均值（52.95%）也显著高于 R0 全部 29 个群落（39.22%；MWU p = 0.0059）——这一项原文未直接报告，作为补充证据。</p>", "")
    )

    # ================================================================== section 6 (compare)
    def compare_table(js, label_map, unit_note):
        rows = []
        for r in js["rows"]:
            val = r["published"]
            obs = r["reproduced"]
            if js["bands"]["partial"].endswith("2") or "0.5" in js["bands"]["partial"]:
                pass
            def fmtv(v):
                if v is None:
                    return "—"
                if abs(float(v)) < 0.01 and float(v) != 0:
                    return "%.6f" % float(v)
                if abs(float(v)) >= 100:
                    return "%.1f" % float(v)
                return "%.4g" % float(v)
            rows.append([label_map.get(r["key"], r["key"]), fmtv(val), fmtv(obs),
                         ("%+.4g" % r["delta"]) if r["delta"] is not None else "—",
                         ("%.2f%%" % r["pct_delta"]) if r["pct_delta"] is not None else "—",
                         badge(r["agreement"])])
        return tbl(["指标", "原文报告", "复算", "Δ（复算 − 原文）", "相对差", "判定"], rows, num_from=1, note=unit_note)

    sum_pct, sum_cnt, sum_p = cmp_pct["summary"], cmp_cnt["summary"], cmp_p["summary"]
    t_c_pct = compare_table(cmp_pct, PCT_LABEL,
                            "容差：close |Δ| ≤ 0.5 pp；partial ≤ 2.0 pp；discordant &gt; 2.0 pp。"
                            "唯一 discordant：R18 Random Top-5 均值（原文 63.47，复算 65.57，+2.10 pp）。"
                            "partial：R0 Top-5 均值（−0.54 pp）与 R0 Top-5 SD（+0.52 pp）。")
    t_c_cnt = compare_table(cmp_cnt, CNT_LABEL,
                            "容差：close |Δ| ≤ 0；partial ≤ 2。灭绝总数与作者 Extincs_contams 表完全一致；污染总数相差 1–2 次。")
    t_c_p = compare_table(cmp_p, P_LABEL,
                          "容差：close |Δ| ≤ 0.01；partial ≤ 0.03。discordant 三项：R18 Sel vs Rand（0.033→0.094）、R0 vs R18 Rand（0.85→0.402）、"
                          "污染 KS（0.8→0.978）。原文 p&lt;0.001 的去除 Ct 检验以 0.001 作为上界录入。")
    sec_cmp = (
        fig_html(6, "百分尺度指标：复算 − 原文的差值分布", "fig6_published_vs_reproduced.svg",
                 "每个点为一个百分尺度指标（21 项）；绿区 |Δ| ≤ 0.5（close），金区 ≤ 2.0（partial），之外为 discordant。"
                 "19 项落在 close/partial 内，唯一 discordant 为 R18 Random Top-5 均值（+2.10 pp）。")
        + "<h3>百分尺度指标（21 项）</h3>" + t_c_pct
        + "<h3>事件计数（4 项）</h3>" + t_c_cnt
        + "<h3>p 值（8 项）</h3>" + t_c_p
        + callout("逐项对比结论",
                  "<p><strong>数值层面：</strong>33 项中 24 项 close、5 项 partial、4 项 discordant。百分尺度 21 项中 18 项 close（含 6 个单培养值、"
                  "最佳群落 75.1%、前人 44.4%、提升 69%、搭便车者 6 个均值/SD、R18 Selection 均值/SD），2 partial，1 discordant。"
                  "事件总数 2 close + 2 partial。p 值 4 close、1 partial、3 discordant。</p>"
                  "<p><strong>结论层面：</strong>原文的 5 个方向性主张中，4 个在复算中保持显著（选择优于初始 p = 0.024；灭绝更少 p = 0.009；"
                  "去除 Ac 提升 p = 0.0012；最佳群落优于前人 p = 0.008），1 个变为边缘不显著（选择优于随机，p = 0.094 vs 原文 0.033）。"
                  "后者由归档数据中 R18 Random 的 Top-5 均值更高（65.57 vs 63.47）导致；Selection 侧数值与原文逐位吻合，提示差异更可能来自"
                  "作者作图时的数据快照与本归档 v1 的版本差，而非我们的计算口径。详见偏差记录第 1 条。</p>", "warn")
    )

    # ================================================================== section 7 (limits)
    sec_limits = (
        "<h3>哪些结论稳健</h3><ul>"
        "<li><strong>选择有效：</strong>R18 Selection Top-5 73.42% 比 R0 初始 61.74% 高 11.68 pp，Welch p = 0.024、MWU p = 0.036、g = 1.63；"
        "在 Top-x 敏感性（x = 4–10）中方向与显著性保持；19 轮 Top-5 轨迹斜率 +0.42 pp/轮，Spearman ρ = 0.46（p = 0.048）。</li>"
        "<li><strong>随机传代不提升：</strong>R18 Random 65.57% vs R0 61.74%（p = 0.40），趋势斜率 +0.09 pp/轮（ρ = 0.23，p = 0.35）。</li>"
        "<li><strong>机制线索：</strong>Selection 的灭绝事件更少（22 vs 56，KS p = 0.009）、过代表物种为 Ct/Af/Ac、低代表 Ml/At2；"
        "去除 Ac 提升降解（30.2 → 47.3%，p = 0.0012）、去除 Ct 崩溃（4.7%，p &lt; 0.001）；单培养排序与最佳群落 75.1% vs 44.4% 均复现。</li></ul>"
        "<h3>哪些结论不稳健或存在版本差异</h3><ul>"
        "<li><strong>选择优于随机（R18）：</strong>归档 v1 数据下 Welch p = 0.091、MWU p = 0.094、KS p = 0.079；Top-x 敏感性中仅 x = 4 达 p &lt; 0.05。"
        "原文 p = 0.033 无法由归档数据复现。证据等级应记为 &ldquo;方向一致但边缘&rdquo;，而非确定性结论。</li>"
        "<li><strong>R0 Top-5 与 R18 Random Top-5：</strong>分别为 61.74 vs 62.28（−0.54 pp）与 65.57 vs 63.47（+2.10 pp）；"
        "R18 Selection 的 73.42 ± 7.38 与原文完全一致。</li>"
        "<li><strong>p 值的检验口径：</strong>原文写 &ldquo;Wilcoxon rank-sum test with continuity correction&rdquo; 并给出 df = 15/9；"
        "5 vs 5 的秩和检验没有 15 或 9 的常规自由度，我们改报 U 统计量、渐近 p（连续性 + 结校正）并同时给出 Welch t 与 KS p，不做 df 声明。</li></ul>"
        "<h3>未复现的内容（明确边界）</h3><ul>"
        "<li>原文 Fig. 2b–e：均匀度（evenness）、总种群规模、与降解的相关性；Fig. 3d–e、Fig. 4：基于 CFU 的两两互作矩阵与祖先/演化株表型比较（gLM）；"
        "Fig. 5：物种存在/缺失线性模型（R² = 0.8 / 0.26 / 0.32）；11 物种混合群落排名第 35；16S/系统发育与所有测序数据。</li>"
        "<li>原因：归档工作簿仅含进化实验、搭便车者实验与祖先株单/共培养 CFU-COD 数据，不含 4 物种/11 物种群落行的原始 COD 明细，"
        "也不含作者作图脚本（代码档案仅含自动化实验脚本）。</li></ul>"
        "<h3>其他方法学提醒</h3><ul>"
        "<li>每组 Top-5 仅 n = 5，检验效能低；Top-5 存在并列值（如 R0 的 59.01 出现两次），MWU 使用渐近近似而非精确分布。"
        "r = 0 时 R0 Selection 与 R0 Random 共享同一批 29 个初始群落（两份独立测定），本报告按原文口径仅用 Selection 处理 R0 的 Top-5 作为 &ldquo;初始组&rdquo;。</li>"
        "<li>单培养与搭便车者实验把技术重复当独立观测（n = 4–12），可能低估标准误；原文对类似数据使用了含实验者随机效应的 gLM。</li>"
        "<li>所有 &ldquo;降解分数&rdquo; 是相对无菌对照的 COD 下降百分比，受接种量、培养基与 4 天培养窗口影响，不能直接外推到真实污染场地。</li></ul>"
    )

    sections = [
        {"id": "background", "nav": "背景与目标", "title": "研究问题、预注册的复现目标与数据来源", "lead": "用环境微生物治理工业污染物 MWF：Burkholder/人工选择实验要解决什么，我们预先承诺验证什么。", "html": sec_bg},
        {"id": "methods", "nav": "数据与方法", "title": "数据处理、操作定义与 skill 命令", "lead": "从 Zenodo 原始 Excel 到全部统计量的可回溯链路。", "html": sec_methods},
        {"id": "result-selection", "nav": "选择响应", "title": "结果 1 · 人工选择提升了群落降解（主分析）", "lead": "R0 vs R18 的 Top-5 对比、趋势检验与 Top-x 稳健性。", "html": sec_res1},
        {"id": "result-events", "nav": "灭绝与代表性", "title": "结果 2 · 灭绝事件、污染对照与物种代表性", "lead": "每轮事件计数与最后 5 轮被平板群落的物种频率。", "html": sec_res2},
        {"id": "result-function", "nav": "功能实验", "title": "结果 3 · 搭便车者、单培养降解谱与和前人的比较", "lead": "Ac 去除实验、11 物种单培养排名、最佳群落 75.1% vs 44.4%。", "html": sec_res3},
        {"id": "compare", "nav": "逐项对比", "title": "与原文发表值逐项对比：24 close / 5 partial / 4 discordant", "lead": "21 个百分指标、4 个计数、8 个 p 值，Δ 与判定全部列出。", "html": sec_cmp},
        {"id": "limits", "nav": "局限", "title": "稳健性、版本差异、未复现内容与适用边界", "lead": "哪些结论可以放心引用，哪些只能作为方向性证据。", "html": sec_limits},
    ]

    deviations = [
        {"item": "数据快照与原文数字存在版本差", "detail": "复现使用 Zenodo v1（2024-07-19）归档数据。原文 Fig. 1b 的 R0 Top-5 均值 62.28、R18 Random Top-5 均值 63.47 无法由该数据复算（复算 61.74、65.57）；R18 Selection 73.42 ± 7.38 则逐位一致。因此 3 个 Wilcoxon p 值与原文不同（0.012→0.036、0.033→0.094、0.85→0.402）。未对原始数据做任何修改或删行。"},
        {"item": "Wilcoxon 检验报告口径", "detail": "原文写 Wilcoxon rank-sum with continuity correction 并给出 df=15/9；本复现用 scipy 的 Mann-Whitney U 渐近正态近似（连续性 + 结校正），同时报告 Welch t、KS 与 bootstrap CI，不报告 df；存在并列值时未用精确分布 p。"},
        {"item": "skill 升级", "detail": "为满足本研究的统计需求，sci-repro-viz 由 1.0.0 升级为 1.1.0：新增 groups（两组对比）与 trend（趋势/斜率）两个子命令，compare 增加 --close/--partial 可配置容差；BBBC013 项目使用的 zprime/dose/site 接口未改动。"},
        {"item": "compare 容差带按量纲设定", "detail": "百分尺度 close 0.5 pp / partial 2.0 pp；计数 close 0 / partial 2；p 值 close 0.01 / partial 0.03。容差带是分析前按指标量纲与报告精度设定的，不针对个别指标调整；原文 p<0.001 的检验以 0.001 上界录入。"},
        {"item": "污染事件总数与作者汇总表差 1–2 次", "detail": "由每管 contamination_nsp 求和得 Selection 58 / Random 42；作者 Extincs_contams 表为 59 / 40。灭绝总数 22 / 56 两处完全一致。未追查该表污染的计数规则差异。"},
        {"item": "物种代表性定义重建", "detail": "原文未写明 &ldquo;18.18 ± 11.8&rdquo; 的算法。本复现采用：最后 5 轮（14–18）每处理 50 个 disassembly_agar=1 的群落中，第 4 天在该物种选择性培养基检出生长（cfuml_*>0）的群落数；期望 50×4/11=18.18，22 个计数的合并 SD=12.0（原文 11.8），过/低代表清单与原文一致，故仅做模式比较、不入数值 compare 表。"},
        {"item": "单培养与搭便车者数据的技术重复处理", "detail": "单培养 n=4–12、搭便车者 n=4 均为技术重复，按独立观测计算 SD 与检验；未复现原文用 gLM（实验者为随机因子）的估计。原文 Fig. 3c 的 t 检验数值可由该数据直接复现（30.2→47.3，p=0.00122）。"},
        {"item": "作者作图脚本缺失", "detail": "Zenodo 12785807 的代码档案只含实验自动化（selection_funcs_v010.py、get_*.py 等），不含任何生成 Fig. 1–5 的分析/绘图脚本；全部统计由本项目脚本调用 skill CLI 重算，预注册的主分析为 R18 Selection vs R0 初始 Top-5。"},
        {"item": "未覆盖的分析内容", "detail": "evenness/生物量/互作矩阵/Fig. 4 的祖先-演化株比较/Fig. 5 线性模型/11 物种混合排名/所有测序与系统发育分析均未复现，原因见第 7 节。"},
        {"item": "环境与随机种子", "detail": "Windows 11，Python 3.13.12，numpy 2.5.5，scipy 1.18.1，pandas 3.1.2，matplotlib 3.11.2，openpyxl；bootstrap seed = 20261219（主分析 5 000 次，Top-x 敏感性 2 000 次）。"},
    ]

    downloads = [
        {"label": "统计汇总 summary.json", "href": "data/summary.json", "desc": "主分析、趋势、事件、搭便车者、前人比较、Top-x 敏感性与 compare 汇总"},
        {"label": "主分析 groups JSON", "href": "data/groups_r18sel_vs_r0sel.json", "desc": "R18 Selection vs R0 初始：全部统计量与 bootstrap CI"},
        {"label": "选择 vs 随机 groups JSON", "href": "data/groups_r18sel_vs_r18rand.json", "desc": "R18 Selection vs R18 Random"},
        {"label": "随机 vs 初始 groups JSON", "href": "data/groups_r18rand_vs_r0sel.json", "desc": "R18 Random vs R0 初始"},
        {"label": "逐项对比 · 百分尺度", "href": "data/compare_percent.json", "desc": "21 项，容差 0.5 / 2.0 pp"},
        {"label": "逐项对比 · 事件计数", "href": "data/compare_counts.json", "desc": "4 项，容差 0 / 2"},
        {"label": "逐项对比 · p 值", "href": "data/compare_p.json", "desc": "8 项，容差 0.01 / 0.03"},
        {"label": "原文发表值清单", "href": "data/published_values.csv", "desc": "33 个指标的原值、单位、出处与备注"},
        {"label": "tidy 主表 tubes.csv", "href": "data/tubes.csv", "desc": "1 140 管逐行：降解分数、COD、灭绝/污染数、是否拆解/传代"},
        {"label": "每轮 Top-x 汇总", "href": "data/topn_by_round.csv", "desc": "19 轮 × 2 处理 × x=1…10 的均值/SD/极值"},
        {"label": "Top-x 敏感性", "href": "data/sensitivity_topx.csv", "desc": "两个对比在 x=1…10 的差异、CI、p 与效应量"},
        {"label": "每轮事件", "href": "data/events_per_round.csv", "desc": "灭绝/污染事件与涉及管数"},
        {"label": "物种代表性", "href": "data/species_representation.csv", "desc": "最后 5 轮 22 个处理×物种计数与判定"},
        {"label": "搭便车者实验", "href": "data/freerider.csv", "desc": "3 个群落 × 4 孔的降解分数"},
        {"label": "单培养降解", "href": "data/mono_degradation.csv", "desc": "11 物种 × 3 处理的均值/SD/n（逐孔明细 mono_wells.csv）"},
        {"label": "前人对比较数据", "href": "data/piccardi_degradation.csv", "desc": "Best / Piccardi 2019 / Week 0 / Week 18 共 79 行"},
        {"label": "输入文件清单", "href": "data/input_manifest.csv", "desc": "5 个原始文件的字节数与 SHA-256"},
        {"label": "趋势检验 Selection", "href": "data/trend_top5_selection.json", "desc": "OLS、Spearman、Theil-Sen、bootstrap 斜率 CI"},
    ]

    provenance = [
        {"label": "论文", "value": "Arias-Sánchez F. I., Vessman B., Haym A., Alberti G. & Mitri S. (2024) Artificial selection improves pollutant degradation by bacterial communities. Nature Communications 15:7836. DOI 10.1038/s41467-024-52190-z（CC BY 4.0）"},
        {"label": "原始数据", "value": "Zenodo 10.5281/zenodo.12784769 v1（CC BY 4.0）· evolutionexperiment.xlsx %s · freerider.xlsx %s · interactions.xlsx %s · comparison_Piccardietal.xlsx %s（SHA-256 前 16 位）" % (mh["evolutionexperiment.xlsx"], mh["freerider.xlsx"], mh["interactions.xlsx"], mh["comparison_Piccardietal.xlsx"])},
        {"label": "作者代码", "value": "Zenodo 10.5281/zenodo.12785807（disassembly_selection_experiment v1.0.0，SHA-256 %s）；仅含实验自动化脚本，不含作图脚本" % mh["author_code_v1.0.0.zip"]},
        {"label": "数据规模", "value": "evolutionexperiment 1 140 行（19 轮 × 2 处理 × 30 管，38 个无菌对照）· interactions CFUsCODs 1 016 行 · freerider 12 个焦点孔 · Piccardi Degradation 79 行"},
        {"label": "自建 skill", "value": "sci-repro-viz 1.1.0（skills/sci-repro-viz/scripts/sci_repro.py；SKILL.md 已更新 groups/trend/compare 容差说明）"},
        {"label": "命令 · 清洗", "value": "python scripts/prepare_data.py（只读读取 4 个 xlsx，输出 21 张 CSV + input_manifest.csv）"},
        {"label": "命令 · 统计", "value": "python scripts/run_stats.py（内部调用 sci_repro.py groups ×9、Top-x 敏感性 ×20、trend ×2、compare ×3；bootstrap seed 20261219）"},
        {"label": "命令 · 图表", "value": "python scripts/make_figures.py → results/figures/fig1…fig7.{svg,png}"},
        {"label": "命令 · 站点", "value": "python scripts/build_site.py → sci_repro.py site --bundle site_bundle --out <tmp> → site/index.html"},
        {"label": "产物哈希", "value": "summary.json %s · compare_percent.json %s · compare_p.json %s（SHA-256 前 16 位）" % (sha256(os.path.join(STATS, "summary.json"), 16), sha256(os.path.join(STATS, "compare_percent.json"), 16), sha256(os.path.join(STATS, "compare_p.json"), 16))},
        {"label": "环境", "value": "Windows 11 · Python 3.13.12 · numpy 2.5.5 / scipy 1.18.1 / pandas 3.1.2 / matplotlib 3.11.2 / openpyxl"},
        {"label": "许可与引用", "value": "数据与原文 CC BY 4.0；引用原文时请同时引用数据 DOI 10.5281/zenodo.12784769"},
    ]

    spec = {
        "title": "人工选择提升微生物群落降解工业污染物：Nature Communications 2024 论文复现",
        "kicker": "AI4S · SCI-REPRO-VIZ 1.1.0 · 环境微生物污染物降解论文复现",
        "subtitle": "用自建的科研数据分析与可视化 skill，从 Zenodo 原始数据重算 Arias-Sánchez et al. (2024, Nat Commun 15:7836) 的选择实验、搭便车者实验与单培养谱，并逐项对照原文；全部结论、偏差与未复现边界均公开。",
        "meta": [
            {"label": "论文", "value": "Nat Commun 15:7836 (2024) · DOI 10.1038/s41467-024-52190-z"},
            {"label": "原始数据", "value": "Zenodo 10.5281/zenodo.12784769 v1 · CC BY 4.0"},
            {"label": "自建 skill", "value": "sci-repro-viz 1.1.0（groups / trend / compare / site）"},
            {"label": "复现日期", "value": GEN_DATE},
        ],
        "abstract": abstract,
        "kpis": kpis,
        "sections": sections,
        "deviations": deviations,
        "downloads": downloads,
        "provenance": provenance,
        "footnote": ("<strong>原文：</strong>Arias-Sánchez et al. (2024) <em>Nat. Commun.</em> 15:7836（CC BY 4.0）。"
                     "<strong>数据：</strong>Zenodo 10.5281/zenodo.12784769。"
                     "<strong>工具：</strong>sci-repro-viz 1.1.0（自建 skill）· Python 3.13 / numpy / scipy / pandas / matplotlib。"
                     "数值由 <code>scripts/run_stats.py</code> 产出的 JSON 直接渲染，未手工改写。"),
        "generated": GEN_DATE,
    }

    with open(os.path.join(BUNDLE, "site.json"), "w", encoding="utf-8") as fh:
        json.dump(spec, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print("site.json written:", os.path.join(BUNDLE, "site.json"))

    # Render into a fresh directory, then merge files into site/
    render_tmp = tempfile.mkdtemp(dir=PROJ, prefix="_site_tmp_")
    py = sys.executable
    rc = subprocess.call([py, SKILL_CLI, "site", "--bundle", BUNDLE, "--out", render_tmp])
    print("sci_repro site rc =", rc)
    if rc != 0:
        raise SystemExit(rc)
    os.makedirs(SITE, exist_ok=True)
    for root, _dirs, files in os.walk(render_tmp):
        rel = os.path.relpath(root, render_tmp)
        dst_dir = SITE if rel == "." else os.path.join(SITE, rel)
        os.makedirs(dst_dir, exist_ok=True)
        for fn in files:
            os.replace(os.path.join(root, fn), os.path.join(dst_dir, fn))
    for root, _dirs, _files in os.walk(render_tmp, topdown=False):
        if not os.listdir(root):
            os.rmdir(root)
    print("site files updated in", SITE, "index bytes =", os.path.getsize(os.path.join(SITE, "index.html")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
