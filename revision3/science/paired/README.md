# 泄漏孔径、位置与压力变化峰值

在基础泄漏组的 1,344 条记录中，168 个位置分别设有 25、50、100、150、200、300、400 和 600 mm 八档孔径。每条记录的峰值取自 39 个通道相对仿真第 39.9 秒压力的最大绝对变化。以原始单精度压力为输入，转为双精度后做差，单位由 MPa 换算为 kPa。时窗从仿真第 40 秒起，包含首尾两个采样点。

## 两个位置的四条记录

50 与 100 mm 两档孔径在前 60 秒内的峰值差，在 S4/P3 最小，在 S34/P5 最大。以下数值按两位小数显示，实际比较使用未舍入的峰值。

| 位置 | 孔径 | 首次达到 1 kPa | 60 s 峰值 | 120 s 峰值 |
| --- | ---: | ---: | ---: | ---: |
| S4/P3 | 50 mm | 71.4 s | 0.10 kPa | 6.50 kPa |
| S4/P3 | 100 mm | 61.4 s | 0.60 kPa | 28.40 kPa |
| S34/P5 | 50 mm | 14.3 s | 15.90 kPa | 21.80 kPa |
| S34/P5 | 100 mm | 7.2 s | 67.20 kPa | 97.20 kPa |

在两个位置各自比较时，100 mm 泄漏的峰值都大于 50 mm 泄漏。将 S34/P5 的 50 mm 工况与 S4/P3 的 100 mm 工况配对，前者在 60 秒时峰值更高，后者在 120 秒时峰值更高。

## 配对规则

只比较相邻的两档孔径，共七组。每组同位置比较 168 对，跨位置比较 168 × 167 对。各时窗使用相同的配对。同一条记录会参与多次比较。比例的分母包含峰值相同的工况对。

| 文件 | 内容 |
| --- | --- |
| [examples.csv](examples.csv) | 示例的工况编号、MAT 变量名、首次达到 1 kPa 的时间与两个峰值 |
| [pairs.csv](pairs.csv) | 每个时窗下七组相邻孔径的逐组计数，共 42 行 |
| [windows.csv](windows.csv) | 10、20、30、60、120、260 秒六个时窗的汇总计数 |
| [transitions.csv](transitions.csv) | 同一批跨位置配对在 60 和 120 秒时的峰值排序，共九种组合 |

`within` 与 `across` 分别表示同位置和跨位置。后缀 `increasing` 表示大孔径峰值更高，`ties` 表示相等，`reversed` 表示小孔径峰值更高。跨位置比较的分母为 `across_total`。

`sign60` 与 `sign120` 表示小孔径峰值减去大孔径峰值的符号。值为 −1 时大孔径峰值更高，0 时相等，1 时小孔径峰值更高。两个字段分别为 1 和 −1 的一行包含 30,467 对工况。

## 复算

在仓库根目录用 Python 3.12 运行，保留原始 ZIP、工况索引及上一级目录的 [leak_responses.csv](../tables/leak_responses.csv) 和 [diameter_steps.csv](../tables/diameter_steps.csv)。输出目录须为新目录。

```sh
python3 -m pip install numpy==2.3.5 scipy==1.15.3
python3 revision3/science/paired_peaks.py . new_pairs
```

[脚本](../paired_peaks.py)从原始压力矩阵重算各时窗峰值，核对矩阵校验值、参考峰值、分组计数和跨时窗计数。运行[完整分析](../../README.md)时，参考表会从原始数据重新生成，四张结果表也会与[校验清单](../../REFERENCE.sha256)逐一比对。

## Paired peaks across observation windows

The script compares seven adjacent diameter pairs across six windows. Each comparison uses the maximum absolute pressure change over the 39 channels from 40 s through the cutoff, relative to 39.9 s. It reads the original matrices and computes differences in double precision. The two examples were selected for the smallest and largest 60 s peak differences between 50 and 100 mm at a single site.

Each window has 1,176 within-site and 196,392 cross-site comparisons. A simulation can occur in several pairs. The suffixes `increasing`, `ties` and `reversed` indicate a higher peak for the larger opening, equal peaks and a higher peak for the smaller opening. `sign60` and `sign120` are the signs of the smaller opening’s peak minus the larger opening’s peak at the respective cutoffs. Use the commands above from the repository root and choose a fresh output directory.
