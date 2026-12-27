import numpy as np, pandas as pd
from common import *

a = args(); d, s = load(a)
met, cal = [], []
y_all, e_all = d.y.to_numpy(float), d.exposure.to_numpy(float)
with timed(a, "05", "metrics"):
    for variant in CFG["validation"]["variants"]:
        for seed in CFG["validation"]["seeds"]:
            _, _, te = split(s, seed)
            y, e = y_all[te], e_all[te]
            for model in ("glm", "cann", "anam"):
                mu = np.load(a.work / f"{model}_{variant}_{seed}.npy")[te] * e
                met.append([variant, seed, model, deviance(y, mu, e), gini(y, mu, e), y.sum() / mu.sum()])
                o = np.argsort(mu / e, kind="stable")
                mid = (np.cumsum(e[o]) - e[o] / 2) / e.sum()
                t = pd.DataFrame({"decile": np.minimum((mid * 10).astype(int) + 1, 10), "e": e[o], "o": y[o], "x": mu[o]}).groupby("decile").sum()
                cal += [[variant, seed, model, k, r.e, r.o, r.x, r.o / r.x] for k, r in t.iterrows()]
m = pd.DataFrame(met, columns=["variant", "seed", "model", "poisson_deviance", "gini", "observed_over_expected"])
m.to_csv(a.out / "metrics_by_split.csv", index=False)
pd.DataFrame(cal, columns=["variant", "seed", "model", "decile", "exposure", "observed", "expected", "o_over_e"]).to_csv(a.out / "calibration_deciles.csv", index=False)
g = m.groupby(["variant", "model"])[["poisson_deviance", "gini", "observed_over_expected"]].agg(["mean", "std"])
g.to_csv(a.out / "metrics_summary.csv")
rel = pd.concat([pd.read_csv(a.out / "anam_shape_functions.csv", dtype={"level": str}).assign(model="anam"),
                 pd.read_csv(a.out / "glm_relativities.csv", dtype={"level": str}).assign(model="glm")])
# mileage grid points differ by split, so compare mileage on a common grid
r = rel[~rel.factor.isin(["_base_rate"]) & ~((rel.model == "anam") & (rel.factor == "ann_miles"))]
grid = np.arange(0, CFG["preprocessing"]["mileage_cap"] + 1, 2500)
extra = []
for (variant, seed), h in rel[(rel.model == "anam") & (rel.factor == "ann_miles")].groupby(["variant", "seed"]):
    v = np.interp(grid, h.level.astype(float), h.log_effect)
    extra += [["anam", variant, "ann_miles", str(x), seed, float(np.exp(z))] for x, z in zip(grid, v)]
r = pd.concat([r, pd.DataFrame(extra, columns=["model", "variant", "factor", "level", "seed", "relativity"])])
r.groupby(["variant", "model", "factor", "level"]).relativity.agg(["mean", "std", "count"]).to_csv(a.out / "stability_relativities.csv")
print(g.round(5).to_string())
if a.smoke:
    print("SMOKE RUN: these numbers only prove the code runs. Do not quote them.")
