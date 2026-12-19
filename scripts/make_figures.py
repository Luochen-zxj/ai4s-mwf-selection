"""Render the report figures for the MWF disassembly-selection reproduction.

Inputs : results/stats/summary.json, results/tables/*.csv
Outputs: results/figures/fig*.svg + .png
"""
import csv
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager as fm
from matplotlib.patches import Patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJ = ROOT
TAB = os.path.join(PROJ, "results", "tables")
STATS = os.path.join(PROJ, "results", "stats")
FIG = os.path.join(PROJ, "results", "figures")
os.makedirs(FIG, exist_ok=True)

for _p in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc"):
    if os.path.exists(_p):
        fm.fontManager.addfont(_p)

INK = "#14251f"; MUTED = "#6d7a72"; GREEN = "#0f5c4a"; GOLD = "#b9832a"; CLAY = "#b4452f"
TEAL = "#4f8a7b"; LINE = "#dcd4c2"; CARD = "#fffdf8"; WASH = "#eef3ef"; PAPER = "#f4f0e6"

plt.rcParams.update({
    "font.family": "Microsoft YaHei",
    "axes.unicode_minus": False,
    "figure.facecolor": CARD, "axes.facecolor": CARD, "savefig.facecolor": CARD,
    "axes.edgecolor": LINE, "axes.labelcolor": INK, "text.color": INK,
    "xtick.color": "#3c4c45", "ytick.color": "#3c4c45", "axes.linewidth": 1.0,
    "font.size": 11, "axes.titlesize": 12.5, "axes.labelsize": 11,
    "legend.fontsize": 9.5, "savefig.dpi": 200,
})


def rcsv(name):
    with open(os.path.join(TAB, name), encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def rjson(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def save(fig, name):
    for ext in ("svg", "png"):
        fig.savefig(os.path.join(FIG, "%s.%s" % (name, ext)), bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)
    print("wrote", name)


def clean(ax, grid_axis="y"):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    if grid_axis:
        ax.grid(axis=grid_axis, color=LINE, lw=0.8, alpha=0.7, zorder=0)
        ax.set_axisbelow(True)


def fig1(summary):
    top5 = rcsv("top5_rounds.csv")
    c_si = rcsv("c_r0sel_vs_r18sel.csv")
    c_sr = rcsv("c_r18sel_vs_r18rand.csv")
    P = summary["primary"]

    fig, axes = plt.subplots(1, 2, figsize=(12.6, 4.9), gridspec_kw={"width_ratios": [1.35, 1.0]})
    ax = axes[0]
    for tr, col, mk, lab in (("Selection", GREEN, "^", "人工选择 Selection"), ("Random", GOLD, "o", "随机对照 Random")):
        rows = sorted([r for r in top5 if r["treatment"] == tr], key=lambda r: int(r["round"]))
        x = np.array([int(r["round"]) for r in rows])
        m = np.array([float(r["mean"]) for r in rows])
        sd = np.array([float(r["sd"]) for r in rows])
        ax.fill_between(x, m - sd, m + sd, color=col, alpha=0.12, lw=0)
        ax.plot(x, m, color=col, lw=2.0, marker=mk, ms=5.2, mfc="white", mew=1.5, label=lab, zorder=3)
        ax.annotate("R18 %.2f" % m[-1], xy=(18, m[-1]),
                    xytext=(-9, 9) if tr == "Selection" else (-9, -17),
                    textcoords="offset points", fontsize=9, color=col, fontweight="bold", ha="right")
    ax.annotate("R0 %.2f" % P["sel_vs_initial"]["b"]["mean"], xy=(0, P["sel_vs_initial"]["b"]["mean"]),
                xytext=(8, -12), textcoords="offset points", fontsize=9, color=GREEN, fontweight="bold")
    ax.set_xlim(-0.6, 18.6)
    ax.set_xticks(range(0, 19, 2))
    ax.set_xlabel("选择轮次（每轮 29 个群落，4 天培养）")
    ax.set_ylabel("每轮 Top-5 群落降解分数（%）")
    ax.set_title("A · Top-5 降解分数随轮次变化（均值 ± SD）", loc="left", fontweight="bold", fontsize=11.5)
    ax.legend(loc="lower right", frameon=False)
    clean(ax)

    ax = axes[1]
    groups = [
        ("初始 R0", "round0_selection", [float(r["value"]) for r in c_si if r["group"] == "round0_selection"], MUTED),
        ("R18\nSelection", "round18_selection", [float(r["value"]) for r in c_si if r["group"] == "round18_selection"], GREEN),
        ("R18\nRandom", "round18_random", [float(r["value"]) for r in c_sr if r["group"] == "round18_random"], GOLD),
    ]
    pub_means = {"初始 R0": 62.28, "R18\nSelection": 73.42, "R18\nRandom": 63.47}
    rng = np.random.default_rng(7)
    for i, (lab, key, vals, col) in enumerate(groups):
        v = np.array(vals)
        jit = rng.uniform(-0.13, 0.13, size=v.size)
        ax.scatter(np.full(v.size, i) + jit, v, s=42, color=col, edgecolor="white", linewidth=0.8, zorder=3)
        m, sd = v.mean(), v.std(ddof=1)
        ax.errorbar(i - 0.22, m, yerr=sd, fmt="D", ms=7, color=INK, ecolor=INK, elinewidth=1.6, capsize=4, zorder=4)
        ax.scatter([i + 0.22], [pub_means[lab]], marker="*", s=120, color=CLAY, zorder=5)
        ax.text(i - 0.24, m + sd + 2.6, "%.2f\n± %.2f" % (m, sd), ha="center", va="bottom", fontsize=8.8, color=INK, linespacing=1.25)
    ax.scatter([], [], marker="*", s=110, color=CLAY, label="原文报告均值")
    ax.errorbar([], [], yerr=[], fmt="D", ms=7, color=INK, label="复算均值 ± SD")
    ax.legend(loc="lower left", frameon=False, fontsize=8.3, ncol=1, handletextpad=0.3)
    ax.set_xticks([0, 1, 2])
    ax.set_xticklabels([g[0] for g in groups], fontsize=9.6)
    ax.set_xlim(-0.55, 2.6)
    ax.set_ylim(50, 97)
    ax.set_ylabel("Top-5 群落降解分数（%）")
    ax.set_title("B · 三组 Top-5 分布与复算对比", loc="left", fontweight="bold", fontsize=11.5)
    p1 = P["sel_vs_initial"]["mwu_p"]; p2 = P["sel_vs_random"]["mwu_p"]; p3 = P["random_vs_initial"]["mwu_p"]
    ax.text(0.5, 0.985, "MWU p：初始 vs R18 Sel %.3f · Sel vs Rand %.3f · Rand vs 初始 %.3f" % (p1, p2, p3),
            transform=ax.transAxes, ha="center", va="top", fontsize=8.2, color=MUTED)
    clean(ax)
    fig.tight_layout(w_pad=2.2)
    save(fig, "fig1_selection_response")


def fig2(summary):
    ev = rcsv("events_per_round.csv")
    rnd = np.array([int(r["round"]) for r in ev])
    es = np.array([int(r["Selection_ext_events"]) for r in ev])
    er = np.array([int(r["Random_ext_events"]) for r in ev])
    cs = np.array([int(r["Selection_cont_events"]) for r in ev])
    cr = np.array([int(r["Random_cont_events"]) for r in ev])
    E = summary["events"]

    fig, axes = plt.subplots(1, 3, figsize=(14.2, 4.3), gridspec_kw={"width_ratios": [1.15, 1.0, 1.05]})
    w = 0.38
    ax = axes[0]
    ax.bar(rnd - w / 2, es, width=w, color=GREEN, label="Selection", zorder=3)
    ax.bar(rnd + w / 2, er, width=w, color=GOLD, label="Random", zorder=3)
    ax.set_xticks(range(0, 19, 3))
    ax.set_xlabel("轮次")
    ax.set_ylabel("每轮灭绝事件数")
    ax.set_title("A · 每轮灭绝事件", loc="left", fontweight="bold", fontsize=11.2)
    ax.text(0.03, 0.96, "合计 Sel %d · Rand %d\nKS p = %.4f（原文 0.013）" % (E["ext_selection"], E["ext_random"], E["ext"]["ks_p"]),
            transform=ax.transAxes, va="top", fontsize=8.6, color=INK, linespacing=1.4,
            bbox=dict(boxstyle="round,pad=0.35", fc=PAPER, ec=LINE, lw=0.8))
    ax.legend(loc="upper right", frameon=False, fontsize=8.6)
    clean(ax)

    ax = axes[1]
    ax.plot(rnd, np.cumsum(es), color=GREEN, lw=2.2, marker="^", ms=4.5, mfc="white", mew=1.3, label="Selection")
    ax.plot(rnd, np.cumsum(er), color=GOLD, lw=2.2, marker="o", ms=4.5, mfc="white", mew=1.3, label="Random")
    ax.annotate("%d" % es.sum(), xy=(18, es.sum()), xytext=(-4, -14), textcoords="offset points", color=GREEN, fontweight="bold", fontsize=10, ha="right")
    ax.annotate("%d" % er.sum(), xy=(18, er.sum()), xytext=(-4, 6), textcoords="offset points", color=GOLD, fontweight="bold", fontsize=10, ha="right")
    ax.set_xlabel("轮次")
    ax.set_ylabel("累计灭绝事件数")
    ax.set_title("B · 累计灭绝事件", loc="left", fontweight="bold", fontsize=11.2)
    ax.legend(loc="upper left", frameon=False, fontsize=8.8)
    ax.set_ylim(0, 62)
    clean(ax)

    ax = axes[2]
    ax.bar(rnd - w / 2, cs, width=w, color=TEAL, label="Selection", zorder=3)
    ax.bar(rnd + w / 2, cr, width=w, color="#c9a35c", label="Random", zorder=3)
    ax.set_xticks(range(0, 19, 3))
    ax.set_xlabel("轮次")
    ax.set_ylabel("每轮污染事件数")
    ax.set_title("C · 阴性对照：污染事件", loc="left", fontweight="bold", fontsize=11.2)
    ax.text(0.03, 0.96, "合计 Sel %d · Rand %d\nKS p = %.3f（原文 0.8）\n→ 两组无显著差异" % (E["cont_selection"], E["cont_random"], E["cont"]["ks_p"]),
            transform=ax.transAxes, va="top", fontsize=8.6, color=INK, linespacing=1.4,
            bbox=dict(boxstyle="round,pad=0.35", fc=PAPER, ec=LINE, lw=0.8))
    ax.legend(loc="upper right", frameon=False, fontsize=8.6)
    clean(ax)
    fig.tight_layout(w_pad=2.0)
    save(fig, "fig2_extinctions_contaminations")


def fig3():
    rep = rcsv("species_representation.csv")
    order = [r["species"] for r in sorted([r for r in rep if r["treatment"] == "Selection"], key=lambda r: -int(r["present_count"]))]
    # add species only in random ordering
    for r in rep:
        if r["species"] not in order:
            order.append(r["species"])
    exp = 18.18
    sd = 12.0
    fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.7), sharey=True)
    for ax, tr, title in ((axes[0], "Selection", "A · 人工选择（最后 5 轮，50 个被平板群落）"),
                          (axes[1], "Random", "B · 随机对照（最后 5 轮，50 个被平板群落）")):
        rows = {r["species"]: r for r in rep if r["treatment"] == tr}
        y = np.arange(len(order))[::-1]
        vals = [int(rows[s]["present_count"]) for s in order]
        cols = []
        for s in order:
            flag = rows[s]["flag"]
            cols.append(GREEN if flag == "over" else (CLAY if flag == "under" else TEAL))
        ax.axvspan(exp - sd, exp + sd, color=WASH, zorder=0)
        ax.axvline(exp, color=MUTED, ls="--", lw=1.2, zorder=2)
        ax.barh(y, vals, color=cols, height=0.68, zorder=3)
        for yi, v, s in zip(y, vals, order):
            ax.text(v + 0.8, yi, "%d（%s）" % (v, rows[s]["flag"]), va="center", fontsize=8.6, color=INK)
        ax.set_yticks(y)
        ax.set_yticklabels(order, fontsize=10)
        ax.set_xlim(0, 58)
        ax.set_ylim(-0.7, 12.2)
        ax.set_xlabel("最后 5 轮被检出该物种的群落数（满分 50）")
        ax.set_title(title, loc="left", fontweight="bold", fontsize=11.0)
        clean(ax, "x")
    axes[0].text(52.0, 11.7, "期望 18.18（50×4/11）\n阴影 = ±1 SD（实测 SD 12.0）", fontsize=8.4, color=MUTED, va="top", ha="right", linespacing=1.35)
    handles = [Patch(color=GREEN, label="过代表（> 期望+1SD）"), Patch(color=TEAL, label="在 ±1SD 内"), Patch(color=CLAY, label="低代表（< 期望−1SD）")]
    axes[1].legend(handles=handles, loc="lower right", frameon=False, fontsize=8.5)
    fig.tight_layout(w_pad=2.0)
    save(fig, "fig3_species_representation")


def fig4(summary):
    fr = rcsv("freerider.csv")
    P = summary["freerider"]
    cultures = [
        ("Ct+Af+Ac+Ea", "四物种群落\nCt+Af+Ac+Ea", INK),
        ("Ct+Af+Ea", "去除 Ac\nCt+Af+Ea", GREEN),
        ("Af+Ac+Ea", "去除 Ct\nAf+Ac+Ea", CLAY),
    ]
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    rng = np.random.default_rng(11)
    for i, (key, lab, col) in enumerate(cultures):
        v = np.array([float(r["degradation"]) for r in fr if r["culture"] == key])
        jit = rng.uniform(-0.11, 0.11, size=v.size)
        ax.scatter(np.full(v.size, i) + jit, v, s=55, color=col, edgecolor="white", linewidth=0.9, zorder=3)
        m, sd = v.mean(), v.std(ddof=1)
        ax.errorbar(i, m, yerr=sd, fmt="_", ms=34, color=INK, elinewidth=1.8, capsize=5, zorder=4)
        ax.text(i, m + sd + 1.8, "%.1f ± %.1f" % (m, sd), ha="center", va="bottom", fontsize=9.6, fontweight="bold", color=INK)
    ax.set_xticks(range(3))
    ax.set_xticklabels([c[1] for c in cultures], fontsize=10)
    ax.set_ylim(0, 68)
    ax.set_xlim(-0.55, 2.55)
    ax.set_ylabel("降解分数（%）")
    ax.set_title("搭便车者实验：去除 Ac 后降解升高，去除 Ct 后降解崩溃", loc="left", fontweight="bold", fontsize=11.5)
    ax.axhline(0, color=LINE, lw=1.0)
    pa, pc = P["removeAc"]["welch_p"], P["dropCt"]["welch_p"]
    ax.annotate("Welch p = %.4f\nΔ = %+.1f pp" % (pa, P["removeAc"]["diff"]), xy=(0.62, 65), ha="left", va="top", fontsize=9.0, color=GREEN, fontweight="bold", linespacing=1.35)
    ax.annotate("Welch p = %.4f\nΔ = %+.1f pp" % (pc, P["dropCt"]["diff"]), xy=(1.68, 27), ha="left", va="top", fontsize=9.0, color=CLAY, fontweight="bold", linespacing=1.35)
    clean(ax)
    fig.tight_layout()
    save(fig, "fig4_freerider")


def fig5(summary):
    mono = rcsv("mono_degradation.csv")
    anc = sorted([r for r in mono if r["treatment"] == "Ancestral"], key=lambda r: float(r["mean"]))
    fig, ax = plt.subplots(figsize=(9.6, 5.2))
    y = np.arange(len(anc))
    vals = np.array([float(r["mean"]) for r in anc])
    sds = np.array([float(r["sd"]) if r["sd"] else 0.0 for r in anc])
    top3 = set(r["species"] for r in sorted(anc, key=lambda r: -float(r["mean"]))[:3])
    cols = [GREEN if r["species"] in top3 else TEAL for r in anc]
    ax.barh(y, vals, xerr=sds, color=cols, height=0.66, error_kw=dict(ecolor=INK, lw=1.3, capsize=3.5), zorder=3)
    for yi, r, v in zip(y, anc, vals):
        ax.text(v + (float(r["sd"]) if r["sd"] else 0) + 1.6, yi, "%.1f ± %s（n=%s）" % (v, ("%.1f" % float(r["sd"])) if r["sd"] else "–", r["n"]),
                va="center", fontsize=8.8, color=INK)
    ax.set_yticks(y)
    ax.set_yticklabels(["%s · %s" % (r["species"], r["species_full"]) for r in anc], fontsize=9.2)
    ax.set_xlim(0, 92)
    ax.set_xlabel("祖先株单培养第 3 天降解分数（%，均值 ± SD，每行 n=4–12 个技术重复）")
    ax.set_title("11 个物种的单培养降解谱：Pf、Ct、At1 最强，Af、Ea、At2 最弱", loc="left", fontweight="bold", fontsize=11.5)
    for r in anc:
        if r["species"] in ("Pf", "Ct", "At1"):
            pass
    clean(ax, "x")
    fig.tight_layout()
    save(fig, "fig5_mono_degradation")


def fig6():
    j = rjson(os.path.join(STATS, "compare_percent.json"))
    rows = [r for r in j["rows"] if r["delta"] is not None]
    rows.sort(key=lambda r: r["delta"])
    label = {
        "top5_r0_mean": "Top-5 R0 均值", "top5_r0_sd": "Top-5 R0 SD",
        "top5_r18_sel_mean": "Top-5 R18 Sel 均值", "top5_r18_sel_sd": "Top-5 R18 Sel SD",
        "top5_r18_rand_mean": "Top-5 R18 Rand 均值", "top5_r18_rand_sd": "Top-5 R18 Rand SD",
        "freerider_quad_mean": "四物种群落 均值", "freerider_quad_sd": "四物种群落 SD",
        "freerider_dropAc_mean": "去除 Ac 均值", "freerider_dropAc_sd": "去除 Ac SD",
        "freerider_dropCt_mean": "去除 Ct 均值", "freerider_dropCt_sd": "去除 Ct SD",
        "mono_Pf": "Pf 单培养", "mono_Ct": "Ct 单培养", "mono_At1": "At1 单培养",
        "mono_Af": "Af 单培养", "mono_Ea": "Ea 单培养", "mono_At2": "At2 单培养",
        "best_community_mean": "最佳群落 75.1%", "piccardi2019_mean": "Piccardi 2019 群落",
        "improvement_pct": "相对前人提升（%）",
    }
    y = np.arange(len(rows))
    d = np.array([float(r["delta"]) for r in rows])
    bandcol = {"close": GREEN, "partial": GOLD, "discordant": CLAY}
    cols = [bandcol[r["agreement"]] for r in rows]
    fig, ax = plt.subplots(figsize=(10.2, 6.4))
    ax.axvspan(-0.5, 0.5, color="#e7f1ea", zorder=0)
    ax.axvspan(0.5, 2.0, color="#f8f0dd", zorder=0)
    ax.axvspan(-2.0, -0.5, color="#f8f0dd", zorder=0)
    ax.axvline(0, color=INK, lw=1.1, zorder=2)
    for yi, di, c in zip(y, d, cols):
        ax.plot([0, di], [yi, yi], color=c, lw=1.4, alpha=0.55, zorder=2)
    ax.scatter(d, y, s=58, color=cols, edgecolor="white", linewidth=0.8, zorder=4)
    ax.set_yticks(y)
    ax.set_yticklabels([label.get(r["key"], r["key"]) for r in rows], fontsize=8.8)
    ax.set_xlim(-1.3, 3.4)
    ax.set_xlabel("复算值 − 原文报告值（百分点；正 = 复算更高）")
    ax.set_title("与原文发表值逐项对比：21 个百分尺度指标中 18 close · 2 partial · 1 discordant", loc="left", fontweight="bold", fontsize=11.0)
    ax.text(0.42, len(rows) - 0.3, "close\n|Δ|≤0.5", ha="right", va="top", fontsize=8, color=GREEN, fontweight="bold")
    ax.text(0.9, len(rows) - 0.3, "partial\n≤2", ha="left", va="top", fontsize=8, color=GOLD, fontweight="bold")
    for yi, di, r in zip(y, d, rows):
        if r["agreement"] != "close":
            ax.text(di + (0.07 if di >= 0 else -0.07), yi, "%+.2f %s" % (di, r["agreement"]), va="center",
                    ha="left" if di >= 0 else "right", fontsize=8.2, color=bandcol[r["agreement"]], fontweight="bold")
    clean(ax, "x")
    fig.tight_layout()
    save(fig, "fig6_published_vs_reproduced")


def fig7(summary):
    rows = summary["sensitivity_topx"]
    x = np.array([int(r["x"]) for r in rows])
    si = np.array([float(r["diff_sel_initial"]) for r in rows])
    sr = np.array([float(r["diff_sel_random"]) for r in rows])
    ci_i = np.array([[float(r["ci_lo_si"]), float(r["ci_hi_si"])] for r in rows]).T
    ci_r = np.array([[float(r["ci_lo_sr"]), float(r["ci_hi_sr"])] for r in rows]).T
    p_i = [r["p_mwu_si"] for r in rows]
    p_r = [r["p_mwu_sr"] for r in rows]

    fig, ax = plt.subplots(figsize=(9.6, 4.8))
    ax.axhline(0, color=INK, lw=1.0)
    err_i = np.vstack([si - ci_i[0], ci_i[1] - si])
    err_r = np.vstack([sr - ci_r[0], ci_r[1] - sr])
    ax.errorbar(x - 0.06, si, yerr=err_i, fmt="^-", color=GREEN, ms=7, lw=1.6, capsize=3.5, label="R18 Selection − R0 初始 top-x", zorder=3)
    ax.errorbar(x + 0.06, sr, yerr=err_r, fmt="o--", color=GOLD, ms=7, lw=1.6, capsize=3.5, label="R18 Selection − R18 Random top-x", zorder=3)
    for xi, a, b, pa, pb in zip(x, si, sr, p_i, p_r):
        if pa is not None and float(pa) < 0.05:
            ax.text(xi - 0.12, 16.95, "*", ha="center", color=GREEN, fontsize=13, fontweight="bold")
        if pb is not None and float(pb) < 0.05:
            ax.text(xi + 0.12, 17.55, "†", ha="center", color=GOLD, fontsize=12, fontweight="bold")
    ax.axvline(5, color=MUTED, ls=":", lw=1.1)
    ax.text(4.90, 18.55, "主分析 x = 5", fontsize=8.8, color=MUTED, ha="right", va="top")
    ax.set_xticks(range(1, 11))
    ax.set_xlabel("每轮纳入的 Top-x 群落数")
    ax.set_ylabel("Top-x 平均降解分数差（百分点）")
    ax.set_ylim(5.2, 18.9)
    ax.set_title("Top-x 敏感性：选择组相对初始组的提升在各 x 下均为正；对随机组的优势在 x=4 时 p<0.05", loc="left", fontweight="bold", fontsize=10.2)
    ax.legend(loc="lower right", frameon=False, fontsize=8.6)
    ax.text(0.01, 0.02, "* 相对初始组 MWU p<0.05   † 相对随机组 p<0.05（x=1 无法检验）；误差线 = bootstrap 95% CI",
            transform=ax.transAxes, ha="left", va="bottom", fontsize=8.0, color=MUTED)
    clean(ax)
    fig.tight_layout()
    save(fig, "fig7_topx_sensitivity")


def main():
    summary = rjson(os.path.join(STATS, "summary.json"))
    fig1(summary)
    fig2(summary)
    fig3()
    fig4(summary)
    fig5(summary)
    fig6()
    fig7(summary)


if __name__ == "__main__":
    main()
