# 示例案件：智绘营销内容中台

> 本目录是虚构样例。公司、姓名、信用代码、备案号、域名、邮箱和材料内容均为演示数据，不得作为真实申报材料提交。

这个案件演示企业自助申报的完整工作台：

- 产品：面向企业市场与运营人员的 AI 营销内容工具，Web + App，支持文本和图片生成，并提供模板推荐；
- 模型：仅调用已备案模型 API，未修改模型参数；
- 判型结论：生成式 AI 服务登记 + 算法备案 + AI 内容标识 + ICP/App 备案 + 备案后合规；
- 材料：4 份虚构文本材料，用来演示占位符、证据引用和单一事实核对。

## 已包含的产物

| 文件 | 说明 |
|---|---|
| `case.json` | 案件状态、主体/产品/模型、判型输入、11 项单一事实、任务、时间线 |
| `diagnosis.md` / `diagnosis.json` | 确定性判型报告，含法条依据、置信度、待确认项 |
| `evidence.csv` | 按判型自动生成的 46 项证据台账 |
| `claims.csv` | 10 项主张—证据图谱 |
| `evidence-graph.md` | Mermaid 证据图谱 |
| `review/latest.md` | 材料审查结果：1 个阻断（故意保留的占位符）+ 6 个警告 |
| `preflight/latest.md` | 提交预检结果：因材料占位符和必交证据未通过而阻断 |
| `dashboard.html` | 自包含案件看板：判型、进度、问题、任务和下一步 |

## 复现

在仓库根目录运行：

```bash
python3 -m anxiaobei status examples/self-service-case
python3 -m anxiaobei timeline examples/self-service-case
python3 -m anxiaobei next examples/self-service-case
python3 -m anxiaobei evidence check examples/self-service-case
python3 -m anxiaobei task list examples/self-service-case
python3 -m anxiaobei cases examples
python3 -m anxiaobei review examples/self-service-case \
  --materials examples/self-service-case/materials
python3 -m anxiaobei preflight examples/self-service-case \
  --materials examples/self-service-case/materials
python3 -m anxiaobei dashboard examples/self-service-case
python3 -m anxiaobei doctor --case examples/self-service-case
```

## 这个示例故意不完美

`02-应用侧安全措施说明.md` 留了一处“待补充”，用于演示占位符阻断；`03-算法安全自评估摘要.md` 引用了几项尚未通过的证据，用于演示证据引用警告。

真实申报时，先把占位符补成可核验内容，把证据状态改为“通过”，再组包预检。预检通过也只表示结构、证据、事实和文件完整性未发现阻断，**不保证审核通过**。

## 目录

- `case.json`：案件状态、主体/产品/模型、判型输入、事实表、任务；
- `diagnosis.json` / `diagnosis.md`：确定性判型和依据；
- `evidence.csv`：材料证据台账；
- `claims.csv`：主张—证据图谱；
- `materials/`：虚构材料；
- `review/`：材料审查结果；
- `preflight/`：提交预检结果；
- `dashboard.html`：可在浏览器打开的案件看板，不依赖网络。
