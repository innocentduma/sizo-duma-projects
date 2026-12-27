import sys
sys.path.insert(0, "scripts")
import numpy as np, pandas as pd
from common import *

class A: pass
a = A(); a.out = ROOT / "outputs"; a.work = a.out / "work"
d, s = load(a)
y = d.y.to_numpy(float); expo = d.exposure.to_numpy(float)
rows = []
for variant in ["main", "no_mileage"]:
    for seed in [42,43,44,45,46]:
        fit, val, test = split(s, seed)
        for model in ["glm", "cann"]:
            rate = np.load(a.work / f"{model}_{variant}_{seed}.npy")
            mu = rate[test] * expo[test]
            rows.append([variant, seed, model,
                         deviance(y[test], mu, expo[test]),
                         gini(y[test], mu, expo[test]),
                         y[test].sum() / mu.sum(),
                         mu.sum(), y[test].sum()])
r = pd.DataFrame(rows, columns="variant seed model deviance gini O_over_E expected observed".split())
print(r.to_string(index=False, float_format=lambda x: f"{x:.6f}"))
print("\nCANN minus GLM deviance (negative = CANN better):")
p = r.pivot_table(index=["variant","seed"], columns="model", values="deviance")
p["diff"] = p["cann"] - p["glm"]
p["diff_pct"] = 100 * p["diff"] / p["glm"]
print(p.to_string(float_format=lambda x: f"{x:.6f}"))
print("\nMean by variant/model:")
print(r.groupby(["variant","model"])[["deviance","gini","O_over_E"]].agg(["mean","std"]).to_string(float_format=lambda x: f"{x:.6f}"))
r.to_csv(a.out / "diagnostic_glm_vs_cann_test.csv", index=False)

