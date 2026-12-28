"""Fit the normative models and export coefficients only (no patient-level data) to pancmorph/normative_model.json.

Input: a CSV of reference examinations with columns age, sex, vol_liver_log, phase, slice_mm, stype, duct_present and
one column per marker key. The study table itself is not distributed.
Usage: python scripts/build_normative_model.py reference.csv
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

MARKERS = {  # key: (label, unit, log-transformed)
    "vol_whole": ("Whole-gland volume", "mL", True), "vol_head": ("Head volume", "mL", True),
    "vol_body": ("Body volume", "mL", True), "vol_tail": ("Tail volume", "mL", True),
    "edt_whole": ("Whole-gland EDT index", "mm", False), "edt_head": ("Head EDT index", "mm", False),
    "edt_body": ("Body EDT index", "mm", False), "edt_tail": ("Tail EDT index", "mm", False),
    "duct": ("Main duct caliber", "mm", False), "sv_ratio": ("Surface-to-volume ratio", "1/mm", False),
    "sphericity": ("Sphericity", "", False), "pca_ax1": ("Principal-axis length", "mm", False),
    "elongation": ("Elongation", "", False), "flatness": ("Flatness", "", False),
    "head_frac": ("Head volume fraction", "", False), "tail_frac": ("Tail volume fraction", "", False)}
RHS = "cr(age, df=4) + C(sex) + log_liver + C(phase) + slice_mm + C(stype)"


def coefs(fit):
    age, other = [], {}
    for n, v in fit.params.items():
        if n.startswith("cr("):
            age.append(v)
        else:
            g = re.match(r"C\((\w+)\)\[T\.(.*)\]$", n)
            other[f"{g[1]}={g[2]}" if g else n] = v
    return {"age": age, "other": other}


def knots(fit):
    for f, info in fit.model.data.design_info.factor_infos.items():
        if f.name().startswith("cr("):
            return next(iter(info.state["transforms"].values()))._all_knots.tolist()


def main(path):
    r = pd.read_csv(path).rename(columns={"vol_liver_log": "log_liver"})
    out, Z = {}, pd.DataFrame(index=r.index)
    for key, (label, unit, log) in MARKERS.items():
        y = np.log(r[key].where(r[key] > 0)) if log else r[key]
        d = r.assign(y=y).dropna(subset=["y"])
        mean = smf.ols(f"y ~ {RHS}", d).fit()
        d = d.assign(lr=np.log(np.abs(d.y - mean.fittedvalues) + 1e-9))
        sd = smf.ols(f"lr ~ {RHS}", d).fit()
        raw = (d.y - mean.fittedvalues) / np.exp(sd.fittedvalues)
        Z[key] = raw / raw.std()
        out[key] = dict(label=label, unit=unit, log=log, n_reference=len(d), knots=knots(mean),
                        mean=coefs(mean), log_sd=coefs(sd), sd_scale=float(raw.std()))
    cols = [k for k in MARKERS if k != "duct"]
    x = Z[cols].dropna().to_numpy()
    inv = np.linalg.pinv(np.cov(x.T))
    model = dict(n_reference=len(r), age_range=[float(r.age.min()), float(r.age.max())],
                 phases=sorted(r.phase.unique()), study_types=sorted(r.stype.unique()), markers=out,
                 deviation=dict(markers=cols, inverse_covariance=inv.tolist(), n_reference=len(x),
                                threshold_p95=float(np.quantile(np.einsum("ij,jk,ik->i", x, inv, x), 0.95))))
    dst = Path(__file__).resolve().parents[1] / "pancmorph/normative_model.json"
    dst.write_text(json.dumps(model, indent=1), encoding="utf-8")
    print("wrote", dst, "threshold", model["deviation"]["threshold_p95"], "n", len(x))


if __name__ == "__main__":
    main(sys.argv[1])
