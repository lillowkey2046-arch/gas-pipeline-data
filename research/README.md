# Reproduction and supporting analyses

The raw ZIP, manifest, 1,344-case diameter split, benchmark code and original results are unchanged from [0bcf8a2](https://github.com/lillowkey2046-arch/gas-pipeline-data/tree/0bcf8a20a886481a462113e59755e74931a931be). The analyses here describe a benchmark whose test results were already known. They do not create a fresh test set.

| Question | Evidence |
|---|---|
| Which inlet conditions and diameters are represented? | [Coverage, matched cases, peak ordering, signal timing and errors](characterization/README.md) |
| What changes when validation measurements are perturbed? | [Study design](sensitivity/plan.md) and [complete results](sensitivity/README.md) |
| Can the stored results be regenerated? | [Earlier internal reproduction of the core candidate](reproduction/reproduction.md) and [standalone audit](reproduction/audit_predictions.py) |
| How were the plots constructed? | [Captions, selection rules and source data](figures/README.md) |

## Rebuild and check

Use the repository root and a fresh Python 3.12 environment. Keep the raw archive compressed. The final argument must be a directory that does not yet exist.

```sh
python3 -m pip install -r requirements.txt
python3 research/check_all.py reproduced
```

This runs 41 release checksum checks, both examples, the protocol tests, benchmark regeneration, an independent calculation of baseline predictions and scores, then both supplemental analyses. The [earlier audit](reproduction/reproduction.md) reported 31 checks before the addition of ten supplemental tables. Byte comparisons are strict for this pinned build. Neural network outputs may differ across platforms. Investigate any mismatches before using regenerated scores. For the benchmark alone use `python3 benchmark/reproduce.py new_results`.

## Redraw all eight figures

```sh
python3 -m pip install matplotlib==3.10.3
python3 benchmark/illustrations.py figures
python3 benchmark/figure.py figures
python3 research/figures/build.py figures
```

Plotting uses the supplied tables and archive. It requires no network downloads after dependency installation. Use [the English data dictionary](../README.en.md) or [中文数据字典](../docs/data.md) to interpret archived fields.
