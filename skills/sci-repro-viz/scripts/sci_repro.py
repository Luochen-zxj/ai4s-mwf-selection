#!/usr/bin/env python3
"""sci-repro-viz: reproducible scientific data analysis, benchmark comparison and
static report-site generation.

Subcommands
-----------
zprime   Cohen's Z'-factor with bootstrap CI and QC statistics for two control groups
dose     Dose-response summary, lowest effective dose, optional 4PL fit
groups   Two-group contrast: Welch/Student t, Mann-Whitney U, KS, bootstrap CI, Hedges g
trend    Monotonic trend and slope over an ordered variable (Spearman, OLS, Theil-Sen)
compare  Join observed vs published values and label agreement
site     Render a self-contained static report site from a bundle directory

All calculations read CSV inputs without modifying them and hash every input.
"""
from __future__ import annotations

import argparse
import csv
import datetime as _dt
import hashlib
import html
import json
import math
import os
import shutil
import sys
from statistics import median

import numpy as np

try:  # optional, only used for p-values / curve fitting
    from scipy import optimize as _opt
    from scipy import stats as _stats

    HAVE_SCIPY = True
except Exception:  # pragma: no cover - degraded mode
    HAVE_SCIPY = False

VERSION = "1.1.0"


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def now_iso() -> str:
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def read_csv(path: str) -> list[dict]:
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def fnum(value):
    if value is None:
        return None
    s = str(value).strip()
    if s == "" or s.lower() in {"na", "nan", "null", "none"}:
        return None
    try:
        v = float(s)
    except ValueError:
        return None
    if math.isnan(v) or math.isinf(v):
        return None
    return v


def r(value, digits=4):
    if value is None:
        return None
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    return round(float(value), digits)


def write_json(path: str, obj) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def summarise(values: list[float]) -> dict:
    a = np.asarray(values, dtype=float)
    n = int(a.size)
    if n == 0:
        return {"n": 0, "mean": None, "sd": None, "sd_pop": None, "median": None, "min": None, "max": None}
    sd = float(a.std(ddof=1)) if n > 1 else None
    return {
        "n": n,
        "mean": r(float(a.mean()), 6),
        "sd": r(sd, 6),
        "sd_pop": r(float(a.std(ddof=0)), 6),
        "median": r(float(np.median(a)), 6),
        "min": r(float(a.min()), 6),
        "max": r(float(a.max()), 6),
    }


def zprime_value(pos: np.ndarray, neg: np.ndarray, ddof: int = 1):
    if pos.size < 2 or neg.size < 2:
        return None
    sd_p = float(pos.std(ddof=ddof))
    sd_n = float(neg.std(ddof=ddof))
    denom = abs(float(pos.mean()) - float(neg.mean()))
    if denom == 0:
        return None
    return 1.0 - 3.0 * (sd_p + sd_n) / denom


def zband(z):
    if z is None:
        return "undefined"
    if z >= 0.5:
        return "excellent"
    if z >= 0.0:
        return "marginal"
    return "failed"


# --------------------------------------------------------------------------- #
# zprime
# --------------------------------------------------------------------------- #
def cmd_zprime(args) -> int:
    rows = read_csv(args.input)
    if not rows:
        raise SystemExit("input has no rows")
    if args.group_col:
        rows = [x for x in rows if str(x.get(args.group_col, "")).strip() == args.group_value]

    missing_cols = [c for c in (args.well_col, args.value_col, args.role_col) if c not in rows[0]]
    if missing_cols:
        raise SystemExit("missing columns: %s" % ", ".join(missing_cols))

    by_role: dict[str, list[dict]] = {}
    non_numeric = 0
    for row in rows:
        role = str(row.get(args.role_col, "")).strip()
        v = fnum(row.get(args.value_col))
        if v is None:
            non_numeric += 1
            continue
        by_role.setdefault(role, []).append({"well": str(row.get(args.well_col, "")).strip(), "value": v})

    neg_rows = by_role.get(args.neg_label, [])
    pos_rows = by_role.get(args.pos_label, [])
    neg = np.array([x["value"] for x in neg_rows], dtype=float)
    pos = np.array([x["value"] for x in pos_rows], dtype=float)

    neg_sum = summarise(neg.tolist())
    pos_sum = summarise(pos.tolist())
    z = zprime_value(pos, neg, 1)
    z_pop = zprime_value(pos, neg, 0)

    boot_lo = boot_hi = None
    n_boot_ok = 0
    if z is not None and args.boot > 0:
        rng = np.random.default_rng(args.seed)
        vals = []
        for _ in range(args.boot):
            bp = pos[rng.integers(0, pos.size, pos.size)]
            bn = neg[rng.integers(0, neg.size, neg.size)]
            bz = zprime_value(bp, bn, 1)
            if bz is not None:
                vals.append(bz)
        if vals:
            arr = np.asarray(vals, dtype=float)
            n_boot_ok = int(arr.size)
            boot_lo, boot_hi = [r(float(x), 4) for x in np.percentile(arr, [2.5, 97.5])]

    welch_p = mw_p = None
    auc = None
    if z is not None and HAVE_SCIPY and pos.size >= 2 and neg.size >= 2:
        try:
            welch_p = r(float(_stats.ttest_ind(pos, neg, equal_var=False).pvalue), 6)
            mw = _stats.mannwhitneyu(pos, neg, alternative="two-sided")
            mw_p = r(float(mw.pvalue), 6)
            auc = r(float(mw.statistic) / (pos.size * neg.size), 6)
        except Exception:
            pass

    signal = abs(pos_sum["mean"] - neg_sum["mean"]) if z is not None else None
    noise = 3.0 * ((pos_sum["sd"] or 0.0) + (neg_sum["sd"] or 0.0)) if z is not None else None

    result = {
        "command": "zprime",
        "skill_version": VERSION,
        "generated_at": now_iso(),
        "input": os.path.abspath(args.input),
        "input_sha256": sha256_file(args.input),
        "value_col": args.value_col,
        "role_col": args.role_col,
        "well_col": args.well_col,
        "group": {"column": args.group_col, "value": args.group_value} if args.group_col else None,
        "n_rows_used": int(len(neg_rows) + len(pos_rows)),
        "n_non_numeric_or_missing": int(non_numeric),
        "negative_label": args.neg_label,
        "positive_label": args.pos_label,
        "negative": neg_sum,
        "positive": pos_sum,
        "signal_window": r(signal, 6),
        "noise_3sd": r(noise, 6),
        "z_prime": r(z, 4),
        "z_prime_sd_ddof1": r(z, 4),
        "z_prime_sd_population": r(z_pop, 4),
        "z_prime_ci95": [boot_lo, boot_hi],
        "bootstrap": {"replicates": args.boot, "successful": n_boot_ok, "seed": args.seed,
                      "method": "percentile, resample wells within each control group"},
        "quality_band": zband(z),
        "welch_t_p": welch_p,
        "mannwhitney_p": mw_p,
        "roc_auc": auc,
        "formula": "Z' = 1 - 3*(SD_pos + SD_neg)/|mean_pos - mean_neg|; sample SD (ddof=1)",
        "rows": {"negative": neg_rows, "positive": pos_rows},
        "warnings": [],
    }
    if not HAVE_SCIPY:
        result["warnings"].append("scipy not available: p-values and AUC omitted")
    if z is None:
        result["warnings"].append("Z' undefined (need >=2 wells per group and non-zero signal)")
    if neg_sum["n"] < 3 or pos_sum["n"] < 3:
        result["warnings"].append("fewer than 3 wells in a control group; Z' CI is unstable")

    write_json(args.out, result)
    print(json.dumps({k: result[k] for k in ("z_prime", "z_prime_ci95", "quality_band",
                                              "signal_window", "noise_3sd")}, ensure_ascii=False))
    return 0


# --------------------------------------------------------------------------- #
# dose
# --------------------------------------------------------------------------- #
def four_pl(log_dose, bottom, top, log_ec50, hill):
    return bottom + (top - bottom) / (1.0 + 10.0 ** ((log_ec50 - log_dose) * hill))


def cmd_dose(args) -> int:
    rows = read_csv(args.input)
    if not rows:
        raise SystemExit("input has no rows")
    missing = [c for c in (args.dose_col, args.value_col, args.role_col) if c not in rows[0]]
    if missing:
        raise SystemExit("missing columns: %s" % ", ".join(missing))

    series = []
    for row in rows:
        role = str(row.get(args.role_col, "")).strip()
        if role != args.dose_label:
            continue
        dose = fnum(row.get(args.dose_col))
        value = fnum(row.get(args.value_col))
        if dose is None or value is None:
            continue
        series.append((dose, value))

    if not series:
        raise SystemExit("no rows matched role label %r" % args.dose_label)

    doses = sorted({d for d, _ in series})
    levels = []
    base = [v for d, v in series if d == 0.0]
    base_mean = float(np.mean(base)) if base else None
    base_sd = float(np.std(base, ddof=1)) if len(base) > 1 else None
    top_mean = None
    top_dose = max(doses)

    for d in doses:
        vals = [v for dd, v in series if dd == d]
        s = summarise(vals)
        if d == top_dose:
            top_mean = s["mean"]
        levels.append({"dose": d, "n": s["n"], "mean": s["mean"], "sd": s["sd"], "median": s["median"],
                       "min": s["min"], "max": s["max"]})

    for lv in levels:
        if base_mean is not None:
            lv["fold_vs_zero"] = r(lv["mean"] / base_mean, 4) if base_mean != 0 else None
        if base_mean is not None and top_mean is not None and top_mean != base_mean:
            lv["normalized"] = r((lv["mean"] - base_mean) / (top_mean - base_mean), 4)
        else:
            lv["normalized"] = None

    # lowest effective dose: above baseline + 3*SD and >=20% of top-dose response, sustained
    lowest = None
    if base_mean is not None and base_sd is not None and top_mean is not None:
        bar = max(base_mean + 3.0 * base_sd, base_mean + 0.2 * (top_mean - base_mean))
        pos_levels = [lv for lv in levels if lv["dose"] > 0]
        for i, lv in enumerate(pos_levels):
            if lv["mean"] > bar and all(x["mean"] > bar for x in pos_levels[i:]):
                lowest = {"dose": lv["dose"], "mean": lv["mean"], "threshold": r(bar, 6),
                          "rule": "mean > max(mean0 + 3*SD0, mean0 + 0.2*(mean_top - mean0)), sustained over all higher doses"}
                break
        if lowest is None:
            lowest = {"dose": None, "threshold": r(bar, 6),
                      "rule": "mean > max(mean0 + 3*SD0, mean0 + 0.2*(mean_top - mean0)), sustained over all higher doses"}

    fit = {"model": "4PL: bottom + (top-bottom)/(1+10^((logEC50-log10(dose))*hill))", "status": "not_attempted"}
    if HAVE_SCIPY:
        xd = np.array([d for d, _ in series if d > 0], dtype=float)
        yd = np.array([v for d, v in series if d > 0], dtype=float)
        if xd.size >= 5 and np.unique(xd).size >= 3:
            lx = np.log10(xd)
            try:
                p0 = [float(yd.min()), float(yd.max()), float(np.median(lx)), 1.0]
                popt, _ = _opt.curve_fit(
                    four_pl, lx, yd, p0=p0, maxfev=40000,
                    bounds=([-np.inf, -np.inf, lx.min() - 3.0, 0.05], [np.inf, np.inf, lx.max() + 3.0, 20.0]),
                )
                pred = four_pl(lx, *popt)
                ss_res = float(np.sum((yd - pred) ** 2))
                ss_tot = float(np.sum((yd - yd.mean()) ** 2))
                r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else None
                ec50 = float(10.0 ** popt[2])
                ec50_ci = [None, None]
                if args.boot > 0:
                    rng = np.random.default_rng(args.seed)
                    boot = []
                    for _ in range(args.boot):
                        # stratified resample within each dose level
                        bx, by = [], []
                        for dv in np.unique(xd):
                            vals = yd[xd == dv]
                            pick = vals[rng.integers(0, vals.size, vals.size)]
                            bx.extend([dv] * vals.size)
                            by.extend(pick.tolist())
                        bx = np.log10(np.asarray(bx))
                        by = np.asarray(by)
                        try:
                            bp, _ = _opt.curve_fit(four_pl, bx, by, p0=popt, maxfev=10000,
                                                   bounds=([-np.inf, -np.inf, lx.min() - 3.0, 0.05],
                                                           [np.inf, np.inf, lx.max() + 3.0, 20.0]))
                            boot.append(10.0 ** float(bp[2]))
                        except Exception:
                            pass
                    if len(boot) >= 0.6 * args.boot:
                        ec50_ci = [r(float(q), 3) for q in np.percentile(boot, [2.5, 97.5])]
                fit = {
                    "status": "ok",
                    "bottom": r(float(popt[0]), 5), "top": r(float(popt[1]), 5),
                    "log10_ec50": r(float(popt[2]), 5), "hill": r(float(popt[3]), 4),
                    "ec50_dose_units": r(ec50, 4), "ec50_ci95": ec50_ci,
                    "r_squared": r(r2, 4),
                    "bootstrap": {"requested": args.boot, "seed": args.seed},
                    "note": "4PL fit is exploratory; EC50 in the same units as the dose column",
                }
            except Exception as exc:  # noqa: BLE001
                fit = {"status": "failed", "error": str(exc), "note": "4PL did not converge; no EC50 reported"}
        else:
            fit = {"status": "skipped", "note": "fewer than 5 wells or fewer than 3 distinct positive doses"}
    else:
        fit = {"status": "skipped", "note": "scipy not available"}

    out = {
        "command": "dose",
        "skill_version": VERSION,
        "generated_at": now_iso(),
        "input": os.path.abspath(args.input),
        "input_sha256": sha256_file(args.input),
        "value_col": args.value_col,
        "dose_col": args.dose_col,
        "role_col": args.role_col,
        "dose_label": args.dose_label,
        "baseline": {"n": len(base), "mean": r(base_mean, 6), "sd": r(base_sd, 6)},
        "top_dose": top_dose,
        "top_mean": top_mean,
        "levels": levels,
        "lowest_effective_dose": lowest,
        "curve_fit": fit,
    }
    write_json(args.out, out)
    print(json.dumps({"lowest_effective_dose": lowest, "ec50": fit.get("ec50_dose_units"),
                      "ec50_ci95": fit.get("ec50_ci95")}, ensure_ascii=False))
    return 0


# --------------------------------------------------------------------------- #
# groups: two independent samples
# --------------------------------------------------------------------------- #
def _effect_band(g):
    if g is None:
        return "undefined"
    a = abs(g)
    if a < 0.2:
        return "negligible"
    if a < 0.5:
        return "small"
    if a < 0.8:
        return "medium"
    return "large"


def cmd_groups(args) -> int:
    rows = read_csv(args.input)
    if not rows:
        raise SystemExit("input has no rows")
    for c in (args.group_col, args.value_col):
        if c not in rows[0]:
            raise SystemExit("input missing column: %s" % c)
    labels = []
    for row in rows:
        lab = str(row.get(args.group_col, "")).strip()
        if lab and lab not in labels:
            labels.append(lab)
    for want in (args.a_label, args.b_label):
        if want not in labels:
            raise SystemExit("label %r not found in column %r (found: %s)" % (want, args.group_col, ", ".join(labels)))
    a = np.asarray([fnum(row.get(args.value_col)) for row in rows if str(row.get(args.group_col, "")).strip() == args.a_label], dtype=float)
    b = np.asarray([fnum(row.get(args.value_col)) for row in rows if str(row.get(args.group_col, "")).strip() == args.b_label], dtype=float)
    a = a[~np.isnan(a)]
    b = b[~np.isnan(b)]
    if a.size < 1 or b.size < 1:
        raise SystemExit("each group needs at least 1 numeric value (a=%d, b=%d)" % (a.size, b.size))

    diff = float(a.mean() - b.mean())
    med_diff = float(np.median(a) - np.median(b))

    # bootstrap CI of the difference in means (and medians), independent resampling within groups
    rng = np.random.default_rng(args.seed)
    boot = np.empty(args.boot, dtype=float)
    boot_med = np.empty(args.boot, dtype=float)
    for i in range(args.boot):
        sa = rng.choice(a, size=a.size, replace=True)
        sb = rng.choice(b, size=b.size, replace=True)
        boot[i] = sa.mean() - sb.mean()
        boot_med[i] = np.median(sa) - np.median(sb)
    boot_ci = [r(float(q), 6) for q in np.percentile(boot, [2.5, 97.5])]
    boot_med_ci = [r(float(q), 6) for q in np.percentile(boot_med, [2.5, 97.5])]

    out = {
        "command": "groups",
        "skill_version": VERSION,
        "generated_at": now_iso(),
        "input": os.path.abspath(args.input),
        "input_sha256": sha256_file(args.input),
        "group_col": args.group_col,
        "value_col": args.value_col,
        "a_label": args.a_label,
        "b_label": args.b_label,
        "n_a": int(a.size),
        "n_b": int(b.size),
        "a": dict(summarise(a.tolist()), values=[r(float(v), 6) for v in sorted(a.tolist())]),
        "b": dict(summarise(b.tolist()), values=[r(float(v), 6) for v in sorted(b.tolist())]),
        "diff_mean_a_minus_b": r(diff, 6),
        "diff_median_a_minus_b": r(med_diff, 6),
        "direction": "a_higher" if diff > 0 else ("b_higher" if diff < 0 else "tie"),
        "bootstrap": {
            "requested": args.boot, "seed": args.seed,
            "diff_mean_ci95": boot_ci,
            "diff_median_ci95": boot_med_ci,
            "p_two_sided_sign": r(float(2.0 * min((boot <= 0).mean(), (boot >= 0).mean())), 6),
        },
    }

    if HAVE_SCIPY and a.size >= 2 and b.size >= 2:
        from scipy import stats as st

        # Welch t (does not assume equal variances)
        w = st.ttest_ind(a, b, equal_var=False)
        va, vb = a.var(ddof=1) / a.size, b.var(ddof=1) / b.size
        df_w = (va + vb) ** 2 / ((va ** 2) / (a.size - 1) + (vb ** 2) / (b.size - 1)) if (va + vb) > 0 else None
        stt = st.ttest_ind(a, b, equal_var=True)
        mw = st.mannwhitneyu(a, b, alternative="two-sided", method="asymptotic", use_continuity=True)
        ks = st.ks_2samp(a, b, alternative="two-sided")
        out["tests"] = {
            "welch_t": {"t": r(float(w.statistic), 6), "df": r(df_w, 4), "p": r(float(w.pvalue), 6)},
            "student_t": {"t": r(float(stt.statistic), 6), "df": int(a.size + b.size - 2), "p": r(float(stt.pvalue), 6)},
            "mann_whitney": {
                "U_a": r(float(mw.statistic), 4), "p_asymptotic": r(float(mw.pvalue), 6),
                "note": "two-sided, normal approximation with continuity and tie correction",
                "prob_superiority": r(float(mw.statistic) / (a.size * b.size), 6),
            },
            "ks_2samp": {"D": r(float(ks.statistic), 6), "p": r(float(ks.pvalue), 6)},
        }
        # exact Mann-Whitney p when there are no ties and n is small enough
        allv = np.concatenate([a, b])
        if np.unique(allv).size == allv.size and a.size * b.size <= 400:
            try:
                mw_exact = st.mannwhitneyu(a, b, alternative="two-sided", method="exact")
                out["tests"]["mann_whitney"]["p_exact"] = r(float(mw_exact.pvalue), 6)
            except Exception:
                out["tests"]["mann_whitney"]["p_exact"] = None
        else:
            out["tests"]["mann_whitney"]["p_exact"] = None
        # Hedges' g (small-sample corrected standardized mean difference)
        n1, n2 = a.size, b.size
        sp = math.sqrt(((n1 - 1) * a.var(ddof=1) + (n2 - 1) * b.var(ddof=1)) / (n1 + n2 - 2)) if (n1 + n2) > 2 else 0.0
        if sp > 0:
            d = diff / sp
            j = 1.0 - 3.0 / (4.0 * (n1 + n2) - 9.0) if (4.0 * (n1 + n2) - 9.0) != 0 else 1.0
            g = d * j
            out["effect_size"] = {"cohen_d": r(d, 6), "hedges_g": r(g, 6), "band": _effect_band(g),
                                  "pooled_sd": r(sp, 6)}
        else:
            out["effect_size"] = {"cohen_d": None, "hedges_g": None, "band": "undefined", "pooled_sd": 0.0}
    else:
        reason = "scipy not available" if not HAVE_SCIPY else "at least 2 values per group are needed for tests"
        out["tests"] = {
            "note": "%s; only summary stats and bootstrap CI reported" % reason,
            "welch_t": {"t": None, "df": None, "p": None},
            "student_t": {"t": None, "df": None, "p": None},
            "mann_whitney": {"U_a": None, "p_asymptotic": None, "p_exact": None, "prob_superiority": None},
            "ks_2samp": {"D": None, "p": None},
        }
        out["effect_size"] = {"cohen_d": None, "hedges_g": None, "band": "undefined", "pooled_sd": None}

    write_json(args.out, out)
    print(json.dumps({
        "a": args.a_label, "n_a": int(a.size), "mean_a": r(float(a.mean()), 4),
        "b": args.b_label, "n_b": int(b.size), "mean_b": r(float(b.mean()), 4),
        "diff": r(diff, 4), "ci95": boot_ci,
        "welch_p": out["tests"]["welch_t"]["p"],
        "mannwhitney_p": out["tests"]["mann_whitney"]["p_asymptotic"],
        "hedges_g": out["effect_size"]["hedges_g"],
    }, ensure_ascii=False))
    return 0


# --------------------------------------------------------------------------- #
# trend: monotonic association and slope
# --------------------------------------------------------------------------- #
def cmd_trend(args) -> int:
    rows = read_csv(args.input)
    if args.group_col and args.group_value is not None:
        rows = [row for row in rows if str(row.get(args.group_col, "")).strip() == str(args.group_value).strip()]
    xs, ys = [], []
    for row in rows:
        xv, yv = fnum(row.get(args.x_col)), fnum(row.get(args.y_col))
        if xv is not None and yv is not None:
            xs.append(xv)
            ys.append(yv)
    x = np.asarray(xs, dtype=float)
    y = np.asarray(ys, dtype=float)
    if x.size < 3 or np.unique(x).size < 2 or np.unique(y).size < 2:
        raise SystemExit("trend needs >=3 pairs with variation in both columns (got n=%d)" % x.size)

    slope, intercept = np.polyfit(x, y, 1)
    pred = slope * x + intercept
    ss_res = float(((y - pred) ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else None
    rng = np.random.default_rng(args.seed)
    boot = np.empty(args.boot, dtype=float)
    for i in range(args.boot):
        idx = rng.integers(0, x.size, size=x.size)
        if np.unique(x[idx]).size < 2:
            boot[i] = np.nan
            continue
        boot[i] = np.polyfit(x[idx], y[idx], 1)[0]
    boot = boot[~np.isnan(boot)]
    boot_ci = [r(float(q), 6) for q in np.percentile(boot, [2.5, 97.5])] if boot.size >= 0.5 * args.boot else None

    out = {
        "command": "trend",
        "skill_version": VERSION,
        "generated_at": now_iso(),
        "input": os.path.abspath(args.input),
        "input_sha256": sha256_file(args.input),
        "x_col": args.x_col,
        "y_col": args.y_col,
        "group": {"col": args.group_col, "value": args.group_value} if args.group_col else None,
        "n": int(x.size),
        "ols": {"slope": r(float(slope), 6), "intercept": r(float(intercept), 6), "r_squared": r(r2, 6)},
        "bootstrap": {"requested": args.boot, "seed": args.seed, "slope_ci95": boot_ci},
    }
    if HAVE_SCIPY:
        from scipy import stats as st

        sp = st.spearmanr(x, y)
        pr = st.pearsonr(x, y)
        ts = st.theilslopes(y, x)
        out["spearman"] = {"rho": r(float(sp.statistic), 6), "p": r(float(sp.pvalue), 6)}
        out["pearson"] = {"r": r(float(pr.statistic), 6), "p": r(float(pr.pvalue), 6)}
        out["theil_sen"] = {"slope": r(float(ts.slope), 6), "intercept": r(float(ts.intercept), 6),
                            "slope_ci95": [r(float(ts.low_slope), 6), r(float(ts.high_slope), 6)]}
    else:
        out["spearman"] = {"rho": None, "p": None}
        out["pearson"] = {"r": None, "p": None}
        out["theil_sen"] = {"slope": None, "intercept": None, "slope_ci95": None}

    write_json(args.out, out)
    print(json.dumps({"slope": out["ols"]["slope"], "r_squared": out["ols"]["r_squared"],
                      "spearman_rho": out["spearman"]["rho"], "spearman_p": out["spearman"]["p"],
                      "bootstrap_slope_ci95": boot_ci}, ensure_ascii=False))
    return 0


# --------------------------------------------------------------------------- #
# compare
# --------------------------------------------------------------------------- #
def agreement(delta, close=0.05, partial=0.10):
    if delta is None:
        return "undefined"
    a = abs(delta)
    if a <= close:
        return "close"
    if a <= partial:
        return "partial"
    return "discordant"


def cmd_compare(args) -> int:
    if args.close < 0 or args.partial <= args.close:
        raise SystemExit("require 0 <= --close < --partial")
    obs = read_csv(args.observed)
    pub = read_csv(args.published)
    for rows, cols, who in ((obs, (args.key, args.observed_col), "observed"), (pub, (args.key, args.published_col), "published")):
        if not rows:
            raise SystemExit("%s table is empty" % who)
        miss = [c for c in cols if c not in rows[0]]
        if miss:
            raise SystemExit("%s table missing columns: %s" % (who, ", ".join(miss)))

    obs_by_key: dict[str, dict] = {}
    for row in obs:
        key = str(row[args.key]).strip()
        if key in obs_by_key:
            raise SystemExit("duplicate key in observed table: %r" % key)
        obs_by_key[key] = row

    out_rows = []
    for prow in pub:
        key = str(prow[args.key]).strip()
        orow = obs_by_key.get(key)
        o = fnum(orow.get(args.observed_col)) if orow else None
        p = fnum(prow.get(args.published_col))
        delta = (o - p) if (o is not None and p is not None) else None
        pct = (delta / p * 100.0) if (delta is not None and p not in (None, 0)) else None
        out_rows.append({
            "key": key,
            "citation": prow.get("citation", ""),
            "published": p,
            "reproduced": o,
            "delta": r(delta, 4),
            "pct_delta": r(pct, 2),
            "abs_delta": r(abs(delta), 4) if delta is not None else None,
            "agreement": agreement(delta, args.close, args.partial),
        })

    n = len(out_rows)
    counts = {k: sum(1 for x in out_rows if x["agreement"] == k) for k in ("close", "partial", "discordant", "undefined")}
    result = {
        "command": "compare",
        "skill_version": VERSION,
        "generated_at": now_iso(),
        "observed": {"path": os.path.abspath(args.observed), "sha256": sha256_file(args.observed), "column": args.observed_col},
        "published": {"path": os.path.abspath(args.published), "sha256": sha256_file(args.published), "column": args.published_col},
        "key": args.key,
        "bands": {
            "scale": "absolute difference (observed - published) in the metric's own unit",
            "close": "|delta| <= %g" % args.close,
            "partial": "|delta| <= %g" % args.partial,
            "discordant": "|delta| > %g" % args.partial,
        },
        "n": n,
        "summary": counts,
        "rows": out_rows,
    }
    write_json(args.out, result)
    print(json.dumps({"n": n, "summary": counts}, ensure_ascii=False))
    return 0


# --------------------------------------------------------------------------- #
# site
# --------------------------------------------------------------------------- #
CSS = r"""
:root{
  --paper:#f4f0e6; --paper-2:#ebe5d6; --card:#fffdf8; --ink:#14251f; --ink-2:#3c4c45;
  --muted:#6d7a72; --line:#dcd4c2; --line-2:#e9e3d5; --green:#0f5c4a; --green-2:#1b7a63;
  --gold:#b9832a; --clay:#b4452f; --teal:#4f8a7b; --wash:#eef3ef; --shadow:0 18px 45px -28px rgba(20,37,31,.45);
  --serif:"Noto Serif SC","Source Han Serif SC","Songti SC","STSong","SimSun",Georgia,"Times New Roman",serif;
  --sans:"Noto Sans SC","PingFang SC","Microsoft YaHei","Segoe UI",system-ui,-apple-system,sans-serif;
  --mono:"JetBrains Mono","Cascadia Code",Consolas,"SFMono-Regular",Menlo,monospace;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--sans);line-height:1.72;
  -webkit-font-smoothing:antialiased;font-size:16px}
body::before{content:"";position:fixed;inset:0;pointer-events:none;z-index:0;opacity:.55;
  background:radial-gradient(1100px 520px at 82% -8%,rgba(15,92,74,.10),transparent 60%),
             radial-gradient(900px 480px at -5% 12%,rgba(185,131,42,.10),transparent 55%)}
#progress{position:fixed;top:0;left:0;height:3px;width:0;z-index:80;background:linear-gradient(90deg,var(--green),var(--gold))}
a{color:var(--green);text-decoration:none}
a:hover{text-decoration:underline}
.wrap{max-width:1080px;margin:0 auto;padding:0 28px;position:relative;z-index:1}
.hero{padding:74px 0 34px}
.kicker{display:inline-flex;align-items:center;gap:10px;font-size:12px;letter-spacing:.18em;text-transform:uppercase;
  color:var(--green);font-weight:700}
.kicker .dot{width:8px;height:8px;border-radius:50%;background:var(--gold);box-shadow:0 0 0 4px rgba(185,131,42,.18)}
h1{font-family:var(--serif);font-weight:700;font-size:clamp(2.1rem,5vw,4.05rem);line-height:1.1;letter-spacing:-.01em;
  margin:18px 0 16px;color:var(--ink);text-wrap:balance}
.subtitle{font-size:clamp(1.02rem,1.5vw,1.22rem);color:var(--ink-2);max-width:820px;margin:0 0 26px}
.meta-row{display:flex;flex-wrap:wrap;gap:10px}
.chip{display:inline-flex;gap:8px;align-items:baseline;background:rgba(255,253,248,.8);border:1px solid var(--line);
  padding:7px 13px;border-radius:999px;font-size:12.5px;color:var(--ink-2)}
.chip b{color:var(--green);font-weight:700}
.toc{position:sticky;top:0;z-index:60;background:rgba(244,240,230,.86);backdrop-filter:blur(12px);
  border-top:1px solid rgba(220,212,194,.7);border-bottom:1px solid var(--line)}
.toc-inner{display:flex;gap:6px;overflow-x:auto;padding:10px 0;scrollbar-width:none}
.toc-inner::-webkit-scrollbar{display:none}
.toc a{white-space:nowrap;font-size:13px;color:var(--ink-2);padding:6px 12px;border-radius:999px;transition:.18s}
.toc a:hover{background:var(--wash);text-decoration:none}
.toc a.active{background:var(--green);color:#fff}
main{padding:34px 0 30px}
.card{background:var(--card);border:1px solid var(--line);border-radius:18px;box-shadow:var(--shadow);padding:30px 32px}
.abstract-card p{margin:0 0 12px;color:var(--ink-2);font-size:16.5px}
.abstract-card p:last-child{margin-bottom:0}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px;margin-top:26px}
.kpi{background:var(--paper);border:1px solid var(--line-2);border-radius:14px;padding:16px 18px}
.kpi .k-label{font-size:12px;letter-spacing:.06em;color:var(--muted);text-transform:uppercase;font-weight:700}
.kpi .k-value{font-family:var(--serif);font-size:2.05rem;line-height:1.15;margin:6px 0 4px;font-weight:700}
.kpi .k-sub{font-size:12.5px;color:var(--ink-2)}
.kpi.good .k-value{color:var(--green)} .kpi.warn .k-value{color:var(--gold)} .kpi.bad .k-value{color:var(--clay)}
.block{padding:52px 0 6px;scroll-margin-top:66px}
.sec-head{display:flex;gap:18px;align-items:flex-start;margin-bottom:20px}
.sec-num{font-family:var(--serif);font-size:15px;font-weight:700;color:var(--gold);border:1px solid rgba(185,131,42,.45);
  border-radius:999px;padding:3px 11px;margin-top:8px;flex:none}
.sec-head h2{font-family:var(--serif);font-size:clamp(1.55rem,2.6vw,2.15rem);line-height:1.22;margin:0 0 6px;font-weight:700}
.lead{color:var(--ink-2);margin:0;max-width:820px}
.block h3{font-family:var(--serif);font-size:1.28rem;margin:30px 0 10px;font-weight:700}
.block p{margin:10px 0}
.block ul,.block ol{margin:10px 0 10px 1.2em;padding:0}
.block li{margin:5px 0}
figure.fig-card{margin:22px 0;background:var(--card);border:1px solid var(--line);border-radius:16px;padding:18px 18px 14px;
  box-shadow:var(--shadow)}
figure.fig-card .fig-head{display:flex;justify-content:space-between;gap:12px;align-items:baseline;margin-bottom:8px}
figure.fig-card .fig-title{font-weight:700;font-size:14.5px;color:var(--ink)}
figure.fig-card .fig-tag{font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);font-weight:700}
figure.fig-card img{width:100%;height:auto;display:block;border-radius:10px;cursor:zoom-in;background:#fff}
figure.fig-card figcaption{font-size:13px;color:var(--muted);margin-top:10px;line-height:1.6}
.fig-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:18px}
.fig-grid figure.fig-card{margin:0}
.table-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:14px;background:var(--card);margin:16px 0 6px}
table{border-collapse:collapse;width:100%;font-size:13.5px}
th,td{padding:10px 14px;text-align:left;border-bottom:1px solid var(--line-2);vertical-align:top}
th{background:var(--paper-2);font-size:11.5px;letter-spacing:.07em;text-transform:uppercase;color:var(--ink-2);font-weight:700;
  white-space:nowrap}
tr:last-child td{border-bottom:none}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
tbody tr:hover{background:rgba(238,243,239,.75)}
.tbl-note{font-size:12.5px;color:var(--muted);margin-top:6px}
.badge{display:inline-block;font-size:11.5px;font-weight:700;padding:2px 9px;border-radius:999px;border:1px solid transparent;white-space:nowrap}
.badge.close,.badge.excellent,.badge.ok{background:rgba(15,92,74,.10);color:var(--green);border-color:rgba(15,92,74,.25)}
.badge.partial,.badge.marginal,.badge.warn{background:rgba(185,131,42,.13);color:#8a6119;border-color:rgba(185,131,42,.3)}
.badge.discordant,.badge.failed,.badge.bad{background:rgba(180,69,47,.10);color:var(--clay);border-color:rgba(180,69,47,.28)}
.badge.neutral{background:var(--wash);color:var(--ink-2);border-color:var(--line)}
.callout{border-left:4px solid var(--green);background:linear-gradient(180deg,#f7faf7,#f1f6f2);border-radius:0 14px 14px 0;
  padding:16px 20px;margin:18px 0;color:var(--ink-2)}
.callout.warn{border-left-color:var(--gold);background:linear-gradient(180deg,#fcf8ee,#f8f1e1)}
.callout.bad{border-left-color:var(--clay);background:linear-gradient(180deg,#fbf3f0,#f6ebe7)}
.callout .c-title{font-weight:700;color:var(--ink);margin-bottom:4px;font-size:14.5px}
pre{background:#132019;color:#e8efe9;padding:16px 18px;border-radius:12px;overflow-x:auto;font-size:12.5px;
  font-family:var(--mono);line-height:1.65;position:relative;border:1px solid #23352b}
code{font-family:var(--mono);font-size:.92em}
p code,li code,td code{background:var(--wash);padding:1px 6px;border-radius:6px;color:var(--green);border:1px solid var(--line-2)}
.copy-btn{position:absolute;top:8px;right:8px;background:rgba(255,255,255,.08);color:#cfe0d4;border:1px solid rgba(255,255,255,.18);
  font-size:11px;padding:3px 9px;border-radius:7px;cursor:pointer}
.copy-btn:hover{background:rgba(255,255,255,.16)}
.pill-flow{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:14px 0}
.pill-flow .pf{background:var(--card);border:1px solid var(--line);padding:8px 13px;border-radius:11px;font-size:13px;font-weight:600;color:var(--ink)}
.pill-flow .pf small{display:block;font-weight:400;color:var(--muted);font-size:11px}
.pill-flow .arrow{color:var(--gold);font-weight:700}
.dl-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:12px;margin-top:14px}
.dl-card{display:block;background:var(--card);border:1px solid var(--line);border-radius:13px;padding:14px 16px;transition:.18s}
.dl-card:hover{border-color:var(--green);transform:translateY(-2px);text-decoration:none;box-shadow:var(--shadow)}
.dl-card .d-label{font-weight:700;color:var(--ink);font-size:14px}
.dl-card .d-desc{font-size:12.5px;color:var(--muted);margin-top:2px}
.dl-card .d-ext{font-size:11px;color:var(--green);font-weight:700;letter-spacing:.08em;text-transform:uppercase}
footer{border-top:1px solid var(--line);margin-top:50px;padding:28px 0 46px;color:var(--muted);font-size:13px}
footer strong{color:var(--ink-2)}
#toTop{position:fixed;right:24px;bottom:24px;width:42px;height:42px;border-radius:50%;border:1px solid var(--line);
  background:var(--card);color:var(--green);font-size:18px;cursor:pointer;box-shadow:var(--shadow);opacity:0;
  pointer-events:none;transition:.2s;z-index:70}
#toTop.show{opacity:1;pointer-events:auto}
#lightbox{position:fixed;inset:0;background:rgba(14,24,20,.86);display:none;align-items:center;justify-content:center;
  z-index:100;padding:30px;cursor:zoom-out}
#lightbox.show{display:flex}
#lightbox img{max-width:96vw;max-height:92vh;background:#fff;border-radius:10px;box-shadow:0 30px 80px rgba(0,0,0,.5)}
@media (max-width:720px){
  .hero{padding:44px 0 22px} .wrap{padding:0 18px} .card{padding:22px 18px} .block{padding:38px 0 4px}
  .sec-head{gap:10px} .fig-grid{grid-template-columns:1fr}
}
@media print{
  .toc,#toTop,#progress,#lightbox{display:none!important} body{background:#fff} body::before{display:none}
  .card,figure.fig-card{box-shadow:none} .block{page-break-inside:avoid}
}
"""

JS = r"""
(function(){
  var bar=document.getElementById('progress');
  var toTop=document.getElementById('toTop');
  function onScroll(){
    var h=document.documentElement;
    var max=h.scrollHeight-h.clientHeight;
    bar.style.width=(max>0?(h.scrollTop/max)*100:0)+'%';
    if(h.scrollTop>600){toTop.classList.add('show')}else{toTop.classList.remove('show')}
  }
  window.addEventListener('scroll',onScroll,{passive:true}); onScroll();
  toTop.addEventListener('click',function(){window.scrollTo({top:0,behavior:'smooth'})});
  var links=[].slice.call(document.querySelectorAll('.toc a[href^="#"]'));
  var targets=links.map(function(a){return document.querySelector(a.getAttribute('href'))}).filter(Boolean);
  function spy(){
    var y=window.scrollY+120, cur=null;
    targets.forEach(function(t){ if(t.offsetTop<=y){cur=t} });
    links.forEach(function(a){a.classList.toggle('active',cur&&a.getAttribute('href')==='#'+cur.id)});
  }
  window.addEventListener('scroll',spy,{passive:true}); spy();
  document.querySelectorAll('pre').forEach(function(pre){
    if(!pre.querySelector('code')) return;
    var b=document.createElement('button'); b.className='copy-btn'; b.textContent='复制';
    b.addEventListener('click',function(){
      var txt=pre.innerText.replace(/复制\s*$/,'');
      if(navigator.clipboard){navigator.clipboard.writeText(txt).then(function(){b.textContent='已复制';setTimeout(function(){b.textContent='复制'},1400)})}
    });
    pre.appendChild(b);
  });
  var lb=document.getElementById('lightbox'), lbImg=lb.querySelector('img');
  document.querySelectorAll('figure.fig-card img').forEach(function(img){
    img.addEventListener('click',function(){lbImg.src=img.src;lbImg.alt=img.alt||'';lb.classList.add('show')});
  });
  lb.addEventListener('click',function(){lb.classList.remove('show')});
  document.addEventListener('keydown',function(e){if(e.key==='Escape'){lb.classList.remove('show')}});
})();
"""

TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%%TITLE%%</title>
<meta name="description" content="%%DESC%%">
<meta name="generator" content="sci-repro-viz %%VERSION%%">
<meta property="og:title" content="%%TITLE%%">
<meta property="og:description" content="%%DESC%%">
<meta property="og:type" content="article">
<style>%%CSS%%</style>
</head>
<body>
<div id="progress"></div>
<header class="hero">
  <div class="wrap">
    <div class="kicker"><span class="dot"></span>%%KICKER%%</div>
    <h1>%%TITLE%%</h1>
    <p class="subtitle">%%SUBTITLE%%</p>
    <div class="meta-row">%%META%%</div>
  </div>
</header>
<nav class="toc" aria-label="Sections"><div class="wrap toc-inner">%%NAV%%</div></nav>
<main class="wrap">
  <section class="card abstract-card" id="overview">
    %%ABSTRACT%%
    %%KPIS%%
  </section>
  %%SECTIONS%%
  %%DOWNLOAD_SECTION%%
  %%PROVENANCE_SECTION%%
</main>
<footer><div class="wrap">%%FOOTNOTE%%%%GENERATED%%</div></footer>
<button id="toTop" aria-label="Back to top">&#8593;</button>
<div id="lightbox" role="dialog" aria-label="Figure preview"><img alt=""></div>
<script>%%JS%%</script>
</body>
</html>
"""


def _esc(s) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def cmd_site(args) -> int:
    bundle = os.path.abspath(args.bundle)
    out = os.path.abspath(args.out)
    spec_path = os.path.join(bundle, "site.json")
    if not os.path.exists(spec_path):
        raise SystemExit("site.json not found in bundle: %s" % bundle)
    with open(spec_path, "r", encoding="utf-8") as fh:
        spec = json.load(fh)

    os.makedirs(out, exist_ok=True)
    for sub in ("assets", "data"):
        src = os.path.join(bundle, sub)
        if os.path.isdir(src):
            dst = os.path.join(out, sub)
            if os.path.isdir(dst):
                shutil.rmtree(dst)
            shutil.copytree(src, dst)

    # verify referenced local files exist
    missing = []
    for sec in spec.get("sections", []):
        body = sec.get("html", "")
        for token in ("src=\"", "href=\""):
            start = 0
            while True:
                i = body.find(token, start)
                if i < 0:
                    break
                j = body.find("\"", i + len(token))
                ref = body[i + len(token):j]
                start = j + 1
                if ref.startswith(("http://", "https://", "#", "mailto:", "data:")):
                    continue
                if not os.path.exists(os.path.join(out, ref)):
                    missing.append(ref)
    for dl in spec.get("downloads", []):
        href = dl.get("href", "")
        if href and not href.startswith(("http://", "https://")) and not os.path.exists(os.path.join(out, href)):
            missing.append(href)
    if missing:
        raise SystemExit("bundle is missing referenced files: %s" % ", ".join(sorted(set(missing))))

    meta_html = "".join(
        '<span class="chip"><b>%s</b>%s</span>' % (_esc(m.get("label")), _esc(m.get("value"))) for m in spec.get("meta", [])
    )
    abstract_html = "".join("<p>%s</p>" % p for p in spec.get("abstract", []))
    kpis = ""
    if spec.get("kpis"):
        kpis = '<div class="kpis">' + "".join(
            '<div class="kpi %s"><div class="k-label">%s</div><div class="k-value">%s</div><div class="k-sub">%s</div></div>'
            % (_esc(k.get("tone", "neutral")), _esc(k.get("label")), _esc(k.get("value")), _esc(k.get("sub", "")))
            for k in spec["kpis"]
        ) + "</div>"

    nav = ['<a href="#overview">概览</a>']
    sections_html = []
    for i, sec in enumerate(spec.get("sections", []), 1):
        sid = sec.get("id") or ("sec-%d" % i)
        nav.append('<a href="#%s">%s</a>' % (_esc(sid), _esc(sec.get("nav") or sec.get("title", sid))))
        lead = '<p class="lead">%s</p>' % sec["lead"] if sec.get("lead") else ""
        sections_html.append(
            '<section class="block" id="%s">\n  <div class="sec-head"><span class="sec-num">%02d</span>'
            '<div><h2>%s</h2>%s</div></div>\n%s\n</section>'
            % (_esc(sid), i, _esc(sec.get("title", "")), lead, sec.get("html", ""))
        )

    deviations = spec.get("deviations") or []
    if deviations:
        sid = "deviations"
        nav.append('<a href="#%s">偏差记录</a>' % sid)
        rows = "".join("<tr><td><strong>%s</strong></td><td>%s</td></tr>" % (_esc(d.get("item")), d.get("detail", "")) for d in deviations)
        sections_html.append(
            '<section class="block" id="%s">\n<div class="sec-head"><span class="sec-num">%02d</span>'
            '<div><h2>与原始流程的偏差记录</h2><p class="lead">所有偏离均已记录；这些偏差会进入结论的适用范围。</p></div></div>'
            '<div class="table-wrap"><table><thead><tr><th style="width:26%%">项目</th><th>说明</th></tr></thead><tbody>%s</tbody></table></div>\n</section>'
            % (sid, len(spec.get("sections", [])) + 1, rows)
        )

    dl_html = ""
    if spec.get("downloads"):
        nav.append('<a href="#downloads">下载</a>')
        cards = "".join(
            '<a class="dl-card" href="%s" download><div class="d-ext">%s</div><div class="d-label">%s</div><div class="d-desc">%s</div></a>'
            % (_esc(d.get("href")), _esc(d.get("ext", os.path.splitext(d.get("href", ""))[1].lstrip(".").upper() or "FILE")),
               _esc(d.get("label")), _esc(d.get("desc", "")))
            for d in spec["downloads"]
        )
        dl_html = (
            '<section class="block" id="downloads">\n<div class="sec-head"><span class="sec-num">%02d</span>'
            '<div><h2>数据下载</h2><p class="lead">页面中每个数字都可以从下列文件复算。</p></div></div>'
            '<div class="dl-grid">%s</div>\n</section>' % (len(spec.get("sections", [])) + 1 + (1 if deviations else 0), cards)
        )

    prov_html = ""
    if spec.get("provenance"):
        nav.append('<a href="#provenance">可复现性</a>')
        rows = "".join(
            "<tr><th style=\"width:26%%\">%s</th><td><code>%s</code></td></tr>" % (_esc(p.get("label")), _esc(p.get("value")))
            for p in spec["provenance"]
        )
        prov_html = (
            '<section class="block" id="provenance">\n<div class="sec-head"><span class="sec-num">%02d</span>'
            '<div><h2>可复现性清单</h2><p class="lead">输入哈希、软件版本与命令均随报告保存。</p></div></div>'
            '<div class="table-wrap"><table><tbody>%s</tbody></table></div>\n</section>'
            % (len(spec.get("sections", [])) + 1 + (1 if deviations else 0) + (1 if dl_html else 0), rows)
        )

    footnote = spec.get("footnote", "")
    generated = spec.get("generated", "")
    gen_html = ('<p style="margin-top:10px">页面生成时间：<strong>%s</strong> · 由 <strong>sci-repro-viz %s</strong> 渲染</p>'
                % (_esc(generated), _esc(VERSION))) if generated else ""

    page = TEMPLATE
    repl = {
        "%%TITLE%%": _esc(spec.get("title", "Report")),
        "%%DESC%%": _esc(spec.get("subtitle", "")),
        "%%KICKER%%": _esc(spec.get("kicker", "SCI-REPRO-VIZ REPORT")),
        "%%SUBTITLE%%": _esc(spec.get("subtitle", "")),
        "%%META%%": meta_html,
        "%%ABSTRACT%%": abstract_html,
        "%%KPIS%%": kpis,
        "%%NAV%%": "".join(nav),
        "%%SECTIONS%%": "\n".join(sections_html),
        "%%DOWNLOAD_SECTION%%": dl_html,
        "%%PROVENANCE_SECTION%%": prov_html,
        "%%FOOTNOTE%%": footnote,
        "%%GENERATED%%": gen_html,
        "%%CSS%%": CSS,
        "%%JS%%": JS,
        "%%VERSION%%": VERSION,
    }
    for k, v in repl.items():
        page = page.replace(k, v)

    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(page)
    with open(os.path.join(out, ".nojekyll"), "w", encoding="utf-8") as fh:
        fh.write("")

    print(json.dumps({"status": "site_built", "out": out, "index": os.path.join(out, "index.html"),
                      "sections": len(spec.get("sections", [])), "downloads": len(spec.get("downloads", []))},
                     ensure_ascii=False))
    return 0


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="sci_repro.py", description="Reproducible scientific data analysis & report-site builder")
    p.add_argument("--version", action="version", version="sci-repro-viz " + VERSION)
    sub = p.add_subparsers(dest="cmd", required=True)

    z = sub.add_parser("zprime", help="Z'-factor with bootstrap CI")
    z.add_argument("--input", required=True)
    z.add_argument("--well-col", default="well")
    z.add_argument("--value-col", required=True)
    z.add_argument("--role-col", default="role")
    z.add_argument("--neg-label", default="negative")
    z.add_argument("--pos-label", default="positive")
    z.add_argument("--group-col", default=None)
    z.add_argument("--group-value", default=None)
    z.add_argument("--boot", type=int, default=5000)
    z.add_argument("--seed", type=int, default=20261219)
    z.add_argument("--out", required=True)
    z.set_defaults(func=cmd_zprime)

    d = sub.add_parser("dose", help="Dose-response summary and optional 4PL fit")
    d.add_argument("--input", required=True)
    d.add_argument("--dose-col", default="dose")
    d.add_argument("--value-col", required=True)
    d.add_argument("--role-col", default="role")
    d.add_argument("--dose-label", default="dose")
    d.add_argument("--boot", type=int, default=500)
    d.add_argument("--seed", type=int, default=20261219)
    d.add_argument("--out", required=True)
    d.set_defaults(func=cmd_dose)

    g = sub.add_parser("groups", help="Two-group comparison (Welch t, Mann-Whitney U, KS, bootstrap CI, Hedges g)")
    g.add_argument("--input", required=True)
    g.add_argument("--group-col", default="group")
    g.add_argument("--value-col", required=True)
    g.add_argument("--a-label", required=True)
    g.add_argument("--b-label", required=True)
    g.add_argument("--boot", type=int, default=5000)
    g.add_argument("--seed", type=int, default=20261219)
    g.add_argument("--out", required=True)
    g.set_defaults(func=cmd_groups)

    t = sub.add_parser("trend", help="Monotonic trend and slope over an ordered variable")
    t.add_argument("--input", required=True)
    t.add_argument("--x-col", required=True)
    t.add_argument("--y-col", required=True)
    t.add_argument("--group-col", default=None)
    t.add_argument("--group-value", default=None)
    t.add_argument("--boot", type=int, default=5000)
    t.add_argument("--seed", type=int, default=20261219)
    t.add_argument("--out", required=True)
    t.set_defaults(func=cmd_trend)

    c = sub.add_parser("compare", help="Compare reproduced vs published values")
    c.add_argument("--observed", required=True)
    c.add_argument("--observed-col", default="z_prime")
    c.add_argument("--published", required=True)
    c.add_argument("--published-col", default="published_zprime")
    c.add_argument("--key", default="assay")
    c.add_argument("--close", type=float, default=0.05, help="|delta| <= close -> close (default 0.05)")
    c.add_argument("--partial", type=float, default=0.10, help="|delta| <= partial -> partial (default 0.10)")
    c.add_argument("--out", required=True)
    c.set_defaults(func=cmd_compare)

    s = sub.add_parser("site", help="Render static report site from a bundle directory")
    s.add_argument("--bundle", required=True)
    s.add_argument("--out", required=True)
    s.set_defaults(func=cmd_site)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    sys.exit(main())
