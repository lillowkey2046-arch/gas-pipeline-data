# GasPipeSim

**天然气管道工况仿真数据集**　[English](README.en.md)

GasPipeSim 收录四组天然气管道仿真的 **4,175 条多通道压力记录**，覆盖泄漏、调压、调流、阀门关断和稳态运行。每条记录有 3,001 个采样时刻，覆盖 0 至 300 秒。四组的压力通道数不同，可用来研究同一工况内换位置、换管段，以及换到另一组仿真条件后，泄漏孔径识别结果如何变化。

[全部记录索引](gaspipesim/records.csv) · [四分类训练数据](gaspipesim/common4.npz?raw=true) · [划分表](gaspipesim/common4.csv) · [数据字典](gaspipesim/README.md) · [版本与引用](release/README.md)

## 下载压力记录

每个 NPZ 文件都可以单独读取。表中各列为记录数，通道数除外。编号 G1–G4 对应四组仿真数据，工程间的独立性尚未核实。

| 下载 | 通道 | 泄漏 | 调压 | 调流 | 关断 | 稳态 | 合计 |
|:--|--:|--:|--:|--:|--:|--:|--:|
| [G1](gaspipesim/pressure/G1.npz?raw=true) | 39 | 1,356 | 20 | 120 | 280 | 10 | 1,786 |
| [G2](gaspipesim/pressure/G2.npz?raw=true) | 61 | 780 | 18 | 108 | 243 | 9 | 1,158 |
| [G3](gaspipesim/pressure/G3.npz?raw=true) | 24 | 325 | 18 | 81 | 72 | 9 | 505 |
| [G4](gaspipesim/pressure/G4.npz?raw=true) | 33 | 465 | 18 | 108 | 126 | 9 | 726 |
| **合计** | | **2,926** | **74** | **417** | **721** | **37** | **4,175** |

只下载一个文件即可查看压力矩阵。例如，将 G2.npz 放在当前工作目录下运行以下代码。

```python
import numpy as np

with np.load("G2.npz", allow_pickle=False) as group:
    pressure = group["G2_0001"]
    print(pressure.shape, pressure.dtype)  # (61, 3001) float32
```

矩阵的行是通道，列是时间。原始压力数值和通道顺序保持不变。G1 的单位为 MPa（表压）。G2–G4 的压力单位、表压或绝压及测点对应关系仍待核实，不能直接按相同行号匹配不同工况的测点。

## 用于机器学习

四组都有 25、50、100、150 mm 四档泄漏。将同组内四档压力矩阵分别完全一致的位置合并后，每档保留 484 条，共 **1,936 条**。这些记录已包含在上表中。已知泄漏计划从第 40 秒开始，任务是由随后 60 秒的压力变化判别目标孔径。

只需下载 [common4.npz](gaspipesim/common4.npz?raw=true) 即可试用。下例留出 G3，用另外三组训练。

```python
import numpy as np

with np.load("common4.npz", allow_pickle=False) as data:
    X = data["X"]
    y = data["diameter_mm"]
    test = data["domain"] == "G3"
    X_train, y_train = X[~test], y[~test]
    X_test, y_test = X[test], y[test]
    print(X_train.shape, X_test.shape)  # (1684, 2, 61) (252, 2, 61)
```

两个输入序列分别汇总各通道压力绝对变化的最大值和均值。19 条记录在首分钟内没有可见变化，标签仍保留。使用位置或管段五折时，请调用[划分函数](gaspipesim/__init__.py)，避免相同输入分到训练和测试两侧。整组留出时的全零输入重合见[评估说明](gaspipesim/README.md)。

## 版本与复核

在仓库根目录运行 `python3 -m gaspipesim.verify`，可校验[数据文件](gaspipesim/SHA256SUMS)、逐条读取矩阵、重算特征并检查划分。需要 Python 3.11 或更新版本和 NumPy。

[原单管线版 v0.2.0-rc1](README.single.md) 继续提供原始 MAT 文件、八档孔径任务和历次基准。新版 G1 与旧版的 1,344 条基本泄漏压力矩阵一致，但有 26 条调流记录的数值不同。请按所用版本引用，两个版本的记录数不可相加。全部数据来自仿真，未包含现场实测。
