# 数据与软件归档准备

本目录只在本地生成草稿，不请求外部服务。现有资料没有给出作者排序、署名机构、正式许可或 DOI。引用脚本在这些字段缺失时只列出缺口，不写入正式引文。

## 文件范围

| 候选对象 | 范围 | 归档前核对 |
|---|---|---|
| 原始数据 | 根目录压力 ZIP、metadata、数据字典与读取示例 | 逐项确认原始路径、站名、节点标识和压力能否公开 |
| 衍生数据 | revision3/model_data/results 及统计、划分和预测表 | 确认派生传播范围。保留版本说明、单位、质量标志及与源文件的关系 |
| 代码 | benchmark、research、revision3 中的源代码、依赖、说明和测试 | 数据和软件分开确认创作者、许可及版本。如分别归档，交叉引用对应标识符 |
| 排除材料 | 工程母版、源日志、原始实测对照、精确里程、个人信息、作者审阅文件 | 不随本目录或原数据副本公开 |

若需要脱敏，修改路径和节点后重建索引、映射与所有校验值，在新目录复跑。不得把更名后的数据继续当成逐字节不变的原版。现有作者表和权限说明仅在团队内部填写。

## 引用和核对

按最终仓储记录填写 data 和 software 两个对象。每个 authors 元素使用 given-names、family-names 或单一 name。license_url 填获准许可的链接。输出目录用尚不存在的名称。脚本不会分配、预留或核验 DOI 的归属。

```sh
python3 revision3/deposit/prepare.py revision3/deposit/record.template.json
python3 revision3/deposit/prepare.py approved.json --output citation_draft
```

建议将正式版候选文件放在获批的存储库草稿中，使用[版本 DOI 预留说明](https://help.zenodo.org/docs/deposit/describe-records/reserve-doi/)及[引用文件规范](https://github.com/citation-file-format/citation-file-format/blob/main/schema-guide.md)核对作者、词条、版本与日期。正式投稿前，按[目标期刊数据政策](https://www.nature.com/sdata/policies/data-policies)核实共享范围和审稿访问。另用无项目权限的环境实测下载、校验、读取与复算。正式数据引文同时出现在 Data Records、Data Availability 和文献表，软件有单独归档时在 Code Availability 引用。

