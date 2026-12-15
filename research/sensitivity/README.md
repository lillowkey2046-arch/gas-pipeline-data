# Sensitivity to measurement changes

We used the two methods highlighted in the original benchmark, after the original scores were known. The [design](plan.md) defines the 15 perturbation levels, controls, seeds and aggregation. All fits use the original 944 training cases. Only validation inputs are perturbed. Each row reuses the same 200 cases from five validation segments. No test scores or training choices are changed.

| Validation scenario | 1-NN accuracy | GRU accuracy | 1-NN macro F1 | GRU macro F1 |
|---|---:|---:|---:|---:|
| Clean | 96.0% | 93.5% | 0.960 | 0.935 |
| Round to 1 kPa | 92.0% | 66.0% | 0.919 | 0.604 |
| Gaussian noise, SD 1 kPa | 48.5% | 40.6% | 0.463 | 0.379 |
| Remove 10 channels | 78.3% | 82.4% | 0.784 | 0.830 |
| One sample per 5 s | 95.0% | 87.7% | 0.950 | 0.875 |

The examples above illustrate distinct operations. Rounding both observations and the reference to a grid differs from adding independent errors to both. At 1 kPa grid spacing, 25 mm recall fell from 100% to 72% for 1-NN and from 96% to 13.3% for GRU. Recall for that class need not decrease monotonically as coarser rounding can also shift predictions into the smallest class.

[All 32 model–setting summaries](tables/summary.csv) include minima and maxima over draw means. For GRU the mean over three fitted seeds is taken within each draw. [316 individual run scores](tables/runs.csv) contain the draw seed, one-based excluded rows and SHA-256 of the predicted class indices (0–7 as unsigned bytes in validation order). These repetitions do not increase the number of independent cases. No confidence intervals or claims about actual instruments follow from this design.

The models receive no adaptation. The analysis does not cover correlated errors, field noise distributions, unknown onset or retraining under degradation. The temporal test uses offline interpolation after thinning the 1 Hz feature grid. All levels are hypothetical.

## Reproduce

Use the repository root, Python 3.12, the archived ZIP and a fresh output directory.

```sh
python3 -m pip install -r requirements.txt
python3 research/sensitivity/evaluate.py reproduced_sensitivity
diff -r research/sensitivity/tables reproduced_sensitivity
```

The [evaluation script](evaluate.py) checks every clean validation prediction against the original development table. Numerical variation across hardware or library builds may affect the neural network. Record any differences before interpreting the stress results.
