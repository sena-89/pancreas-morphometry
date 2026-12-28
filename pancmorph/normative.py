"""Covariate-adjusted normative model: expected value, expected SD, z-scores, and the combined deviation score."""
import json
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline

MODEL = Path(__file__).with_name("normative_model.json")


class NormativeModel:
    def __init__(self, path=MODEL):
        self.m = json.loads(Path(path).read_text(encoding="utf-8"))
        self.markers = self.m["markers"]
        self.phases, self.study_types = self.m["phases"], self.m["study_types"]
        self.age_range = self.m["age_range"]

    def check(self, age, sex, phase, study_type):
        lo, hi = self.age_range
        if not lo <= age <= hi:
            raise ValueError(f"Age must be between {lo:g} and {hi:g} years, the range of the reference group.")
        for v, ok in ((sex, ["F", "M"]), (phase, self.phases), (study_type, self.study_types)):
            if v not in ok:
                raise ValueError(f"'{v}' is not one of {ok}.")

    def expected(self, key, age, sex, liver_ml, phase, slice_mm, study_type):
        """Expected value and SD on the model scale (natural log for volumes)."""
        k = self.markers[key]
        age = np.atleast_1d(np.asarray(age, float))
        basis = CubicSpline(k["knots"], np.eye(len(k["knots"])), bc_type="natural")(age)
        other = {"Intercept": 1.0, f"sex={sex}": 1.0, f"phase={phase}": 1.0, f"stype={study_type}": 1.0,
                 "log_liver": np.log(max(liver_ml, 100.0)), "slice_mm": slice_mm}

        def linear(c):
            return basis @ np.array(c["age"]) + sum(c["other"].get(n, 0.0) * v for n, v in other.items())
        return linear(k["mean"]), np.exp(linear(k["log_sd"])) * k["sd_scale"]

    def score(self, markers, age, sex, liver_ml, phase, slice_mm, study_type):
        """Per-marker results plus the 15-marker deviation score (None if a marker is missing)."""
        self.check(age, sex, phase, study_type)
        rows = []
        for key, k in self.markers.items():
            y = markers.get(key, np.nan)
            mu, sd = (float(v[0]) for v in self.expected(key, age, sex, liver_ml, phase, slice_mm, study_type))
            f = np.exp if k["log"] else float
            ok = y is not None and np.isfinite(y) and (y > 0 or not k["log"])
            z = ((np.log(y) if k["log"] else y) - mu) / sd if ok else np.nan
            rows.append(dict(key=key, marker=k["label"], unit=k["unit"], measured=y if ok else np.nan,
                             expected=float(f(mu)), low=float(f(mu - 1.96 * sd)), high=float(f(mu + 1.96 * sd)),
                             z=float(z)))
        d = self.m["deviation"]
        zs = {r["key"]: r["z"] for r in rows}
        x = np.array([zs[i] for i in d["markers"]])
        d2 = float(x @ np.array(d["inverse_covariance"]) @ x) if np.isfinite(x).all() else None
        return rows, d2, d["threshold_p95"]

    def curve(self, key, ages, **cov):
        """Expected value and approximate 95% reference range over age, in original units."""
        mu, sd = self.expected(key, ages, **cov)
        f = np.exp if self.markers[key]["log"] else (lambda v: v)
        return f(mu), f(mu - 1.96 * sd), f(mu + 1.96 * sd)
