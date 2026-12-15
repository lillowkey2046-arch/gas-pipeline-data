# Sensitivity analysis on the fixed validation segments

This is a post-benchmark diagnostic. The primary scores were already known. The design below was fixed before running these perturbations. No test matrices are loaded. No new model is selected, and the frozen test table is unchanged.

Use 944 clean training records and the same 200 validation records throughout. Use 1-NN and the existing GRU (seeds 11, 23, 47, 40 epochs) with exactly the original representation. Validate clean predictions against the archived predictions before summarising. Apply one stress at a time to validation measurements only.

- Absolute pressure resolution: round each value, including each reference, to the nearest 0.1, 0.5, 1, 5 or 10 kPa grid (origin zero, ties to even). Subtract the rounded reference afterwards.
- Additive noise: independent zero-mean Gaussian noise, standard deviation 0.1, 0.5, 1 or 2 kPa per observed value, including the single pre-event value per channel. One baseline error is thus shared by all changes on that channel. Use ten draws, seeds 6101–6110, pairing the same standard normals across levels.
- Unavailable channels: uniformly remove 4, 10 or 20 of the 39 channels without replacement. One mask applies to every validation event in a draw. Use ten permutations, seeds 7101–7110, with nested masks. Aggregate over surviving rows only.
- Temporal thinning: retain a reading every 2, 5 or 10 s on the event-aligned 1 Hz feature grid. Keep the 39.9 s reference and both endpoints. Linearly interpolate signed channel pressures onto the 1 Hz grid before aggregation. This offline interpolation evaluates thinning of a known window, not causal detection or a complete acquisition system.

Pressure is evaluated only at times actually used by the classifier. These hypothetical levels are not instrument specifications. Summarise accuracy, eight-class macro F1 and 25 mm recall per execution. Average evenly over draws and model seeds. Report the range of draw means, averaging GRU seeds within each draw. Ranges describe the chosen perturbations, not confidence intervals. All settings reuse the same 200 cases. Store the separate runs, including per-run prediction fingerprints. Keep every declared setting even if its result improves over clean data.
