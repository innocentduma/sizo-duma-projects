# GLM vs CANN vs ANAM: Massachusetts PAYD liability claim frequency

Author: Innocent Sizo Duma. Full run on Windows, Python 3.12, CPU, 27 Dec 2026. Locked specification in `config.yaml`; changing a value after seeing results is a sensitivity, not a re-specification.

## Executive conclusion

- Mileage dominates model choice. Removing mileage worsens GLM deviance from 0.35076 to 0.35430 and drops Gini from 0.2433 to 0.1960.
- ANAM matches GLM deviance in the main variant (0.35076 vs 0.35076) with monotone, filing-ready shape functions.
- CANN has the lowest mean deviance (0.35063) and highest Gini (0.24428), a small gain concentrated in seeds where the network learned.
- Calibration-in-the-large stability favours GLM: O/E std 0.0030, vs CANN 0.0100 and ANAM 0.0159 across 5 seeds.
- Recommendation: GLM or ANAM for a filed tariff, with recalibration of the base rate; CANN as a diagnostic for interactions, not as the filed model without stability controls.

## Data reconciliation

| step | rows | exposure | claims | note |
|---|---|---|---|---|
| source | 3,603,863 | 3,126,608 | 173,289 |  |
| dropped: unmapped territory | -5,513 | -4,784 | -312 | tgroup missing |
| claims removed by cap | 0 | 0 | -1,003 | 619 rows capped at 4 |
| model data | 3,598,350 | 3,121,824 | 171,974 | 22238 mileages capped; 956 rows with exposure > 1 kept |

Model data: 3,598,350 rows, 3,121,824 exposure, 171,974 claims after dropping 5,513 unmapped-territory rows and capping claim count at 4 (619 rows, 1,003 claims removed). 22,238 mileages capped at 40,000; 956 rows with exposure above 1 kept.

## Validation design

5 seeds (42-46), 80/20 train/test split stratified on any claim, 10% of train as validation for early stopping only. Same splits for GLM, CANN and ANAM. Two pre-registered variants: main (with mileage) and no_mileage sensitivity. Metrics in locked order: Poisson deviance per car-year, Gini, calibration deciles, calibration-in-the-large, stability.

## Results: mean and std over 5 seeds

| variant | model | dev_mean | dev_std | gini_mean | gini_std | oe_mean | oe_std |
|---|---|---|---|---|---|---|---|
| main | anam | 0.35076 | 0.00099 | 0.24319 | 0.00132 | 0.99933 | 0.01588 |
| main | cann | 0.35063 | 0.00101 | 0.24428 | 0.00086 | 1.00061 | 0.01000 |
| main | glm | 0.35076 | 0.00098 | 0.24326 | 0.00178 | 1.00091 | 0.00303 |
| no_mileage | anam | 0.35435 | 0.00111 | 0.19570 | 0.00212 | 0.99598 | 0.00834 |
| no_mileage | cann | 0.35430 | 0.00111 | 0.19596 | 0.00246 | 0.99823 | 0.00613 |
| no_mileage | glm | 0.35430 | 0.00111 | 0.19598 | 0.00246 | 1.00089 | 0.00308 |

## Results by seed

| variant | seed | model | poisson_deviance | gini | observed_over_expected |
|---|---|---|---|---|---|
| main | 42 | glm | 0.35218 | 0.24452 | 1.00543 |
| main | 42 | cann | 0.35218 | 0.24452 | 1.00543 |
| main | 42 | anam | 0.35225 | 0.24404 | 1.01798 |
| main | 43 | glm | 0.35032 | 0.24194 | 1.00076 |
| main | 43 | cann | 0.35013 | 0.24377 | 1.00535 |
| main | 43 | anam | 0.35031 | 0.24201 | 1.01468 |
| main | 44 | glm | 0.34998 | 0.24555 | 0.99835 |
| main | 44 | cann | 0.34998 | 0.24553 | 1.00045 |
| main | 44 | anam | 0.35004 | 0.24477 | 0.98378 |
| main | 45 | glm | 0.35135 | 0.24126 | 1.00201 |
| main | 45 | cann | 0.35112 | 0.24324 | 1.00835 |
| main | 45 | anam | 0.35129 | 0.24170 | 0.98758 |
| main | 46 | glm | 0.34996 | 0.24301 | 0.99799 |
| main | 46 | cann | 0.34976 | 0.24436 | 0.98346 |
| main | 46 | anam | 0.34991 | 0.24346 | 0.99261 |
| no_mileage | 42 | glm | 0.35598 | 0.19522 | 1.00534 |
| no_mileage | 42 | cann | 0.35598 | 0.19522 | 1.00534 |
| no_mileage | 42 | anam | 0.35605 | 0.19479 | 1.00311 |
| no_mileage | 43 | glm | 0.35368 | 0.19785 | 1.00091 |
| no_mileage | 43 | cann | 0.35368 | 0.19781 | 0.99975 |
| no_mileage | 43 | anam | 0.35374 | 0.19758 | 0.99626 |
| no_mileage | 44 | glm | 0.35340 | 0.19905 | 0.99850 |
| no_mileage | 44 | cann | 0.35341 | 0.19907 | 0.99341 |
| no_mileage | 44 | anam | 0.35348 | 0.19821 | 0.98444 |
| no_mileage | 45 | glm | 0.35489 | 0.19292 | 1.00211 |
| no_mileage | 45 | cann | 0.35489 | 0.19292 | 1.00211 |
| no_mileage | 45 | anam | 0.35491 | 0.19317 | 1.00458 |
| no_mileage | 46 | glm | 0.35354 | 0.19488 | 0.99757 |
| no_mileage | 46 | cann | 0.35354 | 0.19481 | 0.99056 |
| no_mileage | 46 | anam | 0.35356 | 0.19474 | 0.99149 |

## CANN correction stability

| variant | seed | mean | sd | min | p01 | p05 | p50 | p95 | p99 | max | share_within_2pct |
|---|---|---|---|---|---|---|---|---|---|---|---|
| main | 42 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| main | 43 | 0.992 | 0.056 | 0.743 | 0.770 | 0.867 | 1.009 | 1.051 | 1.062 | 1.068 | 0.484 |
| main | 44 | 0.998 | 0.001 | 0.995 | 0.996 | 0.997 | 0.998 | 0.999 | 0.999 | 1.000 | 1.000 |
| main | 45 | 0.989 | 0.080 | 0.685 | 0.704 | 0.838 | 0.991 | 1.125 | 1.129 | 1.130 | 0.335 |
| main | 46 | 1.011 | 0.060 | 0.795 | 0.833 | 0.876 | 1.030 | 1.093 | 1.102 | 1.104 | 0.164 |
| no_mileage | 42 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| no_mileage | 43 | 1.001 | 0.002 | 0.994 | 0.996 | 0.998 | 1.002 | 1.004 | 1.004 | 1.005 | 1.000 |
| no_mileage | 44 | 1.005 | 0.001 | 1.004 | 1.004 | 1.004 | 1.005 | 1.006 | 1.006 | 1.007 | 1.000 |
| no_mileage | 45 | 1.000 | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| no_mileage | 46 | 1.009 | 0.008 | 0.992 | 0.995 | 0.996 | 1.008 | 1.021 | 1.024 | 1.026 | 0.910 |

Seed 42 main and seeds 42/45 no_mileage have correction exactly 1.0: early stopping restored the zero-initialised network, so CANN equals GLM. Seeds 43/45/46 main have large corrections and small deviance gains. Interaction diagnostics are proposals only; no interaction was added automatically.

## ANAM mileage shape

| level | mean | std |
|---|---|---|
| 0 | 0.363 | 0.008 |
| 2,500 | 0.629 | 0.014 |
| 5,000 | 0.778 | 0.025 |
| 7,500 | 0.892 | 0.009 |
| 10,000 | 1.012 | 0.008 |
| 12,500 | 1.111 | 0.015 |
| 15,000 | 1.184 | 0.010 |
| 17,500 | 1.266 | 0.028 |
| 20,000 | 1.371 | 0.060 |
| 22,500 | 1.426 | 0.067 |
| 25,000 | 1.445 | 0.060 |
| 27,500 | 1.545 | 0.072 |
| 30,000 | 1.552 | 0.074 |
| 32,500 | 1.562 | 0.070 |
| 35,000 | 1.562 | 0.070 |
| 37,500 | 1.562 | 0.070 |
| 40,000 | 1.563 | 0.070 |

Monotone, concave and saturating above about 30,000 miles. Plots in `outputs/plots/`.

## Calibration deciles, mean O/E over seeds

| variant | model | decile | o_over_e |
|---|---|---|---|
| main | anam | 1 | 0.962 |
| main | anam | 2 | 1.000 |
| main | anam | 3 | 1.025 |
| main | anam | 4 | 1.000 |
| main | anam | 5 | 1.004 |
| main | anam | 6 | 0.983 |
| main | anam | 7 | 0.996 |
| main | anam | 8 | 1.009 |
| main | anam | 9 | 0.991 |
| main | anam | 10 | 1.006 |
| main | cann | 1 | 1.013 |
| main | cann | 2 | 1.013 |
| main | cann | 3 | 1.030 |
| main | cann | 4 | 1.002 |
| main | cann | 5 | 1.000 |
| main | cann | 6 | 0.987 |
| main | cann | 7 | 0.979 |
| main | cann | 8 | 1.013 |
| main | cann | 9 | 0.988 |
| main | cann | 10 | 1.003 |
| main | glm | 1 | 0.971 |
| main | glm | 2 | 1.011 |
| main | glm | 3 | 1.029 |
| main | glm | 4 | 1.007 |
| main | glm | 5 | 0.999 |
| main | glm | 6 | 1.000 |
| main | glm | 7 | 0.981 |
| main | glm | 8 | 1.024 |
| main | glm | 9 | 0.983 |
| main | glm | 10 | 1.003 |
| no_mileage | anam | 1 | 1.011 |
| no_mileage | anam | 2 | 0.994 |
| no_mileage | anam | 3 | 0.991 |
| no_mileage | anam | 4 | 0.974 |
| no_mileage | anam | 5 | 0.965 |
| no_mileage | anam | 6 | 0.988 |
| no_mileage | anam | 7 | 1.006 |
| no_mileage | anam | 8 | 1.022 |
| no_mileage | anam | 9 | 1.007 |
| no_mileage | anam | 10 | 0.993 |
| no_mileage | cann | 1 | 0.997 |
| no_mileage | cann | 2 | 1.009 |
| no_mileage | cann | 3 | 1.006 |
| no_mileage | cann | 4 | 0.978 |
| no_mileage | cann | 5 | 0.971 |
| no_mileage | cann | 6 | 0.989 |
| no_mileage | cann | 7 | 1.006 |
| no_mileage | cann | 8 | 1.012 |
| no_mileage | cann | 9 | 1.006 |
| no_mileage | cann | 10 | 1.000 |
| no_mileage | glm | 1 | 1.004 |
| no_mileage | glm | 2 | 1.013 |
| no_mileage | glm | 3 | 1.010 |
| no_mileage | glm | 4 | 0.982 |
| no_mileage | glm | 5 | 0.975 |
| no_mileage | glm | 6 | 0.991 |
| no_mileage | glm | 7 | 1.008 |
| no_mileage | glm | 8 | 1.013 |
| no_mileage | glm | 9 | 1.007 |
| no_mileage | glm | 10 | 1.001 |

## Assertions

88 PASS, 0 FAIL in `outputs/assertions.csv`, including GLM balance, CANN with NN=0 equals GLM, ANAM exposure offset, monotonicity and f_j reconstruction.

## Gates not opened

- Stage 2 severity: not approved. This is frequency only, no pure premium.
- Fairness aggregation: not approved. Self-test passed, portfolio not touched.
- Price optimisation / KIPS: not identifiable from this data. Self-test passed only.
- Interactions: none approved. Proposed tgroup x ann_miles is supported by actuarialnam; rateclass interactions are monotone x categorical and are not.

## Limitations

See README deviations 1-11. In particular: one policy year, no out-of-time test; splits by vehicle-policy row, same vehicle may appear in train and test; mileage may carry hindsight, hence no_mileage sensitivity; mileage_missing and policy_month require review before filing; amounts USD; claim cap at 4 removes 1,003 claims; unmapped territory drop removes 312 claims.

## Reproducibility

Scripts 01-07 in `scripts/`, locked `config.yaml`, outputs in `outputs/`. Smoke outputs are not results and are not quoted here.
