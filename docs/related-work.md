# 气体管道泄漏数据与评估方法

本数据集按整段管道留出测试工况，研究同一条长输天然气管线中，已知发生泄漏时，压力时序能否支持未见管段的孔径识别。另有一些研究考察是否发生泄漏、漏点位置或泄漏率。下表按任务列出数据来源，区分一次仿真、一个实验位置和一段录音。

## 管内信号与仿真研究

| 研究 | 数据来源与覆盖 | 任务和划分 | 数据获取 |
| --- | --- | --- | --- |
| [本项目](../README.md) | PipelineStudio 瞬态仿真，39 路压力。主组覆盖 34 个管段、168 个漏点，每点 8 档孔径，共 1,344 条 | 已知起点，八档孔径识别。按管段分为训练 24 段、验证 5 段、测试 5 段 | [数据包](../管道工况数据集.zip?raw=true)及[固定划分](../metadata/split.csv)，访问权限随仓库 |
| [Senese 等，Data in Brief，2026](https://doi.org/10.1016/j.dib.2026.112520) | 掺氢输送管网的 MATLAB/Simscape 仿真，含多点压力与质量流量，覆盖正常、泄漏及其他扰动 | 在多个运行阶段设置异常，支持多标签检测、分类和定位 | [H2-SimNet V2](https://zenodo.org/records/17871393) 提供时序及生成模型 |
| [Zhao 等，Sensors，2025，§3](https://www.mdpi.com/1424-8220/25/3/755) | 天然气管网仿真，14 个节点的压力和流量。6 个漏点，20、40、60 mm 三档孔径，54 个场景 | 检测窗口内有无泄漏。按孔径分组后，组内按 7∶1∶2 划分 | 论文注明需向通讯作者申请 |
| [Zhang 等，Expert Systems with Applications，2023](https://doi.org/10.1016/j.eswa.2023.120542) | 天然气管网实验台，0.1 MPa，4 个压力测点，5 个球阀位置模拟泄漏 | 用 1 小时正常压力训练。各位置先记录 80 秒正常，再记录 80 秒泄漏，评估检测和定位 | [原文](https://repository.tudelft.nl/file/File_5f249c2b-25d0-45f8-b9e1-6bfbf27ce94c)注明按需申请 |
| [Ebrahimi 等，Sustainable Energy, Grids and Networks，2024，§2–3](https://doi.org/10.1016/j.segan.2024.101496) | 配气管网稳态仿真，12 个传感器读数，6 个候选泄漏节点。检测组正常和泄漏各 1 万个场景 | 改变用户用气量，检测、定位并估计泄漏率。训练、验证和测试按 8∶1∶1 划分 | 原文未列数据下载链接 |

Zhao 等在管网图中标注传感器与漏点，Zhang 等将测点和实验位置逐一对应。本项目的[测点表](../metadata/sensors.csv)记录压力矩阵行序及来源，[工况表](../metadata/manifest.csv)用管段和段内编号共同标识漏点。段内编号不能直接换算成距离。

正常用气变化也会影响压力。借鉴 Ebrahimi 等同时考察用气变化和泄漏的思路，我们在相同首站条件下比较[调流与泄漏的压力峰值](data.md#调流与泄漏的峰值匹配)。这个对照描述信号形态，独立于孔径识别基准。

## 可复用的声学数据

- **GPLA-12** 的[预印本](https://arxiv.org/pdf/2106.10277)描述了 684 个 5 秒压缩空气泄漏声学片段。3 档压力、2 种噪声条件与 2 种麦克风组合成 12 类。文中报告随机 7∶3 划分和十折交叉验证。[作者仓库](https://github.com/Deep-AI-Application-DAIP/acoustic-leakage-dataset-GPLA-12)区分多个版本，复用时应记录版本。
- **Meng 等**的[原论文](https://ieeexplore.ieee.org/abstract/document/10677416)及[作者仓库](https://github.com/mengdinet/Gas-pipeline-leakage-data-set)提供气体管道声学数据的出处和下载入口。[2025 年复用研究第 3.1 节](https://www.mdpi.com/1424-8220/25/20/6390)从 32 路录音中择一路，按采集组分配训练和测试片段，报告分组五折验证。背景噪声、0.2 mm 孔泄漏和阀泄漏三类共 22,500 个 1 秒片段。片段数和划分来自该复用研究。

## 基准组织方式

[LeakDB](https://ojs.library.queensu.ca/index.php/wdsa-ccw/article/view/12315)面向供水管网。[原版仓库](https://github.com/KIOS-Research/LeakDB)提供小规模示例与评分代码，[后续数据卡](https://huggingface.co/datasets/KIOSCoE/LeakDB)按完整场景分组，并记录过期文件和标签问题。本项目也提供[质量标记](../metadata/flags.csv)、[划分协议](protocol.md)与[复现脚本](../benchmark/reproduce.py)。跨介质的比较仅涉及数据组织与评估方式。
