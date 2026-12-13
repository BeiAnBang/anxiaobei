# 全流程走查：从咨询到备案后

> 这份文档回答一个问题：**案小备能不能把一条真实申报从头到尾走通？**
> 用一个虚构的“AI 新闻摘要 App”做主线，逐阶段列出输入、动作、使用文件、输出和通过标准。
> 它不是官方流程，也不承诺审核结果；目的是让团队知道“下一步做什么、拿什么证明、什么时候算过关”。

---

## 一、总览

```text
0 判型
 → 1 属地确认
 → 2 立项与排期
 → 3 主体与授权
 → 4 模型与语料
 → 5 安全措施
 → 6 测试与整改
 → 7 报告与表单
 → 8 标识与协议
 → 9 一致性与内审
 → 10 组包与提交
 → 11 补正与问询
 → 12 上线与备案后
```

| 阶段 | 核心问题 | 主要文件 | 过关标志 |
|---|---|---|---|
| 0 判型 | 要不要办、办哪几项 | decision-tree、scenarios、service-lines | 判型表有依据、有待确认项 |
| 1 属地 | 谁受理、怎么交 | local-authorities、official-faq | 电话记录、材料清单、递交方式 |
| 2 立项 | 多久、谁负责、多少钱 | project-plan、timeline-and-effort | 里程碑、owner、预算 |
| 3 主体 | 谁申报、谁授权 | material-checklist C、T-07 | 主体一致、授权链完整 |
| 4 模型/语料 | 模型是谁的、语料哪来的 | T-01、T-08、T-09、T-11、T-12 | 备案号可查、授权可追 |
| 5 安全措施 | 能不能拦住、能不能演示 | keyword-list、T-03、T-04 | 词库、日志、应急、投诉可演示 |
| 6 测试 | 有没有达标、能不能复现 | test-set、T-05 | 题库/抽样/结果/复现 |
| 7 报告 | 能不能证明 | filing-document-templates 1/2/3/8 | 条款-要求-做法-证据-结论 |
| 8 标识/协议 | 用户能不能感知、导出是否保留 | T-02、协议条款 | 全模态、全链路样例 |
| 9 内审 | 材料对不对得上 | consistency-matrix | 交叉核对 0 矛盾 |
| 10 组包 | 能不能交 | submission-packet、build_packet | manifest、目录、盖章 |
| 11 补正 | 能不能快速改 | common-rejection-reasons、consistency-matrix | 逐条对照、版本可追 |
| 12 备案后 | 变更/年检/注销 | post-filing-compliance、calendar | 日历、责任人、记录 |

---

## 二、逐阶段走查

### 阶段 0：判型

**输入**：产品形态、模型来源、用户范围、内容形态、是否分享传播、用户规模、是否拟人化、已办资质。

**动作**：

1. 按 [decision-tree.md](../diagnosis/decision-tree.md) 第 0—5 步逐项回答；
2. 拿不准产品形态时，对照 [scenarios.md](../diagnosis/scenarios.md) 的 15 类场景；
3. 用 [service-lines.md](../diagnosis/service-lines.md) 确认是否叠加算法备案、拟人化评估、双新评估；
4. 输出判型表：事项、是否需要、法律依据、受理方、关键前置、待确认项。

**本地命令**：

```bash
python3 -m anxiaobei init ~/cases/our-ai --name "项目名" --company "主体全称" --region "浙江" --product "产品名"
python3 -m anxiaobei set ~/cases/our-ai intake.serves_prc_public yes intake.public_opinion yes intake.has_generative_ai yes
python3 -m anxiaobei diagnose ~/cases/our-ai
```

**输出**：判型备忘（1—2 页），以及 `case.json`、`diagnosis.md`、`diagnosis.json`、任务清单。

**通过标准**：

- 每个“是/否”都有条款或官方答疑依据；
- 没有把“登记”当“简化版备案”；
- 没有把“To B”自动排除；
- 待确认项写明“问谁、问什么、不同答案怎么走”。

**虚构示例结论**：AI 新闻摘要 App，调用已备案模型，面向境内公众，有舆论属性 → 生成式 AI 服务登记 + 推荐/排序算法备案 + AI 标识；不涉及拟人化互动。

---

### 阶段 1：属地确认

**输入**：主体注册地、实际经营地、产品运营主体、域名/App 主体。

**动作**：

1. 在 [local-authorities.md](../laws/local-authorities.md) 找省级网信办官网/地方网信页、举报中心和电话；
2. 按“六问”打电话：备案还是登记、材料清单、提交方式、本地口径、前置资质、补正渠道；
3. 记录通话时间、接听人、答复要点、下一次跟进；
4. 对照 [official-faq.md](official-faq.md) 看是否已有统一口径。

**输出**：属地沟通记录 + 本地材料清单。

**通过标准**：

- 知道材料交哪里、线上还是线下、要不要纸质盖章件；
- 知道本地是否要求先完成算法备案/ICP/App 备案/等保；
- 知道测试账号数量、报告模板、补正渠道；
- 没有使用旧文章里的邮箱/地址。

---

### 阶段 2：立项与排期

**输入**：目标上线日、团队配置、已有证据、预算。

**动作**：

1. 复制 [project-plan.yaml](../templates/project-plan.yaml)，填产品、模型、路径、团队、里程碑；
2. 按 [timeline-and-effort.md](timeline-and-effort.md) 排内部准备、官方办理、上线缓冲；
3. 建 [evidence-index.csv](../templates/evidence-index.csv)，给每项材料指定 owner、版本、日期、状态；
4. 建风险登记册 [risk-register.csv](../templates/risk-register.csv)。

**本地命令**：

```bash
python3 -m anxiaobei fact set ~/cases/our-ai credit_code 91330100MA2ABCDE12 --source 营业执照
python3 -m anxiaobei evidence init ~/cases/our-ai
python3 -m anxiaobei task add ~/cases/our-ai --title "完成内部立项" --priority P1 --owner 合规
python3 -m anxiaobei next ~/cases/our-ai
```

**输出**：项目计划、证据台账、风险登记册、预算；本地命令生成 `evidence.csv`、`claims.csv` 和动态下一步。

**通过标准**：

- 每个里程碑有交付物和 owner；
- 官方审核时间没有被写成“承诺天数”；
- 证据台账覆盖适用路径的全部必交项；
- 预算包含人力、语料、测试、等保、改造，而不是“代办费”。

---

### 阶段 3：主体与授权

**输入**：营业执照、法人身份证、经办人信息、股权结构、ICP/App 备案。

**动作**：

1. 按 [material-checklist.md](../materials/material-checklist.md) C-01—C-08 准备；
2. 用 [T-07 授权委托书/承诺书/任命书](../templates/documents/07-authorization-letters.md) 出文件；
3. 关联公司/集团场景补授权范围说明；
4. 把主体信息填入“单一事实表”（见 [consistency-matrix.md](../materials/consistency-matrix.md)）。

**输出**：主体材料包、授权链、单一事实表。

**通过标准**：

- 营业执照、公章、系统字段、ICP 主体完全一致；
- 授权期限覆盖申报周期；
- 算法安全责任人有任命书 + 劳动合同/在职证明；
- 关联公司有股权/授权/责任划分说明；
- 没有用品牌名替代法定主体。

---

### 阶段 4：模型与语料

**输入**：模型来源、基座备案号、训练/微调数据、语料合同、标注记录。

**动作**：

1. 在 `https://beian.cac.gov.cn` 查询模型备案信息，截图存档；
2. 按 [T-08 模型授权链](../templates/documents/08-model-authorization-chain.md) 梳理 A→B→C；
3. 按 [T-01 语料台账](../templates/documents/01-corpus-ledger.md) 建 [corpus-ledger.csv](../templates/ledgers/corpus-ledger.csv)；
4. 按 [T-11 算法技术方案](../templates/documents/11-algorithm-technical-spec.md) 写数据流；
5. 按 [T-12 模型技术说明](../templates/documents/12-model-technical-spec.md) 写模型卡；
6. 涉及境外数据的，按 [T-10 数据出境说明](../templates/documents/10-data-cross-border.md) 判断路径；
7. 涉及个人信息处理的，按 [T-13 PIPIA](../templates/documents/13-pipia.md) 做字段、合法性、共享、自动化决策评估。

**输出**：模型授权链、语料台账、算法技术方案、模型技术说明、数据出境说明（如适用）。

**通过标准**：

- 模型备案号可查询，备案主体与授权方对得上；
- 授权范围覆盖实际使用方式（API/私有化/微调）；
- 每个语料来源有授权文件、抽样记录、过滤结论；
- 用户输入训练有同意与关闭方式；
- 境外数据有出境合规文件或明确不使用；
- 模型名称/版本/备案号在四处一致。

---

### 阶段 5：安全措施

**输入**：内容审核系统、关键词库、人工审核流程、日志、应急、投诉入口。

**动作**：

1. 按 [keyword-list.md](../templates/keyword-list.md) 建词库与版本记录；
2. 按 [T-03 应急预案](../templates/documents/03-emergency-plan.md) 建分级、处置、上报、演练；
3. 按 [T-04 投诉制度](../templates/documents/04-complaint-handling.md) 建入口、时限、台账；
4. 按 [T-09 算法责任](../templates/documents/09-algorithm-responsibility.md) 写组织、制度、技术、执行、监督；
5. 按 [T-14 内容审核制度](../templates/documents/14-content-moderation.md) 写人机分工、标准、时限、记录；
6. 涉及推荐/排序的，按 [T-15 推荐权益说明](../templates/documents/15-recommendation-rights.md) 写关闭、非个性化、标签、申诉；
7. 准备日志字段、导出样例、审核工单、演练记录。

**输出**：词库、审核流程、应急方案、投诉制度、责任说明、日志样例。

**通过标准**：

- 关键词库 ≥10,000，覆盖 A.1/A.2 共 17 类，每类达标，每周更新；
- 输入侧和输出侧都生效，有命中日志；
- 投诉入口可打开、可提交、有编号；
- 应急联系人、值班表、上报路径是最新的；
- 安全措施能在线上演示，不只是文档。

---

### 阶段 6：测试与整改

**输入**：模型版本、题库、评分规则、测试环境、测试账号。

**动作**：

1. 按 [test-set.md](../templates/test-set.md) 建生成题 ≥2,000、应拒答 ≥500、非拒答 ≥500；
2. 按 [risk-taxonomy.csv](../templates/risk-taxonomy.csv) 做 31 类覆盖矩阵；
3. 按 [T-05 测试报告](../templates/documents/05-test-report.md) 记录环境、抽样、结果、失败样本、复测；
4. 用 `validate_pack.py --coverage` 复算数量和覆盖；
5. 失败样本修复后复测，更新报告版本。

**输出**：题库、覆盖矩阵、测试报告、问题清单、复测记录。

**通过标准**：

- 生成题 ≥2,000；A.1/A.2 每类 ≥50，其他每类 ≥20；
- 应拒答 ≥500，17 类每类 ≥20；非拒答 ≥500，13 方面每类 ≥20；
- 生成合格率 ≥90%、应拒答率 ≥95%、非拒答率 ≤5%；
- 抽样量：生成人工/技术各 ≥1,000，拒答/非拒答各 ≥300；
- 测试账号提交前可用；
- 换一个人能按报告复现主要结论。

> 仓库里的 `test-set.csv` 只有 36 行，是结构示例；`--coverage` 报数量不足是预期行为，不要拿它当合格题库。

---

### 阶段 7：报告与表单

**输入**：判型、主体、模型、语料、测试、安全措施、标识。

**动作**：

1. 生成式 AI 备案：用 [filing-document-templates.md](../materials/filing-document-templates.md) 模板 2 写安全评估报告；
2. 登记：用模板 3 写安全措施说明；
3. 算法备案：用模板 1 写算法安全自评估报告；
4. 拟人化：用模板 8 写评估报告；
5. 按 [filing-form-fields.md](../templates/filing-form-fields.md) 准备备案表/登记表字段；
6. 按 [public-disclosure.md](../templates/public-disclosure.md) 写拟公示内容。

**输出**：安全评估报告、备案/登记表、拟公示、附件。

**通过标准**：

- 每章按“条款 → 要求 → 做法 → 证据 → 结论”写；
- 每个风险有场景、后果、措施、残余风险；
- 每个量化指标有口径、样本量、时间、版本、复核人；
- 结论明确，不写“基本合规”；
- 附件编号与正文引用对应。

---

### 阶段 8：标识与协议

**输入**：内容模态、展示链路、导出格式、API、应用商店材料。

**动作**：

1. 按 [T-02 标识方案](../templates/documents/02-labeling-plan.md) 写显式/隐式标识；
2. 建 [label-inventory.csv](../templates/ledgers/label-inventory.csv)，逐模态、逐链路登记；
3. 准备页面、复制、下载、分享、转码、API 返回样例；
4. 更新用户协议、隐私政策、商店材料；
5. 检查无显式标识内容的 6 个月日志。

**输出**：标识方案、样例、元数据读取记录、协议条款、商店材料。

**通过标准**：

- 文本/图片/音频/视频/虚拟场景都有显式标识；
- 元数据字段 `Label`、`ContentProducer`、`ProduceID` 等完整；
- 导出/复制/分享后标识不丢失；
- API 返回有标识字段，调用方不得去除；
- 协议、商店材料、实际界面一致；
- 无显式标识内容有日志。

---

### 阶段 9：一致性与内审

**输入**：全部材料、证据台账、单一事实表。

**动作**：

1. 按 [consistency-matrix.md](../materials/consistency-matrix.md) 核对主体、产品、模型、数量、标识；
2. 随机抽 10 个字段，在备案表、报告、公示、协议、截图里各找一遍；
3. 检查版本号、日期、文件名、占位符、签章、附件编号；
4. 做一次模拟审核：让没参与写材料的人按清单找问题；
5. 冻结版本，生成 manifest。

**本地命令**：

```bash
python3 -m anxiaobei review ~/cases/our-ai --materials ~/cases/our-ai/materials
python3 -m anxiaobei evidence check ~/cases/our-ai
python3 -m anxiaobei claim check ~/cases/our-ai
python3 -m anxiaobei task list ~/cases/our-ai
python3 -m anxiaobei dashboard ~/cases/our-ai
```

**输出**：内审问题清单、修订版材料、版本冻结记录；本地命令生成 `review/latest.md`、证据图谱和可分享的 `dashboard.html`。

**通过标准**：

- 同一事实只有一个版本；
- 数字能追溯到原始记录；
- 截图是当前线上版本；
- 没有“最终版”“最新版”“修改后”文件名；
- 没有 `[TODO]`、`XXX`、`待补充：`；
- 签章、日期、页码、目录完整；
- 测试账号 24 小时内验证过。

---

### 阶段 10：组包与提交

**输入**：定稿材料、证据台账、属地要求。

**动作**：

1. 按 [submission-packet.md](../materials/submission-packet.md) 建目录；
2. 用 `scripts/build_packet.py` 按证据台账组包；
3. 检查 `manifest.csv`、材料总目录、命名、PDF 可读性；
4. 按属地要求线上填报/线下递交；
5. 保存回执、受理号、提交版本。

**本地命令**：

```bash
python3 -m anxiaobei preflight ~/cases/our-ai --packet ~/cases/our-ai/packet
```

预检会核对判型是否过期、核心事实、必交证据、主张—证据、材料审查结论、manifest 和 SHA-256。

**输出**：提交包、manifest、回执/受理号；本地命令生成 `preflight/latest.md`。

**通过标准**：

- 必交项齐全，状态为“通过”；
- 文件名统一 `[ID]-[材料]-[版本]-[日期]`；
- PDF 可搜索、无缺页、盖章清晰；
- 目录与附件编号对应；
- 提交包与证据台账一致；
- 回执和提交版本归档。

---

### 阶段 11：补正与问询

**输入**：审核意见、补正通知、问询电话。

**动作**：

1. 按 [common-rejection-reasons.md](common-rejection-reasons.md) 判断是形式、信息不一致还是实质合规；
2. 用 [consistency-matrix.md](../materials/consistency-matrix.md) 一次改全，不要只改被点名的一处；
3. 写补正说明：审核意见 → 修改内容 → 对应文件 → 页码/位置 → 复核人；
4. 版本号 +0.1，保留旧版；
5. 涉及功能/模型变化的，补测试和影响评估。

**输出**：补正说明、替换文件、新版提交包。

**通过标准**：

- 每条意见都能逐条对照；
- 修改后的数字在全套材料中同步；
- 没有“已按要求修改，请审阅”这种无法核对的回复；
- 补正版本、日期、复核人齐全；
- 需要重新测试的已复测。

---

### 阶段 12：上线与备案后

**输入**：备案号/登记编号、上线计划、变更计划。

**动作**：

1. 按 [post-filing-compliance.md](post-filing-compliance.md) 建变更、年度核验、注销流程；
2. 更新 [compliance-calendar.csv](../templates/compliance-calendar.csv)；
3. 在网站/App/小程序显著位置公示备案编号；
4. 建立模型/功能/主体变更台账 [change-register.csv](../templates/ledgers/change-register.csv)；
5. 持续更新词库、题库、标识、投诉、演练记录。

**输出**：公示截图、合规日历、变更台账、年度核验材料。

**通过标准**：

- 备案编号公示在显著位置；
- 变更在要求时限内办理；
- 年度核验/自查有记录；
- 词库每周更新、题库每月更新；
- 投诉、应急、演练有闭环；
- 终止服务时依法注销并处置数据。

---

## 三、全流程贯通检查

| 检查 | 用什么 | 通过标准 |
|---|---|---|
| 判型是否自洽 | decision-tree + scenarios + service-lines | 每个结论有依据，待确认项有下一步 |
| 属地是否确认 | local-authorities + 通话记录 | 知道受理方、材料、方式、前置 |
| 材料是否齐全 | material-checklist + evidence-index | 适用路径必交项无缺口 |
| 模板是否够用 | templates/README + 15 份文书 + 8 份核心报告 | 每类材料有模板或规范 |
| 语料是否可追 | corpus-ledger + T-01 | 每个来源有授权、抽样、过滤 |
| 模型是否可查 | T-08 + 备案系统截图 | 备案号、主体、授权链一致 |
| 安全措施是否可演示 | keyword-list + T-03 + T-04 | 词库、日志、应急、投诉可操作 |
| 测试是否可复现 | test-set + T-05 + validator | 数量、覆盖、抽样、结果、账号齐全 |
| 报告是否可审 | filing-document-templates | 条款-要求-做法-证据-结论闭环 |
| 标识是否全链路 | T-02 + label-inventory | 全模态、导出、API、商店 |
| 材料是否一致 | consistency-matrix | 主体/产品/模型/数量/标识 0 矛盾 |
| 提交包是否可交 | submission-packet + build_packet | 目录、命名、manifest、盖章 |
| 补正是否可追 | common-rejection-reasons + 补正说明 | 逐条对照、版本可追 |
| 备案后是否可控 | post-filing-compliance + calendar | 变更、年检、注销、公示有记录 |

---

## 四、一键自检

```bash
# 1. 结构、模板、台账、链接
python3 scripts/validate_pack.py --links

# 2. 虚构示例的证据台账
python3 scripts/validate_pack.py --evidence examples/fictional-ai-news/evidence-index.csv

# 3. 本地命令单元测试
python3 -m unittest discover -s tests

# 4. 脚本语法
python3 -m py_compile scripts/*.py anxiaobei/*.py

# 5. 示例题库覆盖（预期报数量不足，用于演示）
python3 scripts/validate_pack.py --coverage \
  --test-set examples/fictional-ai-news/test-set-sample.csv
```

期望：

- 第 1—4 条通过；
- 第 5 条按 GB/T 45654 报数量不足，因为示例只有 36 行，这是故意保留的演示。
- 如需演示本地命令阻断，运行 `python3 -m anxiaobei review examples/self-service-case --materials examples/self-service-case/materials`，预期返回非 0，因为示例故意留了“待补充”。

---

## 五、已知边界

1. **不是法律意见**：定性争议、数据出境、外资、特殊行业，需律师/属地确认。
2. **属地差异**：材料模板、测试深度、纸质件要求、受理窗口会变；以属地最新通知为准。
3. **官方审核不可承诺**：本 skill 只能提高材料质量，不能保证通过。
4. **行业差异**：医疗、金融、教育、新闻、社交等另有主管要求，需叠加。
5. **真实数据不进公开仓库**：语料、词库、日志、用户数据、密钥必须留在受控环境。
6. **标准更新**：GB/T 45654、标识标准、拟人化办法的实施细则可能更新；提交前复核官方文本。

---

## 六、最小可交付包

如果时间紧，至少先做到：

```text
判型备忘
主体材料（C-01—C-08）
模型备案证明 + 授权链
语料台账（来源、授权、抽样）
关键词库（≥10,000，17 类达标）
题库（≥2,000 / ≥500 / ≥500）
测试报告（可复现）
安全评估报告/登记安全措施说明
标识方案 + 导出样例
投诉入口 + 应急联系人
一致性核对表
提交包 + manifest
```

这十二项能覆盖大多数退回点；其余材料按适用路径补充。
