"""Run the sci-repro-viz CLI over the MWF disassembly-selection tidy tables.

Every inferential number on the report site is produced here through the
skill's own command line entry point (groups / trend / compare), and stored as
JSON under results/stats/.
"""
import csv
import importlib.util
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJ = ROOT
TAB = os.path.join(PROJ, "results", "tables")
STATS = os.path.join(PROJ, "results", "stats")
CFG = os.path.join(PROJ, "config")
SKILL = os.path.join(ROOT, "skills", "sci-repro-viz", "scripts", "sci_repro.py")
SEED = 20261219


def load_skill():
    spec = importlib.util.spec_from_file_location("sci_repro", SKILL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(mod, argv):
    try:
        rc = mod.main(argv)
    except SystemExit as exc:
        raise SystemExit("sci_repro failed: %s (argv=%s)" % (exc, " ".join(argv)))
    if rc not in (0, None):
        raise SystemExit("sci_repro returned %s (argv=%s)" % (rc, " ".join(argv)))


def rcsv(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def wcsv(path, rows, fields):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def rjson(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def wjson(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def main():
    os.makedirs(STATS, exist_ok=True)
    mod = load_skill()
    summary = {"seed": SEED, "skill_version": mod.VERSION}

    # ------------------------------------------------------------------ groups
    def groups(name, csv_name, a, b, boot=5000):
        out = os.path.join(STATS, name + ".json")
        run(mod, ["groups", "--input", os.path.join(TAB, csv_name), "--group-col", "group",
                  "--value-col", "value", "--a-label", a, "--b-label", b,
                  "--boot", str(boot), "--seed", str(SEED), "--out", out])
        return rjson(out)

    g_si = groups("groups_r18sel_vs_r0sel", "c_r0sel_vs_r18sel.csv", "round18_selection", "round0_selection")
    g_sr = groups("groups_r18sel_vs_r18rand", "c_r18sel_vs_r18rand.csv", "round18_selection", "round18_random")
    g_ri = groups("groups_r18rand_vs_r0sel", "c_r0sel_vs_r18rand.csv", "round18_random", "round0_selection")
    g_ext = groups("groups_extinctions_per_round", "c_ext_events_per_round.csv", "Selection", "Random")
    g_cont = groups("groups_contaminations_per_round", "c_cont_events_per_round.csv", "Selection", "Random")
    g_fa = groups("groups_freerider_removeAc", "c_freerider_removeAc.csv", "Ct+Af+Ea", "Ct+Af+Ac+Ea")
    g_fc = groups("groups_freerider_dropCt", "c_freerider_dropCt.csv", "Af+Ac+Ea", "Ct+Af+Ac+Ea")
    g_bp = groups("groups_best_vs_piccardi", "c_best_vs_piccardi.csv", "best_community", "piccardi2019")
    g_w = groups("groups_week18_vs_week0", "c_week18_vs_week0.csv", "week18", "week0")

    # ------------------------------------------------------------------ trends
    trend = {}
    for label, val in (("selection", "Selection"), ("random", "Random")):
        out = os.path.join(STATS, "trend_top5_%s.json" % label)
        run(mod, ["trend", "--input", os.path.join(TAB, "top5_rounds.csv"), "--x-col", "round",
                  "--y-col", "mean", "--group-col", "treatment", "--group-value", val,
                  "--boot", "5000", "--seed", str(SEED), "--out", out])
        trend[label] = rjson(out)

    # --------------------------------------------------- top-x sensitivity loop
    sens_rows = []
    for x in range(1, 11):
        si = groups("sens_tmp", os.path.join("sensitivity", "x%02d_sel_vs_initial.csv" % x),
                    "round18_selection", "round0_selection", boot=2000)
        sr = groups("sens_tmp", os.path.join("sensitivity", "x%02d_sel_vs_random.csv" % x),
                    "round18_selection", "round18_random", boot=2000)
        sens_rows.append({
            "x": x,
            "initial_mean": si["b"]["mean"], "sel_mean": si["a"]["mean"], "rand_mean": sr["b"]["mean"],
            "diff_sel_initial": si["diff_mean_a_minus_b"], "ci_lo_si": si["bootstrap"]["diff_mean_ci95"][0],
            "ci_hi_si": si["bootstrap"]["diff_mean_ci95"][1], "p_welch_si": si["tests"]["welch_t"]["p"],
            "p_mwu_si": si["tests"]["mann_whitney"]["p_asymptotic"], "g_si": si["effect_size"]["hedges_g"],
            "diff_sel_random": sr["diff_mean_a_minus_b"], "ci_lo_sr": sr["bootstrap"]["diff_mean_ci95"][0],
            "ci_hi_sr": sr["bootstrap"]["diff_mean_ci95"][1], "p_welch_sr": sr["tests"]["welch_t"]["p"],
            "p_mwu_sr": sr["tests"]["mann_whitney"]["p_asymptotic"], "g_sr": sr["effect_size"]["hedges_g"],
        })
    wcsv(os.path.join(TAB, "sensitivity_topx.csv"), sens_rows, list(sens_rows[0].keys()))
    tmp = os.path.join(STATS, "sens_tmp.json")
    if os.path.exists(tmp):
        os.remove(tmp)

    # ------------------------------------------------------ observed tables
    ev = rcsv(os.path.join(TAB, "events_per_round.csv"))
    ext_sel = sum(int(r["Selection_ext_events"]) for r in ev)
    ext_rnd = sum(int(r["Random_ext_events"]) for r in ev)
    cont_sel = sum(int(r["Selection_cont_events"]) for r in ev)
    cont_rnd = sum(int(r["Random_cont_events"]) for r in ev)

    mono = rcsv(os.path.join(TAB, "mono_degradation.csv"))
    mono_anc = {r["species"]: float(r["mean"]) for r in mono if r["treatment"] == "Ancestral"}

    pct_rows = [
        {"metric": "top5_r0_mean", "observed": g_si["b"]["mean"]},
        {"metric": "top5_r0_sd", "observed": g_si["b"]["sd"]},
        {"metric": "top5_r18_sel_mean", "observed": g_si["a"]["mean"]},
        {"metric": "top5_r18_sel_sd", "observed": g_si["a"]["sd"]},
        {"metric": "top5_r18_rand_mean", "observed": g_ri["a"]["mean"]},
        {"metric": "top5_r18_rand_sd", "observed": g_ri["a"]["sd"]},
        {"metric": "freerider_quad_mean", "observed": g_fa["b"]["mean"]},
        {"metric": "freerider_quad_sd", "observed": g_fa["b"]["sd"]},
        {"metric": "freerider_dropAc_mean", "observed": g_fa["a"]["mean"]},
        {"metric": "freerider_dropAc_sd", "observed": g_fa["a"]["sd"]},
        {"metric": "freerider_dropCt_mean", "observed": g_fc["a"]["mean"]},
        {"metric": "freerider_dropCt_sd", "observed": g_fc["a"]["sd"]},
        {"metric": "mono_Pf", "observed": mono_anc["Pf"]},
        {"metric": "mono_Ct", "observed": mono_anc["Ct"]},
        {"metric": "mono_At1", "observed": mono_anc["At1"]},
        {"metric": "mono_Af", "observed": mono_anc["Af"]},
        {"metric": "mono_Ea", "observed": mono_anc["Ea"]},
        {"metric": "mono_At2", "observed": mono_anc["At2"]},
        {"metric": "best_community_mean", "observed": g_bp["a"]["mean"]},
        {"metric": "piccardi2019_mean", "observed": g_bp["b"]["mean"]},
        {"metric": "improvement_pct", "observed": round((g_bp["a"]["mean"] / g_bp["b"]["mean"] - 1.0) * 100.0, 4)},
    ]
    cnt_rows = [
        {"metric": "extinctions_total_selection", "observed": ext_sel},
        {"metric": "extinctions_total_random", "observed": ext_rnd},
        {"metric": "contaminations_total_selection", "observed": cont_sel},
        {"metric": "contaminations_total_random", "observed": cont_rnd},
    ]
    p_rows = [
        {"metric": "p_wilcox_r0sel_vs_r18sel", "observed": g_si["tests"]["mann_whitney"]["p_asymptotic"]},
        {"metric": "p_wilcox_r18sel_vs_r18rand", "observed": g_sr["tests"]["mann_whitney"]["p_asymptotic"]},
        {"metric": "p_wilcox_r0sel_vs_r18rand", "observed": g_ri["tests"]["mann_whitney"]["p_asymptotic"]},
        {"metric": "p_ks_extinctions", "observed": g_ext["tests"]["ks_2samp"]["p"]},
        {"metric": "p_ks_contaminations", "observed": g_cont["tests"]["ks_2samp"]["p"]},
        {"metric": "p_freerider_dropAc", "observed": g_fa["tests"]["welch_t"]["p"]},
        {"metric": "p_freerider_dropCt", "observed": g_fc["tests"]["welch_t"]["p"]},
        {"metric": "p_best_vs_piccardi", "observed": g_bp["tests"]["mann_whitney"]["p_asymptotic"]},
    ]
    wcsv(os.path.join(STATS, "observed_percent.csv"), pct_rows, ["metric", "observed"])
    wcsv(os.path.join(STATS, "observed_counts.csv"), cnt_rows, ["metric", "observed"])
    wcsv(os.path.join(STATS, "observed_p.csv"), p_rows, ["metric", "observed"])

    pub = rcsv(os.path.join(CFG, "published_values.csv"))
    by_unit = {"%": "percent", "events": "counts", "p": "p"}
    pub_rows = {"percent": [], "counts": [], "p": []}
    for r in pub:
        pub_rows[by_unit[r["unit"]]].append(r)
    for tag, rows in pub_rows.items():
        wcsv(os.path.join(STATS, "published_%s.csv" % tag), rows,
             ["metric", "value", "unit", "citation", "location", "note"])

    # ------------------------------------------------------------- compares
    def compare(tag, close, partial):
        out = os.path.join(STATS, "compare_%s.json" % tag)
        run(mod, ["compare", "--observed", os.path.join(STATS, "observed_%s.csv" % tag),
                  "--observed-col", "observed",
                  "--published", os.path.join(STATS, "published_%s.csv" % tag),
                  "--published-col", "value", "--key", "metric",
                  "--close", str(close), "--partial", str(partial), "--out", out])
        return rjson(out)

    comp = {
        "percent": compare("percent", 0.5, 2.0),
        "counts": compare("counts", 0, 2),
        "p": compare("p", 0.01, 0.03),
    }

    # ------------------------------------------------------------ summary
    def brief(g):
        return {
            "a_label": g["a_label"], "b_label": g["b_label"],
            "n_a": g["n_a"], "n_b": g["n_b"],
            "a": {"mean": g["a"]["mean"], "sd": g["a"]["sd"], "median": g["a"]["median"],
                  "min": g["a"]["min"], "max": g["a"]["max"]},
            "b": {"mean": g["b"]["mean"], "sd": g["b"]["sd"], "median": g["b"]["median"],
                  "min": g["b"]["min"], "max": g["b"]["max"]},
            "diff": g["diff_mean_a_minus_b"], "ci95": g["bootstrap"]["diff_mean_ci95"],
            "welch_p": g["tests"]["welch_t"]["p"], "welch_t": g["tests"]["welch_t"]["t"],
            "welch_df": g["tests"]["welch_t"]["df"],
            "mwu_u": g["tests"]["mann_whitney"]["U_a"], "mwu_p": g["tests"]["mann_whitney"]["p_asymptotic"],
            "mwu_p_exact": g["tests"]["mann_whitney"]["p_exact"],
            "prob_superiority": g["tests"]["mann_whitney"]["prob_superiority"],
            "ks_D": g["tests"]["ks_2samp"]["D"], "ks_p": g["tests"]["ks_2samp"]["p"],
            "hedges_g": g["effect_size"]["hedges_g"], "g_band": g["effect_size"]["band"],
        }

    rep = rcsv(os.path.join(TAB, "species_representation.csv"))
    summary.update({
        "primary": {
            "sel_vs_initial": brief(g_si),
            "sel_vs_random": brief(g_sr),
            "random_vs_initial": brief(g_ri),
        },
        "sensitivity_topx": sens_rows,
        "trend": {k: {"slope": v["ols"]["slope"], "r2": v["ols"]["r_squared"],
                      "spearman_rho": v["spearman"]["rho"], "spearman_p": v["spearman"]["p"],
                      "slope_ci95": v["bootstrap"]["slope_ci95"],
                      "theil_sen": v["theil_sen"]["slope"]} for k, v in trend.items()},
        "events": {
            "ext_selection": ext_sel, "ext_random": ext_rnd,
            "cont_selection": cont_sel, "cont_random": cont_rnd,
            "ext": brief(g_ext), "cont": brief(g_cont),
        },
        "freerider": {"removeAc": brief(g_fa), "dropCt": brief(g_fc)},
        "piccardi": {"best_vs_piccardi": brief(g_bp), "week18_vs_week0": brief(g_w)},
        "mono_ancestral": mono_anc,
        "species_representation": {
            "expected_count": 18.18, "sd_counts": 12.0, "plated_per_treatment": 50,
            "over_selection": [r["species"] for r in rep if r["treatment"] == "Selection" and r["flag"] == "over"],
            "under_selection": [r["species"] for r in rep if r["treatment"] == "Selection" and r["flag"] == "under"],
            "over_random": [r["species"] for r in rep if r["treatment"] == "Random" and r["flag"] == "over"],
            "under_random": [r["species"] for r in rep if r["treatment"] == "Random" and r["flag"] == "under"],
        },
        "compare": {k: {"summary": v["summary"], "bands": v["bands"], "n": v["n"]} for k, v in comp.items()},
    })
    wjson(os.path.join(STATS, "summary.json"), summary)
    print("\n=== compare summaries ===")
    for k, v in comp.items():
        print(k, v["summary"])

    print("\n=== primary ===")
    for k, v in summary["primary"].items():
        print("%-18s diff %+.3f CI[%.2f, %.2f] welch p %.4f mwu p %.4f g %.2f" % (
            k, v["diff"], v["ci95"][0], v["ci95"][1], v["welch_p"], v["mwu_p"], v["hedges_g"]))
    print("\n=== trends ===")
    for k, v in summary["trend"].items():
        print(k, "slope %.4f CI %s rho %.3f p %.4f" % (v["slope"], v["slope_ci95"], v["spearman_rho"], v["spearman_p"]))
    print("\n=== events ===")
    print("ext", summary["events"]["ext_selection"], summary["events"]["ext_random"],
          "KS p %.4f" % summary["events"]["ext"]["ks_p"], "MWU p %.4f" % summary["events"]["ext"]["mwu_p"])
    print("cont", summary["events"]["cont_selection"], summary["events"]["cont_random"],
          "KS p %.4f" % summary["events"]["cont"]["ks_p"])
    print("\n=== freerider ===")
    for k, v in summary["freerider"].items():
        print(k, "a %.2f b %.2f diff %+.2f CI[%.2f,%.2f] welch p %.5f" % (
            v["a"]["mean"], v["b"]["mean"], v["diff"], v["ci95"][0], v["ci95"][1], v["welch_p"]))
    print("\n=== piccardi ===")
    for k, v in summary["piccardi"].items():
        print(k, "a %.2f b %.2f diff %+.2f mwu p %.5f welch p %.2g" % (
            v["a"]["mean"], v["b"]["mean"], v["diff"], v["mwu_p"], v["welch_p"]))
    print("species rep:", summary["species_representation"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
