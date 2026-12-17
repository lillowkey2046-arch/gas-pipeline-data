# Pressure response by opening size, location and observation time

The main series pairs eight opening diameters at each of 168 nominal locations. We compared all 1,344 simulations with one another and with the 12 changes in gas withdrawal at the same nominal inlet setting of 9.0 MPa and 14 million m³/day. All 1,344 main leaks and 12 withdrawals matched the corresponding steady run on all 39 channels through 39.9 s. We kept both constant leak records. These descriptive analyses include records from every partition. Reusing simulations in pairs makes the comparisons dependent.

## Opening size and location

At a fixed location, the largest absolute pressure change over the first 60 s increased in **1,174 of 1,176 adjacent diameter comparisons**. Both ties were at S1/P1, for 25 versus 50 mm and for 400 versus 600 mm. The median increase from 25 to 600 mm across the 168 sites was 579.70 kPa, with an interquartile range of 310.03 to 1,766.90 kPa.

The peak ranges overlapped for each of the seven adjacent diameter pairs. To compare across locations, we paired the smaller opening at each site with the larger opening at each of the 167 other sites. The smaller opening gave a larger peak in 39,523 of 196,392 comparisons (20.1%). This limits the use of a common peak cutoff across sites. See [paired differences](tables/diameter_steps.csv) and [ordering within sites](tables/ordering.csv).

Extending the observation window from 60 to 120 s leaves 9,389 of the same 196,392 pairs with a higher peak for the smaller opening (4.8%). Of the 39,523 pairs that met this condition at 60 s, 30,467 switched to a higher peak for the larger opening, 9,055 kept the same ordering and one became tied. See the [paired comparisons](paired/README.md) for the two-site example, six time windows and reproduction commands.

## Which channels respond first?

For each run, we kept every row that first reached a change of 1 kPa at the earliest qualifying sample. We then compared the two sets of rows for each of the 28 different diameter pairs across all combinations of nominal locations. The following proportions use only pairs in which **both** runs reached 1 kPa by 60 s. The numerator counts pairs with at least one shared row among the earliest responders.

| Pair of nominal locations | All pairs | Both reached 1 kPa | Shared earliest row | Proportion |
| --- | ---: | ---: | ---: | ---: |
| Same site | 4,704 | 4,259 | 4,002 | 94.0% |
| Different sites on one segment | 18,592 | 16,805 | 6,734 | 40.1% |
| Sites on different segments | 766,976 | 692,383 | 10,219 | 1.48% |

For example, at 100 mm on S30, row 34 crossed first at P1 and P2. Row 35 crossed first at P3, P4 and P5. The table describes how often channel identity persists as opening size and site vary. It cannot establish localisation accuracy or recover pipeline distances. Channels can share signals, and a segment boundary can separate nearby sites. We use labels alone, with no assumed spacing or engineering revision.

[Location pair counts by diameter class](tables/earliest_overlap.csv) include 60 s and 260 s windows and a stricter comparison requiring identical sets of earliest rows. The [case-by-row table](tables/location_channels.csv) gives the first 1 kPa time on each row. The [channel summaries](tables/channels.csv) count joint first responses on every participating row.

## Changes in withdrawal and leaks

A 60 s peak alone can take the same value for two event types. Of 16,128 withdrawal–leak pairs, **44 pairs** had exactly equal peak magnitudes. They involved ten withdrawal runs and 36 leaks. The signed peaks pointed in opposite directions in 25 pairs. In the other 19, pressure fell at both peaks. All 44 pairs differed in their full 39 × 601 pressure changes, even after taking absolute values. These counts describe equality of exported numbers. They give no estimate of classification error with field noise.

We checked how numerical precision affects this result. Rounding the original MPa pressures to four decimal places in float64 and casting back to float32 left every selected event value unchanged. In a second check, we expressed each pressure in integer units of 0.1 kPa **before subtraction**. That calculation removed small binary representation differences. We found 70 equal-peak pairs involving all 12 withdrawals and 60 leaks. Signed peaks had opposite signs in 42 pairs, and 28 pairs had two decreases. No two paired change matrices were identical. The extra precision seen in other withdrawal runs elsewhere in the archive lies outside this matched subset.

See [counts by precision](tables/match_summary.csv), [withdrawal records including those without a match](tables/withdrawal.csv) and [individual pairs](tables/matched_pairs.csv). Peak sign refers to the sign of the largest absolute excursion over channels and times. The two maximum-difference fields compare corresponding entries of the signed or absolute changes over the same window.

## Observation time and channel coverage

The six response columns count simulations among the 1,344 main leaks. The last column counts locations among 168. A crossing on one row suffices for each threshold column. The two channel-count columns use 1 kPa.

| Elapsed seconds | ≥0.5 kPa | ≥1 kPa | ≥5 kPa | ≥10 kPa | ≥2 rows | ≥5 rows | Strictly increasing peaks |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 479 | 405 | 199 | 165 | 25 | 0 | 66 |
| 20 | 768 | 678 | 397 | 338 | 53 | 0 | 88 |
| 30 | 1,052 | 915 | 671 | 582 | 150 | 0 | 137 |
| 60 | 1,315 | 1,278 | 1,097 | 963 | 812 | 65 | 167 |
| 120 | 1,342 | 1,342 | 1,176 | 1,082 | 1,317 | 365 | 167 |
| 260 | 1,342 | 1,342 | 1,182 | 1,173 | 1,340 | 1,200 | 166 |

At 60 s, the 66 runs below 1 kPa comprised 51 of the 25 mm runs, 13 of the 50 mm runs and two of the 100 mm runs. By 120 s only S1/P1 at 25 and 50 mm remained below 1 kPa. Those two records matched the steady pressures throughout. Among the 1,342 runs reaching 1 kPa within 260 s, the median first crossing occurred at 19.9 s. Integer pressure arithmetic changed the 60 s count from 1,278 to 1,285, illustrating the sensitivity of borderline crossings to precision.

[Coverage](tables/coverage.csv) includes runs with zero qualifying rows. [Time summaries](tables/timing.csv) condition on reaching the specified threshold within 260 s. [Individual leak responses](tables/leak_responses.csv) use blank times for thresholds still unreached at the end of observation. The thresholds describe simulated changes measured from a known onset. They have no demonstrated calibration for gas detection, warning time or field performance.

## Calculation and replication

For each row we subtracted its pressure at 39.9 s from each reading starting at 40.0 s and converted the difference from MPa to kPa. Windows include the scheduled onset and their right endpoint at 10 Hz. A peak is the largest absolute change over all rows and samples in that window. The first crossing time is elapsed time from 40.0 s at the first absolute change greater than or equal to the threshold. A time can exceed 60 s even in tables that also report a 60 s peak. Row indices are one-based. A vertical bar separates simultaneous row numbers. Quartiles use linear interpolation.

The tables label the original float64 subtraction of stored float32 values as `raw`, the four-decimal round trip as `round4_float32` and the integer calculation as `ticks`. Raw measurements determine the main text and tables above unless explicitly indicated. The integer check uses `rint(10000 × pressure_MPa)` on each reading and reference. In the diameter table, the extra 25 versus 600 mm contrast is separate from the seven adjacent steps. The location table pools all qualifying pairs across size combinations in its `all` rows.

Run these commands from this directory with Python 3.12, NumPy 2.3.5 and SciPy 1.15.3. Replace `DATA_PROJECT` with the directory containing the original ZIP and `metadata/manifest.csv`. Choose a new output directory. The script checks the ZIP hash, each selected matrix, pre-event pressure agreement and the indexed leak peaks and 1 kPa times.

```sh
python3 analyze.py DATA_PROJECT reproduced
diff -r tables reproduced
```
