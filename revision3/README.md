# 从仿真压力到可复核的孔径分类

本目录提供公开候选版 `v0.2.0-rc1` 的压力数据处理和孔径分类实验。原始压力、标签及 944 / 200 / 200 固定划分沿用 [8f07460](https://github.com/lillowkey2046-arch/gas-pipeline-data/tree/8f07460679488d0e13ed1cf7f84892014d10ce55)。各项分析均以这一条管道的仿真记录为基础。

## 如何挑选数据

| 研究问题 | 入口 | 注意事项 |
|---|---|---|
| 读取原始压力、复核时延 | [原始示例](../examples/quickstart.py) 和 [事件索引](../metadata/manifest.csv) | 以 39.9 s 为参考，40 s 为计划动作起点 |
| 比较原始与统一精度输入 | [中文说明](model_data/使用说明.md) 和 [数据字典](model_data/README.md) | 保留源标签、原始行序和精度差异标记 |
| 比较泄漏孔径与观测时长 | [跨位置配对](science/paired/README.md) | 对同一批工况依次截取 10、20、30、60、120 和 260 秒 |
| 比较泄漏与正常调流 | [匹配规则和表格](science/README.md) | 主组 1,344 条泄漏与同入口 12 条调流 |
| 评估泄漏孔径分类 | [评估协议](evaluation/README.zh.md) 和 [逐条划分](evaluation/raw/membership.csv) | 仅使用主组。基准提供真实动作起点，不能据此报告报警性能 |
| 检查相邻管段影响 | [训练集内逐段留出](robustness/README.md) | 不使用原验证、测试记录或精确里程 |

## 复算全部结果

在仓库根目录使用 Python 3.12。以下命令使用本地数据，安装依赖后无需连接仿真软件。输出目录使用尚未存在的名称。

```sh
python3 -m pip install -r requirements.txt
python3 release/verify.py
python3 examples/quickstart.py --predict
python3 revision3/replay.py new_revision3 --workers 3
python3 revision3/model_data/read.py new_revision3/model_data/results --verify --index 0
```

完整复算会核对 [36 个输出文件](REFERENCE.sha256)的 SHA-256。记录环境是 macOS arm64、Python 3.12.16、NumPy 2.3.5、SciPy 1.15.3 和 PyTorch 2.7.1。每次拟合仅用一个 CPU 线程，资源有限时可省去 `--workers 3`。平台、压缩库、Python 版本及浮点实现可能造成字节差异，出现差异时请先核对逐例数组和预测。原研究的五种方法、历史检查和扰动实验可用 `python3 research/check_all.py new_original` 单独复现。

只需要四位小数版时，可运行 `python3 revision3/model_data/build.py . new_precision`，再用 `python3 revision3/model_data/read.py new_precision --verify`。仓库提供生成脚本和校验值，`pressure.npz` 在本地构建。

只复算四张压力峰值配对表时，安装 NumPy 和 SciPy 后，在仓库根目录运行 `python3 revision3/science/paired_peaks.py . new_pairs`。复核已经运行过的完整分析时，使用 `python3 revision3/replay.py new_revision3 --check-only`，目录应含全部 36 个输出文件。

## 选择数据与划分

1. 仅凭 0 至 39.9 s 的数值精度即可标出 107/120 条调流，其他 1,666 条没有误标。统一精度可消除这条线索，但仍有入口条件与类别不平衡。61 条调流的首次 1 kPa 越阈记录受取整影响。压力统计和时延分析须明确数据版本。
2. 同位置相邻孔径比较有 1,174/1,176 次峰值增大。以上为 60 s 时窗。跨位置比较时，60 s 内小孔径峰值较大的有 39,523/196,392 对，120 s 内有 9,389/196,392 对。配对会重复使用记录。
3. 组标识来自工程母版中相同的累计管长。阀门两侧可有不同节点而累计值相同。组标识不表示实际里程或物理位置相同，母版与逐例批次的对应仍待核。P1 至 P5 是编号，不能统一换算为等距坐标。
4. 60 s 下按组隔离后保留 792 条训练记录，再筛同输入后保留 790 条。筛选用到留出输入，所有对照都是回顾性分析。完整预测、误差和各随机种子均保留在 [评估表](evaluation/scores/summary.csv) 与 [原基准](../results/fixed/summary.csv)。
5. 被标记的 178 条记录保留在原始集合。调压目标是指令设定值，10 条升压在 300 s 时均未达到标称目标。未经源输出核实，不根据压力差异重写操作标签。

## English entry points

Use the [model data dictionary](model_data/README.md), [response analysis](science/README.md), [diameter experiment](evaluation/README.md) and [training-only check](robustness/README.md). Run the commands above from the repository root in a clean Python 3.12 environment. The reference run verifies 36 files, including [four paired-peak tables](science/paired/README.md). The reference evaluations use the original exported MPa values. The separately generated four-decimal arrays support sensitivity analyses. See [version and citation](../release/README.md) for the current status.
