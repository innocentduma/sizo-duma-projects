import argparse, sys, time, csv, contextlib
from pathlib import Path
import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
CATS = ["rateclass", "mileage_missing", "policy_month"]
LEVELS = {"rateclass": list("12345 6789".replace(" ", "")), "mileage_missing": ["0", "1"],
          "policy_month": [f"{m:02d}" for m in range(1, 13)]}

def args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--zip", default=None)
    a = ap.parse_args()
    a.out = ROOT / ("outputs_smoke" if a.smoke else "outputs")
    a.work = a.out / "work"
    a.work.mkdir(parents=True, exist_ok=True)
    return a

def features(variant):
    f = list(CFG["factors"])
    return [c for c in f if c not in ("ann_miles", "mileage_missing")] if variant == "no_mileage" else f

def load(a):
    d = pd.read_pickle(a.work / "prepared.pkl")
    s = np.load(a.work / "splits.npz")
    return d, s

def split(s, seed):
    return s[f"fit_{seed}"], s[f"val_{seed}"], s[f"test_{seed}"]

def impute(d, train_idx):
    """Mileage median is learned on TRAIN rows only."""
    med = float(np.nanmedian(d.ann_miles.to_numpy()[train_idx]))
    return d.assign(ann_miles=d.ann_miles.fillna(med)), med

@contextlib.contextmanager
def timed(a, script, step):
    t = time.perf_counter()
    yield
    path = a.out / "runtime.csv"
    new = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["script", "step", "seconds"])
        w.writerow([script, step, round(time.perf_counter() - t, 2)])

def check(a, name, ok, detail=""):
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}")
    with (a.out / "assertions.csv").open("a", newline="") as f:
        csv.writer(f).writerow([name, "PASS" if ok else "FAIL", detail])
    if not ok:
        raise SystemExit(f"Assertion failed: {name}")

def deviance(y, mu_count, expo):
    y, m = np.asarray(y, float), np.asarray(mu_count, float)
    t = np.where(y > 0, y * np.log(np.where(y > 0, y, 1) / m), 0.0)
    return float(2 * np.sum(t - (y - m)) / np.sum(expo))

def gini(y, mu_count, expo):
    """Exposure-weighted Gini of claims, ordered by predicted frequency; ties pooled."""
    g = pd.DataFrame({"r": np.round(mu_count / expo, 12), "y": y, "e": expo}).groupby("r")[["y", "e"]].sum()
    cx = np.r_[0, g.e.cumsum() / g.e.sum()]
    cy = np.r_[0, g.y.cumsum() / g.y.sum()]
    return float(1 - np.sum((cx[1:] - cx[:-1]) * (cy[1:] + cy[:-1])))
