# 数据发布与引用方案

当前为私有候选版 `v0.2.0-rc1`。尚未确定对外作者顺序、数据与代码许可、公开范围和 DOI。本页用于准备发布，不授予再分发权限。

第三轮补充分析使用独立的 [32 项参考校验值](../revision3/REFERENCE.sha256)，原 41 项校验仍只覆盖原候选数据和表格。新脚本与输出不并入原冻结范围。准确的发布文件边界须按数据、软件与工程资料分别确认。见[本地发布准备](../revision3/deposit/README.md)。

## 归档记录草案

| 字段 | 建议填写内容 |
| --- | --- |
| 标题 | 长输天然气管道工况仿真数据集 |
| 英文题名建议 | Simulated pressure time series for leaks and operational changes in a long-distance natural gas pipeline |
| 类型 | Dataset |
| 内容 | 1,786 次管道仿真，按次提供 39 路压力，0 至 300 秒、10 Hz。含正常、调压、调流、泄漏和关阀五类工况。基准使用其中 1,344 条基础泄漏记录，在同一管线、同一首站条件和已知动作起点下按整段留出，识别八档孔径。 |
| 关键词 | natural gas pipeline, transient simulation, pressure time series, leak diameter classification |
| 作者 | 按实际贡献与团队确认的顺序填写姓名、单位和可用的 ORCID。GitHub 账号不自动作为数据作者 |
| 版本 | 候选版与正式版分开。正式首版建议为 `v1.0.0`，以最终标签和归档记录为准 |
| 存储与引用 | 优先考虑 Zenodo，或使用团队指定的数据仓储。论文引用实际使用的**版本 DOI**，另记录代码提交 SHA |
| 关联对象 | 论文和数据集各自保留自己的标识符。论文发表后再补关联链接 |

## 发布清单

1. **确认可分享范围。** 核对数据所有方授权，分别记录压力矩阵、测点编号、站名、管段示意、图表与代码的可见范围和许可。原始负责人回复、含实测值的逐点表、旧工作簿及工程文件不放入候选包。检查图件文字、CSV、ZIP 内路径、MAT 变量和文档中的代号。需要脱敏时，从清理后的快照建立归档，避免公开既有私有提交历史。
2. **选择访问方式。** 文件与说明均获准公开时可公开归档。若仅文件受限，可在支持受控共享的仓储准备申请办法、审核人和联系人。Zenodo 记录发布后元数据公开，即使文件设为受限也需单独核准标题、摘要与作者信息。若元数据也受限，保持内部保存，另选符合授权的渠道。[Zenodo 的访问设置](https://help.zenodo.org/docs/deposit/create-new-upload/)
3. **固定内容。** 保留原始 ZIP、`metadata/`、`examples/`、`benchmark/`、`results/`、`research/`、`docs/`、版本说明及环境文件。核对候选[校验清单](SHA256SUMS)。如变更路径、数据、通道、标签或划分，应更新版本和相应校验值，重建所有受影响的图表与结果。正式归档另附该版本的许可、引用文件、提交 SHA 和整个归档的校验值。
4. **填写引用资料。** 确认作者后在仓储建草稿，已有同一数据版本 DOI 时沿用。尚无 DOI 时可[预留标识符](https://help.zenodo.org/docs/deposit/describe-records/reserve-doi/)。将[引用模板](CITATION.cff.in)中的占位符全部替换，按作者顺序扩展条目，核对日期和版本后保存到仓库根目录的 `CITATION.cff`。[GitHub 数据集引用](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-citation-files#citing-a-dataset)使用 `type: dataset`。在最终快照中将本页的候选状态改为实际访问和许可说明。
5. **复验后发布。** 用干净环境运行下方检查并核对结果。由未参与建库的人员再试一次下载和复现，记录环境及差异。取得正式发布授权后再打标签、上传及发布。预留的 DOI 在发布时注册。发布后从外部账号检查访问边界、文件校验和 DOI 解析。
6. **维护版本。** 需要更改已引用的数据或划分时归档新版本，保留旧版本，记录变化及受影响的结果。[Zenodo 版本说明](https://help.zenodo.org/docs/deposit/manage-versions/)

## 候选包的核对方法

从解压后的项目根目录运行。第一步只需 Python 标准库。校验清单共 41 项，覆盖原始数据包、工况索引、固定划分、结果表和图源数据，含 10 张补充分析表。最后一条命令会重新检查示例和协议，并同时复跑主基准和补充分析，需指定尚不存在的目录。脚本与说明以对应的 Git 提交及外层归档校验值定位。

```sh
python3 release/verify.py
python3 -m pip install -r requirements.txt
python3 examples/quickstart.py --predict
python3 benchmark/test_protocol.py
python3 research/check_all.py reproduced
```

复现输出目录须为空。当前预期为 944 条训练样本、首条验证样本预测 25 mm、6 项协议测试通过、4 份元数据和 22 份结果文件一致。替代环境可能有浮点差异，保留逐条结果并按[复核记录](../docs/results.md)检查。两幅说明图可按[图件说明](../docs/illustrations.md)单独重绘。

## 引用与数据可用性声明

**当前内部引用。** 长输天然气管道工况仿真数据集，v0.2.0-rc1，私有候选版。记录所用提交的完整 SHA 和[原始 ZIP 校验值](../metadata/audit.json)。基准结果还应注明[固定管段划分](../metadata/split.csv)、观察时长和评价范围。

**正式数据引用模板。** 〈核准作者〉（〈发布年〉）。长输天然气管道工况仿真数据集（〈版本〉）[数据集]。〈归档平台〉。https://doi.org/〈版本 DOI〉

**公开归档后可用的英文声明模板**

> The simulated pressure records, case and sensor metadata, fixed segment splits, and benchmark code for version [version] are available from [repository] at [version DOI]. The archive contains exported pressure series. Simulator project files and independent field measurements are outside its scope.

**获批受控访问后可用的英文声明模板**

> Metadata and access instructions for version [version] are available at [record URL]. Access to [restricted files] is subject to [specific restriction]. Requests may be submitted to [contact] under [eligibility and review procedure]. [List any openly available materials and their identifiers.]

正式稿只保留与实际发布状态相符的声明。未获批准或未完成归档时，勿使用模板声称数据已对外可用。
