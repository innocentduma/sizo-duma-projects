"""Guenther, Semenovich & Wuthrich (arXiv:2605.28327): IPS (eq. 3.7) and kernelized IPS (eq. 4.6-4.7)."""
import numpy as np, pandas as pd
from pathlib import Path
from common import *

def kernel(prop, actions, new_actions, degree=1):
    """Naive kernel K = W D (D'WD)^-1 Dbar' with W = diag(propensities)."""
    D = np.vander(np.asarray(actions, float), degree + 1, increasing=True)
    Db = np.vander(np.asarray(new_actions, float), degree + 1, increasing=True)
    W = np.diag(prop)
    return W @ D @ np.linalg.solve(D.T @ W @ D, Db.T)

def terms(reward, action_idx, propensity, policy_idx, K=None):
    """Per-row IPS contributions (K=None) or KIPS with a common logging policy."""
    num = (action_idx == policy_idx).astype(float) if K is None else K[action_idx, policy_idx]
    return reward * num / propensity

def diagnostics(action_idx, propensity, policy_idx):
    w = (action_idx == policy_idx) / propensity
    return {"n": len(w), "matched_share": float(np.mean(w > 0)), "ess": float(w.sum() ** 2 / (w ** 2).sum()) if w.any() else 0.0,
            "mean_weight": float(w.mean()), "max_weight": float(w.max()), "min_propensity": float(propensity.min())}

def self_test(a):
    """Reproduces Example 4.1 of the paper. No demand model is involved."""
    acts = [0.1, 0.2, 0.3]; K = kernel(np.full(3, 1 / 3), acts, acts)
    R = np.array([90.0, 0, 70]); A = np.arange(3); p = np.full(3, 1 / 3)
    ips = [terms(R, A, p, k).mean() for k in range(3)]
    kips = [terms(R, A, p, k, K).mean() for k in range(3)]
    check(a, "IPS matches paper example", np.allclose(ips, [90, 0, 70]))
    check(a, "KIPS matches paper example", np.allclose(kips, [190 / 3, 160 / 3, 130 / 3]),
          "exact 63.33/53.33/43.33 (paper prints 63.28/53.28/43.28 from rounded kernel entries)")

a = args(); K_ = CFG["kips"]
with timed(a, "07", "self_test_and_gate"):
    self_test(a)
    cols = list(K_["columns"].values())
    have = K_["data_file"] and Path(K_["data_file"]).exists() and set(cols) <= set(pd.read_csv(K_["data_file"], nrows=1).columns)
    if not have:
        pd.DataFrame([["STOPPED", "No historical price offered, conversion/retention outcome or propensity in the data. "
                       "Propensities are not identifiable; no demand model is substituted.", ";".join(cols)]],
                     columns=["status", "reason", "required_columns"]).to_csv(a.out / "kips_diagnostics.csv", index=False)
        print("STOP: price optimisation is not identifiable from this data.")
    else:
        d = pd.read_csv(K_["data_file"])
        act, prop, rew = (K_["columns"][k] for k in ("action", "propensity", "reward"))
        if not d[prop].between(0, 1, inclusive="right").all():
            raise SystemExit("Invalid or zero propensities.")
        levels = np.sort(d[act].unique()); idx = np.searchsorted(levels, d[act])
        per = d.groupby(act)[prop].agg(["min", "max"])
        if not np.allclose(per["min"], per["max"]):
            raise SystemExit("Propensities vary by policyholder: per-row kernels are not implemented.")
        K = kernel((per["min"] / per["min"].sum()).to_numpy(), levels, levels, degree=min(2, len(levels) - 1))
        out = []
        for k, lv in enumerate(levels):
            i, j = (terms(d[rew].to_numpy(float), idx, d[prop].to_numpy(float), k, m) for m in (None, K))
            out.append({"policy": lv, "ips": i.mean(), "ips_se": i.std(ddof=1) / len(i) ** .5, "kips": j.mean(),
                        "kips_se": j.std(ddof=1) / len(j) ** .5, "variance_reduction": 1 - j.var() / i.var(),
                        **diagnostics(idx, d[prop].to_numpy(float), k)})
        pd.DataFrame(out).to_csv(a.out / "kips_diagnostics.csv", index=False)
