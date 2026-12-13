# 案小备：一个免费开源的中国 AI 备案 / 登记 · 自助 Skill

做 AI 产品，技术上线之后还有一关：备案 / 登记。很多人一开始就卡住，不知道自己的产品要不要办、该办哪几项。

- 我们的产品到底要不要备案？
- 走生成式 AI 备案，还是走登记？
- 材料清单在哪？每份材料证明什么？
- 安全评估报告怎么写才不是空话？
- 被属地退回了，怎么逐条补正？
- 拿到备案号之后，变更、年检、标识、日志怎么管？

案小备（anxiaobei）是一个面向中国 AI 备案 / 登记的**自助申报 Skill**。装进支持 skills 的 AI 助手，直接对话就能判断要办哪几项、列出材料、完成预检；仓库自带零依赖脚本，用来把案件、证据和审查结果留在本地。

项目地址：

```text
https://github.com/BeiAnBang/anxiaobei
```

## 它解决什么问题

案小备把一次申报拆成可执行、可跟踪的案件：

```text
intake → 判型 → 证据 → 材料 → 内审 → 组包预检 → 属地提交 → 备案后
```

![案小备五项能力与资源库](../assets/diagram-flow.png)

*图：免费开源的五项能力与资源库*

它先回答“要不要办、办哪几项”，再往下拆材料、证据和审查动作。材料清单按判型结果生成，不是一份谁都适用的万能清单。

覆盖范围包括：

- 互联网信息服务算法备案
- 生成式人工智能服务备案 / 登记
- 人工智能拟人化互动服务安全评估
- AI 生成合成内容标识
- 双新评估、ICP / App 备案、等保
- 备案后变更、年度核验、注销

## 核心能力

五件事：要不要备案 → 证据台账 → 材料清单与审查 → 提交预检 → 备案后变更年检。

### 确定性判型

判型规则、适用性、置信度由代码和显式法条表完成，不依赖提示词发挥。每个结论带法律依据、受理方、关键前置和待确认项，输入变化后旧报告会被标记过期，需要重跑。

### 证据台账

每份材料有编号、版本、日期、复核人和状态。`evidence attach` 会把原件复制进案件目录，登记文件大小和 SHA-256；必交证据没有复核信息时不能标“通过”。

### 材料审查

支持文本、Markdown、CSV、JSON、HTML、XML、YAML、DOCX、XLSX 等格式。审查会检查占位符、单一事实一致性、证据引用和文件可读性，输出按阻断项、重要项、建议项排序的问题清单。

### 组包与提交预检

按证据编号分目录组装提交包，生成 `manifest.csv` 和材料总目录，并自动运行预检。预检会检查判型是否过期、核心事实、必交证据、主张—证据关系、材料审查结论和文件校验和。

### 案件管理与看板

带案件状态机、时间线、任务列表和多案件总览，可生成自包含 HTML 看板。所有产物落在本地目录，适合内网使用、内部交接和打印归档。

## 安装

把整个仓库放进你所用 AI 助手的 skills 目录即可。目录名与路径以宿主文档为准，关键是 `SKILL.md` 位于 skill 根目录：

```bash
git clone https://github.com/BeiAnBang/anxiaobei.git <skills 目录>/anxiaobei
```

更完整的安装方式，以及零依赖 Python 工具的可选安装，见 README。

装好后直接说触发词即可：**算法备案、大模型备案、大模型登记、生成式AI备案、拟人化互动、AI标识、安全评估报告、备案驳回**。

## 快速开始

```bash
# 1. 建立案件
python3 -m anxiaobei init ~/cases/our-ai \
  --name "AI 营销内容工具" \
  --company "某某科技有限公司" \
  --region "浙江" \
  --product "某某助手"

# 2. 回答判型问题
python3 -m anxiaobei set ~/cases/our-ai \
  intake.serves_prc_public yes \
  intake.public_opinion yes \
  intake.has_generative_ai yes \
  model.origin api \
  model.provider_model_filed yes \
  model.parameters_changed_by_us no \
  product.forms web,app \
  product.user_type business

# 3. 确定性判型
python3 -m anxiaobei diagnose ~/cases/our-ai

# 4. 建证据台账
python3 -m anxiaobei evidence init ~/cases/our-ai

# 5. 审查材料
python3 -m anxiaobei review ~/cases/our-ai \
  --materials ~/cases/our-ai/materials

# 6. 组包并自动预检
python3 -m anxiaobei packet build ~/cases/our-ai \
  --materials ~/cases/our-ai/materials
```

需要 Python 3.10+，不需要安装第三方包。每条命令都支持 `--json`，方便接入内部工单系统或 CI。

## 设计原则

- **确定性的归代码**：判型、事实一致性、必交项、文件校验和、预检阻断不交给 LLM。
- **生成的归 LLM**：报告起草、风险解释、补正说明由模型辅助，但结论要能回到证据。
- **所有结论可追溯**：材料引用台账 ID，证据有版本和 SHA-256，状态变化写入时间线。
- **本地优先**：案件目录、附件和看板都在本地，不依赖外部服务。
- **不承诺通过**：工具只做申报辅助，不代替企业提交，也不代替主管部门审核。

## 免费开源

- 代码与脚本：Apache-2.0
- 文档、规则、模板与示例：CC BY-SA 4.0
- 自带 15 份可填写文书模板、31 类风险覆盖矩阵、31 个省（区、市）及兵团的网信入口
- 附带完整虚构样例，演示判型、证据台账、材料审查、组包预检和 HTML 看板

## 适合谁

- AI 创业团队、独立开发者
- 企业法务、合规、行政
- 做内容聚合、推荐排序、生成式功能的团队
- 想先内部自查，再决定是否请外部服务的企业

## 边界

- 不自动提交、不自动盖章、不伪造材料
- 预检通过只表示结构、证据、事实和文件完整性未发现阻断，不保证审核通过
- 不构成法律意见，最终以属地网信办书面或电话口径为准

## 参与

法规、属地口径、系统入口和材料要求一直在变，仓库也需要跟着更新。

不用会写代码。办过哪条线、卡在哪一步、属地让补什么、哪个链接打不开，随手开个 Issue 写几句就行。愿意直接改文档或代码，也欢迎 PR；案例适合沉淀的话，可以一起整理成匿名样例。

Issue 入口：

```text
https://github.com/BeiAnBang/anxiaobei/issues
```

有问题直接开 Issue，觉得有用点个 Star 就行。
