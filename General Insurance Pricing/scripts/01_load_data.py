import zipfile
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.model_selection import train_test_split
from common import *

a = args()
(a.out / "assertions.csv").write_text("name,result,detail\n")
(a.out / "runtime.csv").unlink(missing_ok=True)
with timed(a, "01", "load_prepare"):
    zp = Path(a.zip or CFG["data"]["zip_path"])
    zp = zp if zp.is_absolute() else ROOT / zp
    if not zp.exists():
        raise SystemExit(f"Data ZIP not found: {zp}. Copy it into the project root or pass --zip.")
    with zipfile.ZipFile(zp) as z, z.open(CFG["data"]["member"]) as f:
        d = pd.read_csv(f, compression="gzip", dtype={"rateclass": str, "policy_month": str, "record_id": str},
                        usecols=["record_id", "exposure", "rateclass", "tgroup", "policy_month",
                                 "ann_miles", "mileage_missing", CFG["target"]])
    d = d.rename(columns={CFG["target"]: "y"})
    bridge = [["source", len(d), d.exposure.sum(), d.y.sum(), ""]]
    check(a, "record_id unique", d.record_id.is_unique, f"{len(d):,} rows")
    check(a, "exposure positive", bool((d.exposure > 0).all()))
    if a.smoke:
        d, _ = train_test_split(d, train_size=CFG["data"]["smoke_rows"], random_state=42, stratify=d.y > 0)
        bridge.append(["smoke subsample (not a data drop)", len(d), d.exposure.sum(), d.y.sum(), "seed 42"])
    n0 = len(d)
    bad = d.tgroup.isna()
    bridge.append(["dropped: unmapped territory", -int(bad.sum()), -d.exposure[bad].sum(), -d.y[bad].sum(), "tgroup missing"])
    d = d[~bad].reset_index(drop=True)
    cap, mcap = CFG["preprocessing"]["claim_cap"], CFG["preprocessing"]["mileage_cap"]
    removed = float((d.y - d.y.clip(upper=cap)).sum())
    bridge.append(["claims removed by cap", 0, 0, -removed, f"{int((d.y > cap).sum())} rows capped at {cap}"])
    d["y"] = d.y.clip(upper=cap)
    capped_miles = int((d.ann_miles > mcap).sum())
    d["ann_miles"] = d.ann_miles.clip(upper=mcap)
    d["tgroup"] = d.tgroup.astype(float)
    d["mileage_missing"] = d.mileage_missing.astype(str)
    d["policy_month"] = d.policy_month.str.zfill(2)
    bridge.append(["model data", len(d), d.exposure.sum(), d.y.sum(),
                   f"{capped_miles} mileages capped; {int((d.exposure > 1).sum())} rows with exposure > 1 kept"])
    check(a, "no silent row drop", len(d) == n0 - int(bad.sum()), f"{len(d):,} = {n0:,} - {int(bad.sum()):,}")
    splits, rows = {}, []
    idx, flag = np.arange(len(d)), (d.y > 0).to_numpy()
    for seed in CFG["validation"]["seeds"]:
        tr, te = train_test_split(idx, test_size=CFG["validation"]["test_fraction"], random_state=seed, stratify=flag)
        fit, val = train_test_split(tr, test_size=CFG["validation"]["val_fraction_of_train"], random_state=seed, stratify=flag[tr])
        splits |= {f"fit_{seed}": fit, f"val_{seed}": val, f"test_{seed}": te}
        check(a, f"seed {seed} partitions disjoint and complete", len(np.unique(np.r_[fit, val, te])) == len(d) == len(fit) + len(val) + len(te))
        for part, ix in (("train", tr), ("test", te)):
            rows.append([seed, part, len(ix), d.exposure.to_numpy()[ix].sum(), d.y.to_numpy()[ix].sum()])
    pd.DataFrame(bridge, columns=["step", "rows", "exposure", "claims", "note"]).to_csv(a.out / "reconciliation_bridge.csv", index=False)
    pd.DataFrame(rows, columns=["seed", "partition", "rows", "exposure", "claims"]).to_csv(a.out / "split_totals.csv", index=False)
    d.to_pickle(a.work / "prepared.pkl")
    np.savez(a.work / "splits.npz", **splits)
print(pd.read_csv(a.out / "reconciliation_bridge.csv").to_string(index=False))
