# Does the result depend on immediate neighbours?

This additional 1-NN check stays inside the 944 training runs of the original 60 s task. The fixed validation and test records contribute no traces, labels or segment choices. Each of the 24 training segments becomes a query set once. The reference condition trains on the remaining 23 segments. A second condition also excludes every available segment with an index one below or above the query segment. This rule uses the nominal sequence S1–S34 and requires no engineering coordinates.

| Training rule | Pooled correct / total | Accuracy | Macro F1 | Range across segments |
|---|---:|---:|---:|---:|
| Exclude query segment | 891 / 944 | 94.39% | 0.943845 | 50–100% |
| Also exclude immediate neighbours | 891 / 944 | 94.39% | 0.943850 | 50–100% |

The nearest record changed in 166 comparisons and the predicted diameter changed in four. Neither rule yielded a feature vector shared exactly between a query and its training pool. Both rules gave 20 correct out of 40 at S34. S33 already belonged to the fixed test set, so the second rule did not alter the available training cases at S34. The spread across segments is important for reuse. These are descriptive development results from the same simulated line.

From the repository root run `python3 revision3/robustness/buffer.py . new_buffer`. The program applies the 39-channel feature transform at 1 s intervals, compares squared Euclidean distances and resolves ties by original split order. It verifies the historical unbuffered count separately for each of the 24 folds.

- [Pooled scores](tables/scores.csv)
- [Each segment and training count](tables/segments.csv)
- [Predicted diameters and nearest training identifiers](tables/predictions.csv)

