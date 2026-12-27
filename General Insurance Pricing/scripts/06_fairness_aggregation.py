"""Hansen, Weber & Wuthrich (arXiv:2610.32614): classification, aggregation, balanced transfers.
Squared-error risk inadequacy; minimum-inadequacy transfer for a protected-group target (Thm 4.1)."""
import numpy as np, pandas as pd
from common import *

def aggregate(pi, w, c, m):
    q = np.bincount(c, w, m) / w.sum()
    rbar = np.bincount(c, w * pi, m) / np.bincount(c, w, m)
    return q, rbar

def min_inadequacy_premiums(q, rbar, Q, mu_d, target):
    """min sum q (p - rbar)^2  s.t.  Q p - mu_d = target  and  q'p = q'rbar (balance)."""
    A = np.vstack([Q, q]); b = np.r_[mu_d + target, q @ rbar]
    W = np.diag(1 / np.sqrt(q))
    z, *_ = np.linalg.lstsq(A @ W, b - A @ rbar, rcond=None)
    p = rbar + W @ z
    if not np.allclose(A @ p, b, atol=1e-8):
        raise ValueError("Target not attainable with class-level transfers (condition 4.1 fails).")
    return p

def tariff_report(pi, w, c, grp, target_neutral=True):
    m, k = c.max() + 1, grp.max() + 1
    q, rbar = aggregate(pi, w, c, m)
    Q = np.array([np.bincount(c[grp == g], w[grp == g], m) / w[grp == g].sum() for g in range(k)])
    mu_d = np.array([np.average(pi[grp == g], weights=w[grp == g]) for g in range(k)])
    rho = np.array([w[grp == g].sum() for g in range(k)]) / w.sum()
    b = q @ rbar - np.average(pi, weights=w)
    p = min_inadequacy_premiums(q, rbar, Q, mu_d, np.full(k, b)) if target_neutral else rbar
    eta = np.array([[w[(c == j) & (grp == g)].sum() / w[c == j].sum() for g in range(k)] for j in range(m)])
    gamma = 2 * np.sum(q * ((eta - rho) ** 2).sum(1))
    return {"class_premium": p, "transfer": p - rbar, "balance": float(q @ (p - rbar)),
            "risk_inadequacy": float(np.average((p[c] - pi) ** 2, weights=w)),
            "group_effect_before": Q @ rbar - mu_d, "group_effect_after": Q @ p - mu_d,
            "inferential_gamma": float(gamma), "class_composition": eta}

def avar(losses, level=0.99):
    x = np.sort(losses)
    return float(x[int(np.floor(level * len(x))):].mean())

def self_test(a):
    rng = np.random.default_rng(1)
    pi = rng.uniform(1, 3, 400); w = rng.uniform(.2, 1, 400); c = rng.integers(0, 3, 400); g = rng.integers(0, 2, 400)
    r = tariff_report(pi, w, c, g)
    check(a, "fairness toy: transfers balance", abs(r["balance"]) < 1e-10)
    check(a, "fairness toy: group neutral", np.ptp(r["group_effect_after"]) < 1e-8)
    before = tariff_report(pi, w, c, g, False)["risk_inadequacy"]
    check(a, "fairness toy: Pythagorean cost", abs(r["risk_inadequacy"] - before - np.average(r["transfer"][c] ** 2, weights=w)) < 1e-10)

if __name__ == "__main__":
    a = args(); F = CFG["fairness"]
    with timed(a, "06", "self_test_and_gate"):
        self_test(a)
        need = ["protected_attribute", "classification", "aggregation", "transfer_target", "flat_severity"]
        if not (F["approved"] and all(F[k] is not None for k in need)):
            pd.DataFrame([["NOT RUN", "awaiting confirmation of: " + ", ".join(need)]], columns=["status", "reason"]).to_csv(a.out / "fairness_bridge.csv", index=False)
            print("STOP: fairness aggregation choices are not approved. Self-test passed; portfolio not touched.")
        else:
            d, s = load(a)
            pi = np.load(a.work / "anam_main_42.npy") * float(F["flat_severity"])
            w = d.exposure.to_numpy(float)
            age = d.rateclass.map(lambda r: 1 if r == "2" else 2 if r in "6789" else 0).to_numpy()
            if F["protected_attribute"] != "rateclass_age_group" or F["aggregation"] != "portfolio_mean" or F["transfer_target"] != "group_neutral":
                raise SystemExit("Only rateclass_age_group / portfolio_mean / group_neutral is implemented.")
            band = pd.cut(d.ann_miles, [0, 7500, 12500, 17500, 40000], include_lowest=True).astype(str)
            key = {"tgroup": d.tgroup.astype(str), "tgroup_x_mileage_band": d.tgroup.astype(str) + "|" + band}[F["classification"]]
            c, names = pd.factorize(key)
            r = tariff_report(pi, w, c, age)
            rng = np.random.default_rng(42)
            income = float(np.sum(w * r["class_premium"][c]))
            # Poisson claims at a FLAT severity: a capital proxy that omits severity and parameter risk
            lam = float(np.sum(w * pi) / F["flat_severity"])
            capital = avar(rng.poisson(lam, 100000) * F["flat_severity"] - income)
            out = [["class_premium", str(n), v, v - t] for n, v, t in zip(names, r["class_premium"], r["transfer"])]
            for i, g in enumerate(["Other adults and business", "Senior", "Under 3 years experience"]):
                share = np.average(pi[age == i], weights=w[age == i])
                out.append(["group_effect_USD", g, r["group_effect_after"][i], r["group_effect_before"][i]])
                out.append(["group_effect_pct", g, 100 * r["group_effect_after"][i] / share, 100 * r["group_effect_before"][i] / share])
            moved = float(np.sum(w * np.maximum(r["transfer"][c], 0)))
            out += [["cross_subsidy_USD", "surcharges = rebates", moved, np.nan], ["cross_subsidy_pct_premium", "", 100 * moved / income, np.nan],
                    ["risk_inadequacy", "", r["risk_inadequacy"], np.nan], ["premium_income", "", income, np.nan],
                    ["capital_proxy_AVaR99", "net aggregate shortfall", capital, np.nan], ["inferential_gamma", "", r["inferential_gamma"], np.nan]]
            pd.DataFrame(out, columns=["measure", "item", "value", "before_transfer"]).to_csv(a.out / "fairness_bridge.csv", index=False)
            pd.DataFrame(r["class_composition"], index=names, columns=["other", "senior", "under3y"]).to_csv(a.out / "fairness_class_composition.csv")
