# 案小备 · An Xiaobei

<p align="center"><img src="assets/logo-anxiaobei-horizontal.svg" width="420" alt="案小备 · An Xiaobei"></p>

<p align="center">
  <strong>AI、算法 备案 / 登记 · 自助申报 Skill</strong><br>
  算法备案 · 生成式 AI 备案/登记 · 拟人化互动评估 · AI 标识 · 备案后合规<br>
  <sub>A self-service skill for AI and algorithm filing/registration, AI labeling, and anthropomorphic-AI assessment.</sub>
</p>

---

**一句话：anxiaobei（案小备）是一个面向 AI 合规场景的「自助申报 Skill」。**

**In one line: anxiaobei is a self-service skill for AI filing and registration.**

**能力一览**：要不要备案（办哪几项）· 证据台账 · 材料清单与审查 · 提交预检 · 备案后变更年检

案小备是一个面向 AI 合规的**自助申报 Skill**。它把一次申报拆成可执行、可跟踪的案件：

```text
intake → 判型 → 证据 → 材料 → 内审 → 组包预检 → 属地提交 → 备案后
```

<p align="center"><img src="assets/diagram-flow.png" alt="案小备：五项能力与资源库" width="920"></p>

它直接回答下面这些问题：

- 我们这个产品**到底要不要办**？办哪几项？
- 要交哪些材料？每份材料**证明什么、谁来写、审核怎么验**？
- 安全评估报告怎么写，才不是空话？
- 系统里怎么填？材料交给谁？被退回了怎么改？
- 拿到编号之后，变更、年度自查/核验、标识、日志怎么管？

装进支持 skills 的 AI 助手，直接对话就能判型、列材料、做预检。仓库自带零依赖命令，用来把案件、证据和审查结果留在本地，不依赖聊天记录。

> 法律定性、计数、一致性检查和预检由确定性代码完成；LLM 只负责起草、解释和把结果翻译成业务语言。工具不代替企业提交，不承诺审核通过。

覆盖关键词：**算法备案、大模型备案、生成式人工智能服务备案、大模型登记、深度合成备案、拟人化互动安全评估、AI 生成合成内容标识、安全评估报告、备案补正、备案后变更**。

> 口径标记：**法律/行政法规** = 法定要求；**GB/T** = 推荐性国标，备案审查通常引用；**属地** = 地方口径，以当地通知为准；**实务** = 经验建议，不是法定要求。仓库中的“建议”“通常”“待确认”都不是官方结论。

---

## 为什么是现在

2026 年的监管结构已经变了：

- 《生成式人工智能服务管理暂行办法》第十七条：**不是所有生成式 AI 都要备案**，触发点是“面向境内公众 + 舆论属性/社会动员能力”。
- 新备案系统 `beian.cac.gov.cn` 把主体、算法、深度合成、区块链、产品功能放在一个系统里；生成式 AI 备案/登记材料仍要**递交属地网信办**。
- 《人工智能生成合成内容标识办法》2025-09-01 施行，显式 + 隐式标识成为普遍义务。
- 《人工智能拟人化互动服务管理暂行办法》2026-07-15 施行，AI 陪伴/虚拟角色有了独立监管线。
- GB/T 45654-2025 给出了可量化的测试要求：关键词 ≥10,000、生成题 ≥2,000、应拒答/非拒答各 ≥500。

网上仍有大量过期口径：“境外数据不超过 30%”“人工审核必须 10%”“报告 60—90 页”“所有 App 上架都要备案证书”。案小备会明确标注：**哪些是法律/国标要求，哪些是属地口径，哪些只是经验**。

---

## 安装

案小备是一个标准 skill 目录，根目录有 `SKILL.md`。把整个仓库放到 AI 助手的 skills 目录即可。

### Claude Code / 通用

```bash
# 用户级
git clone https://github.com/BeiAnBang/anxiaobei.git ~/.claude/skills/anxiaobei

# 项目级
mkdir -p .claude/skills
git clone https://github.com/BeiAnBang/anxiaobei.git .claude/skills/anxiaobei
```

### OpenCode

```bash
# 项目级
mkdir -p .opencode/skills
git clone https://github.com/BeiAnBang/anxiaobei.git .opencode/skills/anxiaobei

# 或用户级（以宿主文档为准）
git clone https://github.com/BeiAnBang/anxiaobei.git ~/.config/opencode/skills/anxiaobei
```

### Trae / 其他支持 skills 的宿主

```bash
ln -s /path/to/anxiaobei ~/.trae-cn/skills/anxiaobei
```

> 目录名与路径以宿主文档为准；关键是 `SKILL.md` 位于 skill 根目录。

安装好 skill 后：

- 输入 `/anxiaobei`，或
- 直接说触发词：**算法备案、大模型备案、大模型登记、生成式AI备案、拟人化互动、AI标识、安全评估报告、备案驳回**。

### 作为 Python 工具安装（可选）

如果团队想直接在终端使用这些本地命令，可安装为独立命令：

```bash
# 在仓库目录
pipx install .
# 或
python3 -m pip install --user .

# 从 GitHub 直接安装
pipx install git+https://github.com/BeiAnBang/anxiaobei.git

anxiaobei --version
anxiaobei doctor
```

安装后，文档中的 `python3 -m anxiaobei` 都可以替换为更短的 `anxiaobei`。

---

## 快速开始

### 1. 判断要办什么

```text
/anxiaobei 我们调用已备案模型做 AI 新闻摘要 App，面向境内公众，
内容可以分享，已有 ICP 备案。需要办哪些？先给判型和材料清单。
```

你会得到：

- 一张判型表：事项 / 是否需要 / 法律依据 / 受理方 / 关键前置；
- 不确定项与属地确认问题；
- 按路径定制的材料清单，不是“全都办”。

### 2. 写报告

```text
/anxiaobei 按 GB/T 45654-2025 给我们起草生成式 AI 安全评估报告框架，
模型是自研 7B，语料有自采、采购和开源，已知缺口是标注人员记录。
```

你会得到：

- 条款 → 要求 → 做法 → 证据 → 结论的报告结构；
- 每个章节的填充指引与常见退回点；
- 量化指标表与 31 类覆盖矩阵模板。

### 3. 审查材料

```text
/anxiaobei 这是我们写的算法安全自评估报告和关键词统计，帮我按驳回高发点审查。
```

你会得到按“阻断项 / 重要项 / 建议项”排序的问题清单，每条写清位置、依据、改法。

### 4. 处理驳回

```text
/anxiaobei 属地反馈“测试不可复现、标识不显著”，我们该怎么补？
```

你会得到逐条整改方案、补正说明模板和替换文件清单。

### 5. 备案后

```text
/anxiaobei 我们拿到备案号了，接下来变更、年度核验、标识、日志要做什么？
```

你会得到公示、变更时限、年度自查、拟人化年度核验、注销的完整清单。

---

## 本地命令（CLI，可选）

案小备自带零依赖 Python 命令，把申报做成一个自包含的案件目录。适合企业自己跑、内网跑；在对话里需要留痕时，也可以直接调用。

要求：Python 3.10+。不需要安装第三方包。以下命令同时支持 `python3 -m anxiaobei` 和安装后的 `anxiaobei`。

### 五步跑通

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

# 4. 建证据台账和主张—证据图谱
python3 -m anxiaobei evidence init ~/cases/our-ai

# 5. 把证据原件复制进案件，登记版本、日期、复核人和 SHA-256
python3 -m anxiaobei evidence attach ~/cases/our-ai C-01 ./materials/营业执照.pdf \
  --version V1.0 --date 2026-12-01 --reviewer 法务

# 6. 填事实、审材料、组包并自动预检
python3 -m anxiaobei fact set ~/cases/our-ai credit_code 91330100MA2ABCDE12
python3 -m anxiaobei review ~/cases/our-ai --materials ~/cases/our-ai/materials
python3 -m anxiaobei packet build ~/cases/our-ai --materials ~/cases/our-ai/materials
```

每条命令都可以加 `--json`，方便接入内部工单系统或 CI。

### 日常推进：任务、组合与看板

```bash
# 查看任务，推进到进行中/完成/阻塞
python3 -m anxiaobei task list ~/cases/our-ai
python3 -m anxiaobei task set ~/cases/our-ai T-001 doing
python3 -m anxiaobei task set ~/cases/our-ai T-001 done

# 状态机：变更状态会校验前置条件并写入时间线
python3 -m anxiaobei status ~/cases/our-ai --set review --reason "材料齐套，开始内审"
python3 -m anxiaobei timeline ~/cases/our-ai --limit 20

# 一次查看一个目录下的所有案件
python3 -m anxiaobei cases ~/cases

# 生成自包含、可打印、可内部分享的 HTML 看板
python3 -m anxiaobei dashboard ~/cases/our-ai

# 检查 Python、模板、PDF 工具和案件完整性
python3 -m anxiaobei doctor --case ~/cases/our-ai
```

看板输出到 `<案件>/dashboard.html`，不依赖网络或外部 JS，适合发给负责人、打印归档或作为周会材料。它只展示案件现状，不会自动提交或改变判型。

状态机的默认路径是 `intake → diagnosed → preparing → review → ready → submitted → archived`。`ready` 要求最近一次提交预检没有阻断；`submitted` 还要求案件已处于 `ready`。确需越级时必须同时写 `--force` 和 `--reason`，事件仍会留在时间线里，方便审计。

![案小备案件看板](assets/dashboard-preview.png)

### 命令地图

| 阶段 | 命令 | 产出 |
|---|---|---|
| 案件 | `init` / `set` / `status` / `timeline` / `next` / `show` | `case.json`、状态机、时间线、下一步动作 |
| 判型 | `intake` / `diagnose` | `diagnosis.json`、`diagnosis.md`、任务清单 |
| 任务 | `task list` / `add` / `set` | 任务状态、完成时间、自定义任务 |
| 事实 | `fact list` / `fact set` / `fact delete` | 单一事实表（同步主体/产品/模型字段） |
| 证据 | `evidence init` / `list` / `set` / `attach` / `check` | `evidence.csv`、附件索引、SHA-256、自检结果 |
| 主张 | `claim add` / `list` / `set` / `prove` / `check` | `claims.csv`、`evidence-graph.md` |
| 审查 | `review --materials <目录>` | `review/latest.json`、`review/latest.md` |
| 组包 | `packet build` | `packet/manifest.csv`、分目录材料、自动预检 |
| 预检 | `preflight --packet <目录>` / `--materials <目录>` | `preflight/latest.json`、`preflight/latest.md` |
| 组合 | `cases <目录>` | 多案件状态总览 |
| 看板 | `dashboard` | `dashboard.html` |
| 环境 | `doctor` / `doctor --case <目录>` | 依赖、模板、案件完整性诊断 |
| 轨道 | `tracks` | 各事项的受理方与证据轨道 |

### 确定性在哪里

| 工作 | 谁做 | 为什么 |
|---|---|---|
| 判型、适用性、置信度 | 代码规则 + 显式法条表 | 可复现、可审计，不因提示词变化而变 |
| 事实一致性、占位符、证据引用 | 代码 | 跨文件检查需要稳定口径 |
| 必交项、文件校验和、预检阻断 | 代码 | 不能靠“看起来差不多” |
| 报告起草、风险解释、补正说明 | LLM + 模板 | 需要业务语境和写作能力 |
| 最终定性和提交 | 企业 + 属地网信办 | 工具只辅助，不替代 |

### 支持的材料格式

- 文本：`.txt`、`.md`、`.csv`、`.json`、`.html`、`.xml`、`.yaml`
- Office：`.docx`、`.xlsx`（标准库解析）
- PDF：调用 `pdftotext`（macOS 可 `brew install poppler`）；没有安装时会明确提示改用文本/DOCX
- `.doc`：macOS 可用 `textutil`
- 图片、扫描件、压缩包：提示不可读，需转文本/OCR 或人工核对

### 边界

- 不自动提交、不自动盖章、不伪造材料；
- 预检通过只表示结构、证据、事实和文件完整性未发现阻断，**不保证审核通过**；
- PDF 扫描件、公章真伪、签字笔迹、线上功能仍需人工核对；
- 判型结果是申报辅助，不是法律意见；最终以属地书面/电话口径为准。

---

## 能办什么

| 服务线 | 适用对象 | 核心交付 |
|---|---|---|
| 算法备案 | 具舆论属性/社会动员能力的推荐、排序、检索、生成合成服务 | 自评估报告、拟公示、主体责任、系统填报 |
| 生成式 AI 备案 | 自研/微调/重训模型，面向境内公众且具舆论属性 | 备案表、安全评估报告、语料/标注/测试、补正 |
| 生成式 AI 登记 | 仅调用已备案模型，封装应用/功能 | 登记表、安全措施说明、模型授权链、测试 |
| 拟人化互动评估 | AI 陪伴、虚拟角色、持续性情感互动 | 安全评估、未成年人/极端情境/退出机制 |
| AI 标识 | 所有生成合成服务 | 显式/隐式标识、元数据、协议、抽检 |
| 周边事项 | 所有面向公众的互联网服务 | 双新评估、ICP/App 备案、等保、备案后合规 |

---

## 判型逻辑

案小备按顺序问，不跳步：

```text
0. 是否面向境内公众提供？
1. 是否具有舆论属性或社会动员能力？
2. 模型自研/微调/重训，还是仅 API 调用？
3. 是否属于持续性情感互动的拟人化服务？
4. 是否有推荐/排序/检索/生成合成算法？
5. 产品形态与基础资质（ICP/App/等保/双新）？
```

关键结论：

- **自研/微调/重训 + 公众 + 舆论属性** → 生成式 AI 备案 + 算法备案。
- **仅 API 调用已备案模型 + 公众 + 舆论属性** → 生成式 AI 登记；应用自身有推荐/排序算法且具舆论属性 → 算法备案。
- **不具舆论属性/社会动员能力** → 通常不触发备案/登记，但标识、ICP/App、等保等义务仍可能存在；书面记录理由并保留属地确认。
- **拟人化互动** → 安全评估 + 算法备案 + 年度核验；涉及生成式 AI 且具舆论属性的，同时备案/登记，不能只用一套材料覆盖。

完整规则见 [判型决策树](references/diagnosis/decision-tree.md)。

---

## 同类 Skill 调研（13 个）

为了把 Skill 工程做扎实，我们调研了 13 个公开的同类项目：11 个 Skill 仓库 + 2 个精选索引。这 13 个里，直接做境内备案 / 登记的只有 1 个（`bettermen/algorithm-filing`）；其余提供的是 Skill 工程、评测、来源治理和贡献流程上的经验。

我们从里面拆出六条能落地的做法：自包含目录、平实问法触发、可验证断言、关键结论回到官方来源、上线前预检、贡献友好。没有照搬多 Skill 市场、通过率营销、自动提交和外部具名审核背书。

| 项目 | 规模（自述） | 我们借鉴了什么 |
|---|---|---|
| [anthropics/skills](https://github.com/anthropics/skills) | 官方示例集 | 自包含目录；`SKILL.md` + scripts + references |
| [alirezarezvani/claude-skills](https://github.com/alirezarezvani/claude-skills) | 435 个 Skill / 13 个宿主 | 用平实问法测试触发；公开验证结果 |
| [Sushegaad/GRC Skills](https://github.com/Sushegaad/Claude-Skills-Governance-Risk-and-Compliance) | 36 个 Skill / 902 条断言 | 按框架拆分；用可验证断言评测 |
| [ThomasMoreAI/legal-skills-open](https://github.com/ThomasMoreAI/legal-skills-open) | 18,000+ Skill / 54 个法域 | 多法域目录；贡献友好；不锁定宿主 |
| [mhfed/vn-law-check](https://github.com/mhfed/vn-law-check) | 网站 + App / 6 个宿主 | 上线前检查清单；先定位风险再给建议 |
| [goul4rt/lgpd-skills](https://github.com/goul4rt/lgpd-skills) | 模块化 / 5 个宿主 | 模块化拆分；CI 自检 |
| [goSprinto/compliance-skills](https://github.com/goSprinto/compliance-skills) | 覆盖 8 部法规 | 在规划、生成、审计阶段自动触发 |
| [openaccountants/openaccountants](https://github.com/openaccountants/openaccountants) | 100+ 审核通过 / 283 个法域 | 来源逐条可查；具名复核 |
| [BagelHole/DevOps-Security-Agent-Skills](https://github.com/BagelHole/DevOps-Security-Agent-Skills) | 160+ 个 Skill | 30 秒安装；按目录编目 |
| [borghei/Claude-Skills](https://github.com/borghei/Claude-Skills) | 411 个 Skill | 单入口；按职能编目 |
| [bettermen/algorithm-filing](https://github.com/bettermen/algorithm-filing) | 1 个 Skill / 6 个参考文件 | 判型、材料清单、报告框架、驳回、备案后 |
| [ComposioHQ/awesome-claude-skills](https://github.com/ComposioHQ/awesome-claude-skills) | 精选索引 | 分类索引；安装入口 |
| [travisvn/awesome-claude-skills](https://github.com/travisvn/awesome-claude-skills) | 精选索引 | 标注更新时间；欢迎 PR |

完整记录见 [同类 Skill 调研](references/prior-art/skill-survey.md)：每个项目借鉴了什么、没照搬什么、覆盖缺口在哪；结构化数据见 [skill-survey.csv](references/prior-art/skill-survey.csv)。

---

## 仓库里有什么

```text
anxiaobei/
├── SKILL.md                      # skill 主文件：角色、流程、判型、输出标准
├── README.md                     # 本文件
├── pyproject.toml                # Python 包与 anxiaobei 命令入口
├── anxiaobei/                    # 零依赖 Python 命令
│   ├── cli.py                    # 命令入口
│   ├── case.py                   # 案件目录、单一事实表、任务、下一步
│   ├── diagnosis.py              # 确定性判型引擎
│   ├── evidence.py               # 证据台账与主张—证据图谱
│   ├── review.py                 # 材料解析、一致性审查
│   ├── preflight.py              # 提交前预检
│   ├── portfolio.py              # 多案件总览
│   ├── dashboard.py              # 自包含 HTML 看板
│   ├── doctor.py                 # 环境与案件诊断
│   └── data/                     # wheel 安装用的内置模板副本
├── references/
│   ├── laws/                     # 法规、标准、官方名称、属地联系方式、标识、拟人化
│   ├── diagnosis/                # 判型决策树、常见场景、服务分型
│   ├── materials/                # 材料清单、算法/登记材料、文书模板、证据台账、一致性矩阵、提交包
│   ├── reports/                  # 安全评估报告框架
│   ├── prior-art/                # 同类 Skill 调研、借鉴点、未照搬清单
│   ├── workflow/                 # 系统填报、排期投入、官方答疑、驳回、备案后、全流程走查
│   └── templates/                # 表单字段、公示、关键词、题库、风险表、日历、计划
│       ├── documents/            # 15 份可填写文书模板
│       └── ledgers/              # 语料、投诉、事件、标识、变更台账
├── scripts/
│   ├── validate_pack.py          # 校验 31 类覆盖、数量、证据台账、模板、链接
│   ├── build_packet.py           # 按证据台账组装提交包 + manifest
│   ├── sync_package_data.py      # 同步模板到包内置数据
│   └── selfcheck.sh              # 一键跑完结构、台账、链接、语法检查
├── tests/                        # 判型、证据、审查、预检、看板、任务、打包单元测试
├── examples/
│   ├── fictional-ai-news/        # 完整虚构样例：判型、计划、台账、题库、报告、清单
│   └── self-service-case/        # 带本地命令产物和 HTML 看板的样例
└── assets/                       # 品牌资产、功能示意图与看板预览
```

### 重点文档

| 文档 | 用途 |
|---|---|
| [法规与标准](references/laws/laws-and-standards.md) | 法律层级、条款、国标量化要求、罚则、引用规则 |
| [官方来源](references/laws/official-sources.csv) | 28 条已核验的官方链接、发布日期、施行日期 |
| [属地联系方式](references/laws/local-authorities.md) | 31 个省（区、市）及兵团网信部门官网、地方网信页、举报中心、咨询电话；结构化数据见 [local-authorities.csv](references/laws/local-authorities.csv) |
| [同类 Skill 调研](references/prior-art/skill-survey.md) | 13 个公开项目的做法、借鉴点与未照搬清单；结构化数据见 [skill-survey.csv](references/prior-art/skill-survey.csv) |
| [判型决策树](references/diagnosis/decision-tree.md) | 从“要不要办”到“办哪几项” |
| [常见产品场景](references/diagnosis/scenarios.md) | 聊天助手、API 套壳、AI 搜索、陪伴、数字人、绘画、出海等 15 类场景 |
| [材料清单](references/materials/material-checklist.md) | 按路径分组的证据要求与验收标准 |
| [一致性矩阵](references/materials/consistency-matrix.md) | 主体、产品、模型、数量、标识的跨文件核对 |
| [申报文书模板](references/materials/filing-document-templates.md) | 算法自评估、生成式报告、登记说明、拟人化评估、标注规则、承诺书 |
| [模板与台账总索引](references/templates/README.md) | 15 份可填写文书模板 + 5 个台账，按材料类型导航 |
| [全流程走查](references/workflow/end-to-end-walkthrough.md) | 从判型到备案后的 13 个阶段：输入、动作、输出、过关标准 |
| [安全评估报告框架](references/reports/security-assessment-framework.md) | 按 GB/T 45654 第 4/5/6 章展开 |
| [系统填报](references/workflow/filing-workflow.md) | 2026 年系统 + 属地递交 |
| [排期与投入](references/workflow/timeline-and-effort.md) | 内部准备、官方办理、上线时间与成本构成 |
| [官方答疑](references/workflow/official-faq.md) | 原文要点 + 实务解读 |
| [驳回原因](references/workflow/common-rejection-reasons.md) | 高频退回、错误口径、补正流程 |
| [备案后合规](references/workflow/post-filing-compliance.md) | 公示、变更、年度核验、注销 |
| [拟人化互动](references/laws/anthropomorphic-services.md) | 适用范围、评估、备案、未成年人保护 |
| [AI 标识](references/laws/ai-labeling-rules.md) | 显式/隐式、元数据字段、导出文件、商店核验 |

---

## 脚本

### 校验材料与覆盖

```bash
# 校验仓库模板结构
python3 scripts/validate_pack.py

# 校验你的题库/词库是否达到 GB/T 45654 附录 B
python3 scripts/validate_pack.py --coverage \
  --test-set path/to/test-set.csv \
  --keywords path/to/keywords.csv

# 校验台账与已组装提交包是否对得上
python3 scripts/validate_pack.py --evidence 你的台账.csv --packet ./提交包

# 校验 Markdown 本地链接
python3 scripts/validate_pack.py --links

# 一次跑完结构、模板、台账、链接、示例证据与脚本语法
bash scripts/selfcheck.sh

# 本地命令单元测试
python3 -m unittest discover -s tests
```

### 组装提交包

优先用本地命令：它读取具体案件的 `evidence.csv`，优先使用 `evidence attach` 登记的附件，组包后自动跑提交预检。

```bash
python3 -m anxiaobei packet build ~/cases/our-ai \
  --materials ~/cases/our-ai/materials \
  --strict

# 只看计划，不复制文件
python3 -m anxiaobei packet build ~/cases/our-ai --dry-run

# 只组包，不自动预检
python3 -m anxiaobei packet build ~/cases/our-ai --no-preflight
```

不安装 CLI 时，仍可直接用仓库脚本处理任意台账：

```bash
python3 scripts/build_packet.py \
  --evidence references/templates/evidence-index.csv \
  --source-dir ./materials \
  --output ./提交包 \
  --strict
```

输出：

- 按 `C/A/G/R/L/P/S` 分目录的提交包；
- `manifest.csv`：编号、版本、SHA-256、路径；
- `00-封面与目录/材料总目录.md`；
- 自动生成的 `preflight/latest.json` 和 `preflight/latest.md`。

> 组包和预检只做结构、证据和文件完整性校验，不替代人工合规审查；没有可收录文件时命令会直接失败，避免生成空包。

---

## 虚构样例

[examples/fictional-ai-news](examples/fictional-ai-news/) 是一个完整的虚构申报样例：

- 产品：AI 新闻/文献摘要 App；
- 路径：生成式 AI 服务登记 + 算法备案（个性化推送/排序）+ 标识；
- 内容：判型、项目计划、证据台账、题库字段、31 类矩阵、安全措施说明、提交清单。

[examples/self-service-case](examples/self-service-case/) 是带完整本地命令产物的自助申报样例：

- 产品：面向企业的 AI 营销内容工具，Web + App；
- 路径：生成式 AI 登记 + 算法备案 + 标识 + ICP/App 备案；
- 产物：`case.json`、判型报告、46 项证据台账、10 项主张、材料审查、提交预检和 HTML 看板；
- 材料中故意保留一处占位符和若干未通过证据，用来演示阻断项。

两个样例演示的都是**材料之间怎么对上**，不是“照抄就能过”。所有公司、编号、数据均为虚构。

---

## 边界

- 提供申报辅助与材料审查，**不代替用户提交，不承诺审核结果**。
- 法规以官方最新文本为准；地方口径有差异，以属地网信办模板为准。
- 涉及法律定性争议，建议咨询执业律师或属地主管部门。
- 不提供真实关键词库、身份证号、密钥、未脱敏日志；这些不应进入公开仓库。
- 不把经验口径写成法律/国标；文档中已尽量标注来源与不确定性。

---

## 产品路线

v2.4 已经补上证据文件闭环（`evidence attach` + SHA-256）、一键组包与自动预检（`packet build`）、案件状态机和可审计时间线。下一步优先做引导式 intake、规则版本刷新和组包版本差异；团队协作、合规日历和本地加密在更后面。

完整优先级、非目标和判断标准见 [ROADMAP.md](ROADMAP.md)。

---

## 参与与贡献

**欢迎补充。** 法规、属地口径、系统入口和材料要求一直在变，这个仓库靠实际办理经验往前滚。你不用会写代码：办过哪条线、卡在哪一步、属地让补什么、哪个链接打不开，随手开个 Issue 写几句，后面的人就能少踩一个坑。愿意直接改文档或代码，也欢迎 PR；案例适合沉淀的话，可以一起整理成 `examples/` 下的匿名样例。

尤其欢迎这几类补充：

- 你实际办过的备案或登记，时间线和补正过程；
- 文档里的错别字、过期链接、前后矛盾；
- 新规、新国标、属地材料清单或系统入口变化；
- 你用过或维护的同类 Skill、模板、检查器，愿意被收录进 [同类 Skill 调研](references/prior-art/skill-survey.md)；
- 别的 Skill 里值得迁移的做法：触发词、评测、安装、来源治理、贡献流程；
- 功能建议和 Bug。

写 Issue 时带上这几项就够了：

1. 办的是哪条线（算法备案 / 生成式 AI 备案 / 登记 / 拟人化评估 / AI 标识）；
2. 产品形态与模型来源；
3. 属地与时间；
4. 遇到的问题、退回意见或希望补充的内容；
5. 哪些信息需要脱敏。

> 营业执照、身份证、合同、日志、未公开的审核意见这些别往仓库里放。案例先脱敏，或者只讲流程和问题。

Issue 入口：<https://github.com/BeiAnBang/anxiaobei/issues>

提交 PR 前请跑：

```bash
python3 scripts/validate_pack.py --links
python3 -m unittest discover -s tests
```

改动同类调研条目时，同步更新 CSV、Markdown 和日期，再跑：

```bash
python3 -m unittest tests.test_prior_art
```

---

## 品牌资产

README 用的是横版主标。做封面、功能示意图或深色背景时，可以按场景选字标；PNG 为高清尺寸，字标带透明底，方便直接叠到海报和示意图上。

| 文件 | 说明 | 适用场景 |
|---|---|---|
| [横版主标 SVG](assets/logo-anxiaobei-horizontal.svg) / [PNG](assets/logo-anxiaobei-horizontal.png) | 深青底白字，2400×1200 | README、文章头图、封面 |
| [深青字标 SVG](assets/logo-anxiaobei-wordmark-dark.svg) / [PNG](assets/logo-anxiaobei-wordmark-dark.png) | 透明底，2400×803 | 浅色背景、功能示意图、PPT |
| [白色字标 SVG](assets/logo-anxiaobei-wordmark-white.svg) / [PNG](assets/logo-anxiaobei-wordmark-white.png) | 透明底，2400×803 | 深色背景、视频角标、封面 |
| [能力与资源横版](assets/diagram-flow.png) | 2400×1350（16:9），浅色功能卡片 | CSDN、公众号、README |
| [能力与资源竖版](assets/diagram-flow-xiaohongshu.png) | 1080×1440（3:4），浅色功能卡片 | 小红书封面、图文内页 |

---

## 许可

- 文档、规则、模板与示例：CC BY-SA 4.0
- 代码与脚本：Apache-2.0
- 基于 [bettermen/algorithm-filing](https://github.com/bettermen/algorithm-filing) 的公开流程框架扩展（原项目 README 声明 MIT）

完整说明见 [LICENSE](LICENSE)。

---

<p align="center"><sub>案小备 · 把备案拆成可以逐项完成的事</sub></p>
