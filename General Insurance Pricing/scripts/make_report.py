import pandas as pd
from pathlib import Path
R = Path("."); O = R / "outputs"
m = pd.read_csv(O / "metrics_by_split.csv")
rec = pd.read_csv(O / "reconciliation_bridge.csv")
corr = pd.read_csv(O / "cann_correction.csv")
stab = pd.read_csv(O / "stability_relativities.csv")
cal = pd.read_csv(O / "calibration_deciles.csv")
ass = pd.read_csv(O / "assertions.csv")

summ = m.groupby(["variant","model"]).agg(
    dev_mean=("poisson_deviance","mean"), dev_std=("poisson_deviance","std"),
    gini_mean=("gini","mean"), gini_std=("gini","std"),
    oe_mean=("observed_over_expected","mean"), oe_std=("observed_over_expected","std")).reset_index()

def md(df, cols, fmt):
    out = ["| " + " | ".join(cols) + " |", "|" + "---|"*len(cols)]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(fmt(c, r[c]) for c in cols) + " |")
    return "\n".join(out)

lines = []
lines.append("# GLM vs CANN vs ANAM: Massachusetts PAYD liability claim frequency\n")
lines.append("Author: Innocent Sizo Duma. Full run on Windows, Python 3.12, CPU, 27 Dec 2026. "
             "Locked specification in `config.yaml`; changing a value after seeing results is a sensitivity, not a re-specification.\n")
lines.append("## Executive conclusion\n")
lines.append("- Mileage dominates model choice. Removing mileage worsens GLM deviance from 0.35076 to 0.35430 and drops Gini from 0.2433 to 0.1960.\n"
             "- ANAM matches GLM deviance in the main variant (0.35076 vs 0.35076) with monotone, filing-ready shape functions.\n"
             "- CANN has the lowest mean deviance (0.35063) and highest Gini (0.24428), a small gain concentrated in seeds where the network learned.\n"
             "- Calibration-in-the-large stability favours GLM: O/E std 0.0030, vs CANN 0.0100 and ANAM 0.0159 across 5 seeds.\n"
             "- Recommendation: GLM or ANAM for a filed tariff, with recalibration of the base rate; CANN as a diagnostic for interactions, not as the filed model without stability controls.\n")
lines.append("## Data reconciliation\n")
lines.append(md(rec, list(rec.columns), lambda c,v: f"{v:,.0f}" if c in ("rows","exposure","claims") and pd.notna(v) else ("" if pd.isna(v) else str(v))))
lines.append("\nModel data: 3,598,350 rows, 3,121,824 exposure, 171,974 claims after dropping 5,513 unmapped-territory rows and capping claim count at 4 (619 rows, 1,003 claims removed). "
             "22,238 mileages capped at 40,000; 956 rows with exposure above 1 kept.\n")
lines.append("## Validation design\n")
lines.append("5 seeds (42-46), 80/20 train/test split stratified on any claim, 10% of train as validation for early stopping only. "
             "Same splits for GLM, CANN and ANAM. Two pre-registered variants: main (with mileage) and no_mileage sensitivity. "
             "Metrics in locked order: Poisson deviance per car-year, Gini, calibration deciles, calibration-in-the-large, stability.\n")
lines.append("## Results: mean and std over 5 seeds\n")
lines.append(md(summ, list(summ.columns), lambda c,v: f"{v:.5f}" if isinstance(v,float) else str(v)))
lines.append("\n## Results by seed\n")
lines.append(md(m, list(m.columns), lambda c,v: f"{v:.5f}" if isinstance(v,float) else str(v)))
lines.append("\n## CANN correction stability\n")
lines.append(md(corr, list(corr.columns), lambda c,v: f"{v:.3f}" if isinstance(v,float) else str(v)))
lines.append("\nSeed 42 main and seeds 42/45 no_mileage have correction exactly 1.0: early stopping restored the zero-initialised network, so CANN equals GLM. "
             "Seeds 43/45/46 main have large corrections and small deviance gains. Interaction diagnostics are proposals only; no interaction was added automatically.\n")
miles = stab[(stab.variant=="main") & (stab.model=="anam") & (stab.factor=="ann_miles")].copy()
miles["level"] = miles["level"].astype(float); miles = miles.sort_values("level")
lines.append("## ANAM mileage shape\n")
lines.append(md(miles[["level","mean","std"]], ["level","mean","std"], lambda c,v: f"{v:,.0f}" if c=="level" else f"{v:.3f}"))
lines.append("\nMonotone, concave and saturating above about 30,000 miles. Plots in `outputs/plots/`.\n")
calg = cal.groupby(["variant","model","decile"])["o_over_e"].mean().reset_index()
lines.append("## Calibration deciles, mean O/E over seeds\n")
lines.append(md(calg, list(calg.columns), lambda c,v: f"{v:.3f}" if isinstance(v,float) else str(v)))
lines.append("\n## Assertions\n")
lines.append(f"{(ass.result=='PASS').sum()} PASS, {(ass.result=='FAIL').sum()} FAIL in `outputs/assertions.csv`, including GLM balance, "
             "CANN with NN=0 equals GLM, ANAM exposure offset, monotonicity and f_j reconstruction.\n")
lines.append("## Gates not opened\n")
lines.append("- Stage 2 severity: not approved. This is frequency only, no pure premium.\n"
             "- Fairness aggregation: not approved. Self-test passed, portfolio not touched.\n"
             "- Price optimisation / KIPS: not identifiable from this data. Self-test passed only.\n"
             "- Interactions: none approved. Proposed tgroup x ann_miles is supported by actuarialnam; rateclass interactions are monotone x categorical and are not.\n")
lines.append("## Limitations\n")
lines.append("See README deviations 1-11. In particular: one policy year, no out-of-time test; splits by vehicle-policy row, same vehicle may appear in train and test; "
             "mileage may carry hindsight, hence no_mileage sensitivity; mileage_missing and policy_month require review before filing; amounts USD; "
             "claim cap at 4 removes 1,003 claims; unmapped territory drop removes 312 claims.\n")
lines.append("## Reproducibility\n")
lines.append("Scripts 01-07 in `scripts/`, locked `config.yaml`, outputs in `outputs/`. Smoke outputs are not results and are not quoted here.\n")
(R / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")
print("Wrote REPORT.md", (R/"REPORT.md").stat().st_size, "bytes")
