# GLM vs CANN vs ANAM on PAYD Massachusetts claim frequency

Status: **full run completed on Windows, Python 3.12, CPU, 27 Dec 2026.** See REPORT.md for results. Smoke outputs prove the code runs; their numbers are not results and are not quoted.

## Setup (PowerShell)
Put `General_Insurance_Scripts_Corrected.zip` in this folder (or pass `--zip <path>`).

    conda activate Mlondi312
    python --version          # must be 3.12 or later (actuarialnam)
    pip install -r requirements.txt

If Mlondi is older than 3.12: `conda create -n Mlondi312 python=3.12` and activate that instead.

## Run 01 to 07
PowerShell 5.1 turns Python's stderr into NativeCommandError when redirected inside PowerShell.
Redirect inside cmd instead, then test the exit code:

    New-Item -ItemType Directory -Force logs | Out-Null
    function Run($script, $flags) {
        cmd /c "python scripts\$script.py $flags > logs\$script.log 2>&1"
        Get-Content "logs\$script.log" -Tail 8
        if ($LASTEXITCODE -ne 0) { throw "$script failed, see logs\$script.log" }
    }
    Run 00_check_env ""
    $all = "01_load_data","02_glm_baseline","03_cann","04_anam","05_validate_stability_calibration","06_fairness_aggregation","07_offpolicy_kips"
    foreach ($s in $all) { Run $s "--smoke" }     # smoke test first
    foreach ($s in $all) { Run $s "" }            # full run, writes outputs\

Run in order. Always start at 01 (it resets the assertion and runtime logs).

## Outputs
reconciliation_bridge.csv, split_totals.csv, assertions.csv, runtime.csv, metrics_by_split.csv,
metrics_summary.csv, calibration_deciles.csv, stability_relativities.csv, glm_relativities.csv,
cann_correction.csv, cann_interaction_diagnostics.csv, anam_shape_functions.csv, plots/,
fairness_bridge.csv, kips_diagnostics.csv.

Filing rule for ANAM: rate = base_rate x product of relativities. For ann_miles, interpolate
**log_effect** linearly between listed mileages (flat beyond the ends). Missing mileage takes the
training-median mileage plus the mileage_missing relativity.

## Metric definitions (locked)
- Poisson deviance per car-year on held-out rows.
- Gini: claims against exposure, rows ordered by predicted frequency, ties pooled.
- Deciles: equal exposure by predicted frequency. Calibration-in-the-large: observed / expected.

## Deviations and limitations
1. `actuarialnam` 0.4.0 projects one-dimensional lattices with pool-adjacent-violators, not Dykstra
   (paper, Algorithm 1). Both target the same least-squares projection; PAVA is exact.
2. Its monotone terms use a calibrator plus lattice; categorical factors use one value per level
   (equivalent to one-hot plus a linear unit). Smoothness penalises both continuous inputs, incl. tgroup.
3. It cannot fit monotone x categorical interactions.
4. CANN is not constrained to be monotone. Its interaction diagnostic is NID on first-layer weights.
5. No driver age, vehicle age, price, conversion or retention data: no U-shaped factor, no price optimisation.
6. Splits are by vehicle-policy row. The same vehicle can appear in train and test under two policies,
   because vin is not in the modelling file. Adding a vin hash upstream would fix this.
7. One policy year (2006): no out-of-time test. Some rows have exposure above 1 (kept).
8. Mileage may carry hindsight (inspection dates unknown). `no_mileage` is the pre-registered sensitivity.
9. Not blind: exploratory GLMs on this data during cleaning had already shown that mileage lowers deviance.
10. Capital proxy in 06 is Poisson claim counts at a flat severity: no severity or parameter risk.
11. Amounts are USD.

