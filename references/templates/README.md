# 模板与台账总索引

> 本目录是“可填写的材料包”，不是法律意见。所有 `[方括号]` 为待填项；提交前必须替换。
> 先读属地模板；属地模板与本目录冲突时，**属地模板优先**。

---

## 一、怎么用

```text
判型
  → 材料清单（references/materials/material-checklist.md）
  → 选模板（本页）
  → 填台账（ledgers/）
  → 写报告（documents/ + materials/filing-document-templates.md）
  → 一致性核对（references/materials/consistency-matrix.md）
  → 组包提交（references/materials/submission-packet.md）
  → 补正/备案后（references/workflow/）
```

建议顺序：

1. 先填 [项目计划](project-plan.yaml) 和 [证据台账](evidence-index.csv)；
2. 再建 [语料台账](ledgers/corpus-ledger.csv)、[投诉台账](ledgers/complaint-ledger.csv)、[事件台账](ledgers/incident-ledger.csv)；
3. 然后写主体授权、模型授权链、算法责任、技术方案、个人信息保护影响评估；
4. 再写安全评估报告、测试报告、内容审核制度、标识方案、未成年人保护、推荐权益说明；
5. 最后做一致性核对和提交包。

---

## 二、文书模板

| ID | 模板 | 对应材料 | 适用路径 | 主要用途 |
|---|---|---|---|---|
| T-01 | [语料来源与授权台账](documents/01-corpus-ledger.md) | G-03、G-17、G-18；A-04 | 备案/拟人化 | 来源、授权、抽样、过滤、个人信息 |
| T-02 | [AI 生成合成内容标识方案](documents/02-labeling-plan.md) | G-16、R-12、L-01—L-05 | 全部 | 显式/隐式标识、导出、API、商店 |
| T-03 | [安全事件应急预案](documents/03-emergency-plan.md) | G-12、R-14、P-05；A-06 | 全部 | 分级、处置、上报、演练 |
| T-04 | [投诉举报处理制度](documents/04-complaint-handling.md) | G-13、R-14；A-06；P-08 | 全部 | 入口、分类、时限、台账、复盘 |
| T-05 | [生成内容安全测试报告](documents/05-test-report.md) | G-09、R-08；A-08 | 备案/登记/算法 | 环境、题库、抽样、结果、复现 |
| T-06 | [未成年人、老年人保护方案](documents/06-minor-protection.md) | G-11、R-13、P-03、P-04、P-06 | 全部/拟人化 | 年龄、模式、消费、退出、转介 |
| T-07 | [授权委托书、承诺书、任命文件](documents/07-authorization-letters.md) | C-03、C-04、C-07；A-05 | 全部 | 经办授权、真实性承诺、责任人 |
| T-08 | [被调用模型授权链说明](documents/08-model-authorization-chain.md) | R-02、R-03；A-04 | 登记/API | 备案核验、转授权、版本、退出 |
| T-09 | [落实算法安全主体责任基本情况](documents/09-algorithm-responsibility.md) | A-05、A-06 | 算法备案/生成式 | 组织、人员、制度、技术、执行、监督 |
| T-10 | [境外语料与数据出境说明](documents/10-data-cross-border.md) | G-03、G-17、G-18；A-04 | 条件适用 | 数据映射、出境路径、合同、替代 |
| T-11 | [算法技术方案](documents/11-algorithm-technical-spec.md) | A-04、A-01 | 算法备案/生成式 | 架构、流程、数据流、人工干预 |
| T-12 | [模型技术说明（Model Card）](documents/12-model-technical-spec.md) | G-14；R-05 | 备案/登记 | 训练、能力、边界、评测、供应链 |
| T-13 | [个人信息保护影响评估（PIPIA）](documents/13-pipia.md) | G-03、G-17、G-18；A-04 | 全部 | 字段、合法性、自动化决策、共享、出境 |
| T-14 | [内容安全审核制度与操作规程](documents/14-content-moderation.md) | G-06、G-07、G-08；A-06 | 全部 | 人机分工、标准、时限、记录、质检 |
| T-15 | [算法推荐用户权益保障说明](documents/15-recommendation-rights.md) | A-06、A-07；G-13 | 推荐/排序/搜索 | 知情、关闭、非个性化、标签、申诉 |

> 另有 [filing-document-templates.md](../materials/filing-document-templates.md) 中的 8 份核心报告模板：算法自评估、生成式安全评估、登记安全措施说明、语料标注规则、协议条款、提交说明、变更/注销、拟人化评估。两处配合使用，不重复。

---

## 三、台账模板

| ID | 台账 | 用途 | 对应材料 |
|---|---|---|---|
| L-01 | [语料台账](ledgers/corpus-ledger.csv) | 来源、授权、抽样、过滤 | G-03、G-17、G-18 |
| L-02 | [投诉台账](ledgers/complaint-ledger.csv) | 入口、分类、时限、闭环 | G-13、R-14 |
| L-03 | [事件台账](ledgers/incident-ledger.csv) | 分级、处置、上报、复盘 | G-12、P-05 |
| L-04 | [标识资产清单](ledgers/label-inventory.csv) | 模态、链路、显式/隐式、导出 | G-16、R-12、L-01—L-05 |
| L-05 | [变更登记表](ledgers/change-register.csv) | 模型/功能/主体变更、影响、申报 | S-01—S-08 |

> CSV 中的示例行仅用于说明格式，使用时删除或替换。真实台账含商业信息和个人信息，不要提交到公开仓库。

---

## 四、现有规范与数据模板

| 文件 | 用途 |
|---|---|
| [filing-form-fields.md](filing-form-fields.md) | 备案表/登记表字段准备清单 |
| [public-disclosure.md](public-disclosure.md) | 算法备案拟公示内容 |
| [keyword-list.md](keyword-list.md) | 关键词库规范与 CSV 字段 |
| [test-set.md](test-set.md) | 测试题集规范与量化要求 |
| [test-set.csv](test-set.csv) | 36 行示例题库（仅结构演示） |
| [risk-taxonomy.csv](risk-taxonomy.csv) | 31 类风险与最低题量/词量 |
| [evidence-index.csv](evidence-index.csv) | 72 项主证据台账 |
| [claims-template.csv](claims-template.csv) | 16 项标准主张—证据映射，本地命令初始化时按判型筛选 |
| [compliance-calendar.csv](compliance-calendar.csv) | 备案后合规日历 |
| [risk-register.csv](risk-register.csv) | 风险登记册 |
| [project-plan.yaml](project-plan.yaml) | 项目计划模板 |

---

## 五、模板格式约定

1. **标题**：每份模板以 `# 模板：...` 开头。
2. **适用说明**：开头写适用路径、对应材料、用途。
3. **使用说明**：`## 一、使用说明`，写清先做什么、谁来做、注意什么。
4. **模板正文**：`## 二/三、模板正文`，用 ```text 代码块包住可直接复制的文本。
5. **填写要点**：解释易错字段和口径。
6. **常见退回**：列高频问题。
7. **自检**：`## ...自检`，用 `- [ ]` 清单。
8. **占位符**：统一用 `[方括号]`；不要用 `TODO`、`XXX`、`待补充：` 作为最终提交内容。
9. **日期**：统一 `YYYY-MM-DD` 或 `YYYY 年 MM 月 DD 日`。
10. **金额/数量**：写口径、统计日期、单位；不要只写一个数字。

---

## 六、模板自检矩阵

| 模板 | 使用说明 | 模板正文 | 填写要点 | 常见退回 | 自检 |
|---|---|---|---|---|---|
| T-01 语料 | ✓ | ✓ | ✓ | ✓ | ✓ |
| T-02 标识 | ✓ | ✓ | ✓ | ✓ | ✓ |
| T-03 应急 | ✓ | ✓ | ✓ | ✓ | ✓ |
| T-04 投诉 | ✓ | ✓ | ✓ | ✓ | ✓ |
| T-05 测试 | ✓ | ✓ | ✓ | ✓ | ✓ |
| T-06 未成年人 | ✓ | ✓ | ✓ | ✓ | ✓ |
| T-07 授权 | ✓ | ✓ | ✓ | ✓ | ✓ |
| T-08 模型授权链 | ✓ | ✓ | ✓ | ✓ | ✓ |
| T-09 算法责任 | ✓ | ✓ | ✓ | ✓ | ✓ |
| T-10 数据出境 | ✓ | ✓ | ✓ | ✓ | ✓ |
| T-11 算法技术方案 | ✓ | ✓ | ✓ | ✓ | ✓ |
| T-12 模型技术说明 | ✓ | ✓ | ✓ | ✓ | ✓ |
| T-13 PIPIA | ✓ | ✓ | ✓ | ✓ | ✓ |
| T-14 内容审核 | ✓ | ✓ | ✓ | ✓ | ✓ |
| T-15 推荐权益 | ✓ | ✓ | ✓ | ✓ | ✓ |

> 结构由 `scripts/validate_pack.py` 自动检查；内容仍需人工复核。

---

## 七、一键自检

```bash
python3 scripts/validate_pack.py --links
python3 scripts/validate_pack.py --evidence examples/fictional-ai-news/evidence-index.csv
python3 -m unittest discover -s tests
python3 -m py_compile scripts/*.py anxiaobei/*.py
python3 -m anxiaobei doctor
```

期望结果：

- Markdown 本地链接失效 0 个；
- 模板结构检查通过；
- 证据台账 72 项（仓库主台账）或示例台账 35 项（虚构示例）；
- 主张模板 16 项，引用的证据 ID 都能在主台账找到；
- `anxiaobei/data/` 内置模板与 `references/` 源文件一致；
- 无未替换的 `[TODO]`/`[XXX]`/`待补充：`。

> 示例题库只有 36 行，`--coverage` 会按 GB/T 45654 报数量不足，这是故意演示，不是模板错误。

---

## 八、维护

- 法规、国标、属地模板更新时，先改模板，再改示例，再跑校验；
- 新增模板要同步更新本索引和 `SKILL.md` 文档地图；
- 模板版本建议与仓库版本一致；
- 不要在模板中写入真实密钥、个人信息、未脱敏日志。
