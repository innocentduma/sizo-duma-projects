"""A) Binned Poisson GLM. Fitting on summed cells gives exactly the row-level MLE."""
import numpy as np, pandas as pd, statsmodels.api as sm
from common import *

a = args(); d, s = load(a)
edges = CFG["preprocessing"]["glm_mileage_edges"]
labels = [f"{lo}-{hi}" for lo, hi in zip(edges[:-1], edges[1:])]
band = pd.cut(d.ann_miles, edges, labels=labels, include_lowest=True).astype(object).fillna("Missing")
base = {"rateclass": CFG["preprocessing"]["rateclass_base"], "tgroup": str(CFG["preprocessing"]["tgroup_base"]),
        "policy_month": CFG["preprocessing"]["month_base"], "miles_band": "7500-10000"}
X = pd.DataFrame({"rateclass": d.rateclass, "tgroup": d.tgroup.astype(int).astype(str),
                  "policy_month": d.policy_month, "miles_band": band})
if CFG["interactions"]["approved"]:
    raise SystemExit("Interactions are approved in config but the GLM terms are not yet specified. Stop and confirm.")
rel = []
for variant in CFG["validation"]["variants"]:
    cols = [c for c in X if not (variant == "no_mileage" and c == "miles_band")]
    for seed in CFG["validation"]["seeds"]:
        with timed(a, "02", f"{variant}_{seed}"):
            fit, val, _ = split(s, seed)
            tr = np.r_[fit, val]
            cells = X[cols].iloc[tr].assign(y=d.y.to_numpy()[tr], e=d.exposure.to_numpy()[tr]).groupby(cols, as_index=False)[["y", "e"]].sum()
            dum = pd.get_dummies(cells[cols]).astype(float)
            dum = dum.drop(columns=[f"{c}_{base[c]}" for c in cols])
            # levels absent from training get relativity 1 (dropped column)
            dum = dum.loc[:, dum.sum() > 0]
            res = sm.GLM(cells.y, sm.add_constant(dum), family=sm.families.Poisson(), offset=np.log(cells.e)).fit()
            check(a, f"GLM converged {variant} {seed}", bool(res.converged), f"{len(cells):,} cells")
            eta = np.full(len(d), res.params["const"])
            for c in cols:
                coef = {k[len(c) + 1:]: v for k, v in res.params.items() if k.startswith(c + "_")}
                eta += X[c].map(coef).fillna(0.0).to_numpy()
                for lvl in sorted(X[c].unique()):
                    rel.append([variant, seed, c, lvl, float(np.exp(coef.get(lvl, 0.0)))])
            rate = np.exp(eta)
            mu_tr = rate[tr] * d.exposure.to_numpy()[tr]
            check(a, f"GLM balance {variant} {seed}", abs(mu_tr.sum() / d.y.to_numpy()[tr].sum() - 1) < 1e-6, "train E = O")
            np.save(a.work / f"glm_{variant}_{seed}.npy", rate)
pd.DataFrame(rel, columns=["variant", "seed", "factor", "level", "relativity"]).to_csv(a.out / "glm_relativities.csv", index=False)
print("GLM done")
