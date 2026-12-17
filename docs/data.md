# 数据字典与核查范围

## 记录和分组

[工况表](../metadata/manifest.csv)一行对应一次仿真，UTF-8 编码，含 BOM。数据包内部路径用 GB18030 解码。每条记录含 39 × 3,001 个有限的 float32 数值，单位 MPa。数值取自导出的压力矩阵。仿真使用 PipelineStudio 4.2.1.0，软件版本、0.05 秒求解步长与 2,700 秒仿真总长由仿真方说明。本版仅包含 0 至 300 秒的 0.1 秒间隔导出序列。数据包不含仿真工程和原始求解日志，代码从导出结果开始复现。

| 字段 | 含义 |
| --- | --- |
| `case_id` | 从工况和设定生成的唯一编号。用于关联表格，包含目标信息。 |
| `zip_path`、`mat_variable` | 原压缩包路径和 MATLAB 变量名。 |
| `case_type`、`case_type_zh`、`is_anomaly` | 英文类别、中文类别和原目录的二分类标签。泄漏和关阀记 1，稳态、调压和调流记 0。 |
| `event_onset_s` | 动作施加时间，稳态记录留空。测点可以晚于该时间响应。 |
| `inlet_pressure_mpa`、`inlet_flow_10k_m3_per_day` | 首站起始压力（MPa）与输量（万 m³/d）。 |
| `inlet_conditions_source` | 基础泄漏的首站条件取自原仓库说明，其他工况取自路径。 |
| `event_station_code`、`target_pressure_mpa`、`station_flow_change_pct`、`valve_name` | 动作站点、调压目标值、调流百分数及关断阀室。负数表示减少。 |
| `segment_id`、`leak_point_in_segment`、`leak_location_id` | 管段、段内编号及二者拼接的漏点标识。编号不能直接换算为距离。 |
| `leak_group`、`leak_diameter_mm` | base 为基础，supplementary 为补充。孔径以 mm 计。 |
| `segment_fold` | 管段在固定划分中的归属。正式任务以 [split.csv](../metadata/split.csv) 为准，补充记录不参加评分。 |
| `sensor_count`、`sample_count`、`sample_interval_s` | 测点总数、每行采样数和采样间隔。 |
| `pressure_unit`、`pressure_dtype`、`pressure_sha256` | 单位、数值类型和小端 float32 行序矩阵字节的 SHA-256。 |
| `nominal_normal_id`、`matched_normal_case_id` | 前者按相同首站设定关联稳态记录，后者另要求动作前的全部压力逐点相等。稳态记录引用自身。 |
| `pre40_equals_normal`、`pre40_max_gap_kpa` | 0 至 39.9 秒是否与稳态对照相同，两者最大绝对差以 kPa 计。 |
| `peak20_kpa`、`peak60_kpa`、`peak260_kpa` | 从 40 秒起各观察窗口内，相对各通道自身 39.9 秒的最大绝对变化，跨测点取最大值。 |
| `first_1kpa_delay_s` | 从第 40 秒起至任意通道首次达到 1 kPa 变化的延迟。未达到或没有动作时留空。 |
| `is_pressure_constant_over_time` | 每一行的压力是否均不随时间变化。不同测点可以取不同值。 |
| `pressure_duplicate_group_id`、`pressure_duplicate_group_size`、`pressure_duplicate_group_label_conflict` | 相同完整矩阵的组号、条数、是否涉及不同的二分类标签。非重复记录留空。 |
| `raq_max_gap_kpa`、`bwl_max_gap_kpa` | 第 10 与 11 行、第 25 与 26 行全时段的最大绝对差。 |
| `quality_flags` | 多个标记用竖线分隔。空白表示未触发这些规则。 |

## 质量记录

[核查表](../metadata/flags.csv)记录触发规则的 178 条工况。数字描述信号特征，不能据此推断仿真事件是否成功或物理原因。标记可以重叠。

| 标记 | 涉及记录 | 判断依据 |
| --- | ---: | --- |
| same_pressure_different_labels | 3 | S1/P1 的 25、50 mm 工况与 9.0 MPa、输量 1,400 万 m³/d 正常工况的全部压力相同。 |
| flat_event | 2 | 上述两条泄漏记录全程恒定。 |
| raq_pair_differs | 68 | 两个 RAQ 通道有非零差值。尚未逐条核实源变量。 |
| baseline_differs | 107 | 调流记录与同首站条件稳态记录在动作前有微差，最大绝对差小于 0.05 kPa。 |

全库有 1,784 种完整压力矩阵。基础泄漏组的 1,344 条记录包含 1,343 种完整矩阵，唯一组内重复位于测试集。主首站条件下的 1,387 条记录在 0 至 39.9 秒压力完全一致。[输入核查表](../results/input_matches.csv)另按 60 秒窗口和两条模型输入曲线核对短窗口重合。两种核查不能互相替代。

## 调流与泄漏的峰值匹配

选取首站 9.0 MPa、日输量 1,400 万 m³ 下的全部 12 条调流与 1,344 条基础泄漏。对各路压力减去该路 39.9 秒的压力，取绝对值并转换为 kPa。每个时刻取 39 路最大值，得到从 40.0 到 100.0 秒、间隔 0.1 秒的 601 个数。按这条曲线的最高值精确匹配，不预先四舍五入。

[配对表](../results/peak_pairs.csv)保留 44 对峰值相同的记录及 2 条未配对调流。10 条调流至少各有一个匹配，同一调流可出现多行。44 对的原始压力窗口均有差异。这是对已导出信号的描述性比较，未用于模型训练、调参或评分，匹配比例不能解释为误报率。

| 字段 | 含义 |
| --- | --- |
| `flow_case_id`、`leak_case_id` | 关联工况表。未匹配时泄漏编号留空 |
| `peak60_kpa`、`n_matches` | 调流峰值及对应的泄漏记录数。每个调流编号只统计一次 |
| `flow_delay_s`、`leak_delay_s` | 从动作到首次达到 1 kPa 的秒数。60 秒内未达到或没有对应工况时留空 |
| `identical_window` | 两条记录的 39 × 601 压力矩阵是否相同。1 表示相同，0 表示不同，未配对留空 |

[示例曲线](../results/example_traces.csv)的 `elapsed_s` 从动作时刻算起。`flow_kpa` 对应 `flow_adjustment_DD_down100pct_P9.0_Q1400`，`leak_kpa` 对应 `leak_S3_P4_D50_P9.0_Q1400`。两列均为逐时刻的跨通道最大绝对变化，不做平滑。1 kPa 仅用于说明时间差。

在仓库根目录运行 `python3 benchmark/peak_pairs.py reproduced/pairs` 可从原始 ZIP 和工况表生成两张表。复算使用[配对脚本](../benchmark/peak_pairs.py)，与孔径识别的训练流程相互独立。

## 测点行序

[测点表](../metadata/sensors.csv)中的行号从 1 开始。节点名和类别沿用项目早期的测点索引及解码顺序，`mapping_source` 标注来源。首行、第 2 行和末行另见仓库原说明。配对行号和差异计数仅对 RAQ、BWL 两组指定行填写。第 25、26 行在全部记录中相同，主实验均保留。

用新版仍包含的 5 条参考样例，每条检查 39 行在 0、40、100、300 秒的压力和全程最小值、最大值。共 1,170 个对照值，最大绝对差低于 0.0000005 MPa。[样例比对结果](../metadata/sensor_examples.csv)与测点表为随附参考，原始样例工作簿不在本版内。此检查支持沿用行序，尚不足以独立核实仿真软件中的变量定义或瞬态物理准确性。

## 版本关系

原始数据来自[1,786 条版](https://github.com/lillowkey2046-arch/gas-pipeline-data/tree/0e9cb2be231b892ffac90a12ac7295e03cc40f53)。与 1,874 条旧版相比，同路径的 1,732 条 MAT 文件内容未变，新增 54 条，移除 142 条。移除的基础泄漏覆盖 S15/P1 与 S18/P1 共 16 条，都来自旧训练集。其物理成因未作推断。旧版压力预测结果需独立注明版本。

[核查摘要](../metadata/audit.json)的 commit 字段指原始数据版本。管段、漏点和完整矩阵跨分组检查仅针对泄漏记录。软件会拒绝哈希不同的原始 ZIP、工况表和划分表。文档只描述当前固定版本，未提供重新生成物理仿真的脚本。


## 事件时刻与建模数据

按 `case_id` 关联[标签](../revision3/model_data/results/labels.csv)和[精度差异](../revision3/model_data/results/quality.csv)。事件设定时刻与首次观测时刻分开存储。调压目标表示设定值，10 条升压至 300 s 均未达到该值。P1 至 P5 为名义位置编号，S30 的母版中五点未等距排列。文件名、事件类型和质量标志可能暴露标签。孔径分类仅使用观测时窗内的压力及动作前基准。
