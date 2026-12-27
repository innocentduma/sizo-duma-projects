"""C) ANAM (Laub, Pho, Wong) using the authors' actuarialnam package."""
import numpy as np, pandas as pd, torch, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from actuarialnam import ANAM
from actuarialnam.model import interaction_supported
from common import *

a = args(); d, s = load(a); C = CFG["anam"]
torch.set_num_threads(CFG["torch_threads"])
epochs = CFG["smoke"]["max_epochs"] if a.smoke else C["max_epochs"]
bs = CFG["smoke"]["batch_size"] if a.smoke else C["batch_size"]
approved = [tuple(p) for p in CFG["interactions"]["approved"]]
if len(approved) > CFG["interactions"]["max"]:
    raise SystemExit("More than 5 interactions approved.")
kind = lambda f: {"type": "categorical" if f in CATS else "continuous",
                  "monotonicity": None if CFG["factors"][f]["monotone"] == "none" else CFG["factors"][f]["monotone"]}
for i, j in approved:
    if not interaction_supported(kind(i), kind(j)):
        raise SystemExit(f"Interaction ({i},{j}) pairs a monotone and a categorical factor; actuarialnam cannot "
                         "fit it. Not relaxing monotonicity: remove it or approve a custom lattice.")

def breakpoints(model, name):
    """Exact kinks of calibrator(10/20 points) composed with the lattice, in raw units."""
    sub = model.module_.main_subnets[name]
    cal = next(iter(sub.calibrators.values()))
    xs = cal.keypoints.double().numpy(); ys = cal.keypoint_outputs.detach().double().numpy()
    pts = list(xs)
    for i in range(len(xs) - 1):
        for v in range(sub.num_vertices):   # includes the clip points 0 and M-1
            if (ys[i] - v) * (ys[i + 1] - v) < 0:
                pts.append(xs[i] + (v - ys[i]) / (ys[i + 1] - ys[i]) * (xs[i + 1] - xs[i]))
    sc = model.scalers_[name]
    return np.unique(np.array(pts) * sc.scale_[0] + sc.mean_[0])

tables = []
for variant in CFG["validation"]["variants"]:
    feats = features(variant)
    mono = {f: "increasing" for f in feats if CFG["factors"][f]["monotone"] == "increasing"}
    pairs = [p for p in approved if set(p) <= set(feats)]
    for seed in CFG["validation"]["seeds"]:
        with timed(a, "04", f"{variant}_{seed}"):
            fit, val, test = split(s, seed)
            tr = np.r_[fit, val]
            dd, med = impute(d, tr)
            X = dd[feats + ["exposure"]]
            m = ANAM(distribution="poisson", features=feats, interactions=pairs, categorical=[f for f in feats if f in CATS],
                     monotone=mono, smoothness=C["smoothness"], marginal_clarity=C["marginal_clarity"], exposure="exposure",
                     num_layers=C["num_layers"], num_neurons=C["num_neurons"], num_vertices=C["num_vertices"],
                     num_keypoints=C["num_keypoints"])
            m.fit(X.iloc[fit], dd.y.iloc[fit], X_val=X.iloc[val], y_val=dd.y.iloc[val], epochs=epochs, batch_size=bs,
                  lr=C["lr"], patience=C["patience"], random_state=seed, verbose=False)
            pred = np.concatenate([m.predict(X.iloc[i:i + 500000]) for i in range(0, len(X), 500000)]).astype(float)
            np.save(a.work / f"anam_{variant}_{seed}.npy", pred / X.exposure.to_numpy())

            probe = X.iloc[test[:2000]]
            p1, p2 = m.predict(probe), m.predict(probe.assign(exposure=probe.exposure * 2))
            check(a, f"ANAM exposure offset {variant} {seed}", "exposure" not in m.feature_names_ and np.allclose(p2, 2 * p1, rtol=1e-5))

            # ---- filing tables: centred on the training sample mean (identifiability, eq. 12)
            comp = m.predict_components(X.iloc[tr]).astype(float)
            bias = comp.bias.iloc[0]
            terms = list(m.feature_names_) + [f"{i}_{j}" for i, j in pairs]
            means = comp[terms].mean()
            bias_c = bias + means.sum()
            tab = {}
            for f in feats:
                if f in CATS:
                    lv = np.array(sorted(X[f].iloc[tr].unique()), dtype=object)
                elif f == "tgroup":
                    lv = np.arange(1.0, 7.0)
                else:
                    lv = breakpoints(m, f)
                base = {c: [X[c].iloc[0]] * len(lv) for c in feats}; base[f] = lv
                v = m.predict_components(pd.DataFrame(base).assign(exposure=1.0))[f].to_numpy(float) - means[f]
                tab[f] = (lv, v)
                tables += [[variant, seed, f, str(x), val_, float(np.exp(val_))] for x, val_ in zip(lv, v)]
                if f in mono:
                    grid = np.linspace(float(X[f].iloc[tr].min()), float(X[f].iloc[tr].max()), 2001)
                    base = {c: [X[c].iloc[0]] * len(grid) for c in feats}; base[f] = grid
                    g = m.predict_components(pd.DataFrame(base).assign(exposure=1.0))[f].to_numpy(float)
                    worst = float(np.diff(g).min())
                    check(a, f"ANAM monotone {f} {variant} {seed}", worst >= -1e-7, f"min step {worst:.2e}")
            tables.append([variant, seed, "_base_rate", "", float(bias_c), float(np.exp(bias_c))])

            # ---- reconstruction from the exported tables only
            if not pairs:
                eta = bias_c + np.log(probe.exposure.to_numpy(float))
                for f, (lv, v) in tab.items():
                    if f in CATS:
                        eta += probe[f].map(dict(zip(lv, v))).to_numpy(float)
                    else:
                        eta += np.interp(probe[f].to_numpy(float), np.asarray(lv, float), v)
                err = float(np.abs(np.exp(eta) - m.predict(probe)).max())
                check(a, f"ANAM f_j tables reconstruct prediction {variant} {seed}", err < 1e-6, f"max error {err:.1e}")
            else:
                c = m.predict_components(probe)
                err = float(np.abs(np.exp(c.sum(axis=1).to_numpy()) - m.predict(probe)).max())
                check(a, f"ANAM terms reconstruct prediction {variant} {seed}", err < 1e-6, f"max error {err:.1e}")
                for i, j in pairs:
                    ga, gb, h = m.effect(i, j)
                    pd.DataFrame(h - means[f"{i}_{j}"], index=ga, columns=gb).to_csv(a.out / f"anam_interaction_{i}_{j}_{variant}_{seed}.csv")

t = pd.DataFrame(tables, columns=["variant", "seed", "factor", "level", "log_effect", "relativity"])
t.to_csv(a.out / "anam_shape_functions.csv", index=False)
(a.out / "plots").mkdir(exist_ok=True)
for (variant, f), g in t[t.factor != "_base_rate"].groupby(["variant", "factor"]):
    fig, ax = plt.subplots(figsize=(7, 4))
    for seed, h in g.groupby("seed"):
        if f == "ann_miles":
            ax.plot(h.level.astype(float), h.relativity, label=seed)
        else:
            ax.plot(h.level.astype(str), h.relativity, marker="o", label=seed)
    ax.set(title=f"{f} ({variant})", xlabel=f, ylabel="relativity exp(f_j)"); ax.legend(title="seed")
    fig.tight_layout(); fig.savefig(a.out / "plots" / f"{variant}_{f}.png", dpi=110); plt.close(fig)
print("ANAM done")
