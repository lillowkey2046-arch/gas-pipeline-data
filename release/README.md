# GasPipeSim 版本与引用

## 四组仿真数据

[GasPipeSim 天然气管道工况仿真数据集](../README.md) 收录 4,175 条压力记录。四档孔径子集包含其中 1,936 条。请注明所用 Git 提交、来源组、数据范围和[文件校验值](../gaspipesim/SHA256SUMS)。若报告分类结果，请同时给出时窗、输入处理、划分方式和测试分母。

仓库地址为 [lillowkey2046-arch/gas-pipeline-data](https://github.com/lillowkey2046-arch/gas-pipeline-data)。在本地检出目录运行 `git rev-parse HEAD` 可获得完整提交标识。四组数据按提交识别，未分配正式版本 DOI。数据与代码尚未声明开放许可。

For the four-group edition, cite **GasPipeSim — Simulated operating events in natural gas pipelines** with the exact repository commit, [file checksums](../gaspipesim/SHA256SUMS) and subset. Specify the groups, observation window, input representation, split and test size. No DOI or open licence has been assigned.

Run `python3 -m gaspipesim.verify` from the repository root to check the four-group edition.

## 单管线版 v0.2.0-rc1

[旧版说明](../README.single.md)中的 1,786 条记录、MAT 文件、八档孔径基准和下列校验步骤仅适用于旧版。新版 G1 与旧版有 26 条调流记录存在数值差异。

### 单管线版引用信息

引用本数据集时，请记录数据版本、仓库链接、实际使用的提交和原始压缩包的 SHA-256。若报告分类结果，请同时注明训练集、观测时长和所用通道。以 `git rev-parse HEAD` 获取本地检出的完整提交标识。

| 项目 | 记录 |
| --- | --- |
| 数据集 | 长输天然气管道工况仿真数据集 |
| 版本 | `v0.2.0-rc1` |
| 仓库 | [lillowkey2046-arch/gas-pipeline-data](https://github.com/lillowkey2046-arch/gas-pipeline-data) |
| 原始数据提交 | [0e9cb2b](https://github.com/lillowkey2046-arch/gas-pipeline-data/tree/0e9cb2be231b892ffac90a12ac7295e03cc40f53) |
| 数据指纹 | [metadata/audit.json](../metadata/audit.json) 中的 `archive_sha256` |
| 基准划分 | [按管段划分的 1,344 条泄漏记录](../metadata/split.csv) |

当前仓库公开可读。数据与软件尚未声明开放许可，尚无正式 DOI。引用时请使用所分析的具体提交链接。[引用文件模板](CITATION.cff.in)仅用于归档准备。

### 单管线版校验与复现

使用 Python 3.12，在仓库根目录运行。两个输出目录均需使用新名称。

```sh
python3 release/verify.py
python3 -m pip install -r requirements.txt
python3 research/check_all.py new_original
python3 revision3/replay.py new_revision3
python3 revision3/replay.py new_revision3 --check-only
```

[原始校验清单](SHA256SUMS)涵盖 41 个文件，包括原始 ZIP、索引和基准结果。[补充分析校验清单](../revision3/REFERENCE.sha256)记录 36 个输出的 SHA-256。其中 32 个来自[模型输入和评估](../revision3/README.md)，4 个来自[泄漏孔径配对](../revision3/science/paired/README.md)。`pressure.npz` 由脚本从原始 ZIP 在本地重建。

[仿真设置与验证依据](../docs/validation.md)列出了各项工程参数的来源。仓库收录导出的压力数据、处理代码和分析结果。工程母版、原始现场记录与个人信息不在数据包内。

### Single-pipeline edition only

The public candidate `v0.2.0-rc1` contains 1,786 simulated pressure records. Cite the dataset title, exact repository commit and archive checksum from [audit.json](../metadata/audit.json). For benchmark results, report the split, training subset, observation window and channels. A DOI and open licences for data and software have yet to be assigned.
