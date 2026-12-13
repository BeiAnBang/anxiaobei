# 同类 Skill 调研

> 调研日期：2026-12-14。范围是公开可访问的 Skill 仓库与索引。规模数字来自项目 README 或仓库自述，未逐条复算；许可与链接会变化，引用前请复核。目的是找可迁移的工程做法，不是给项目排名。

## 结论

- 这次共调研 **13 个公开项目**：11 个 Skill 仓库，2 个精选索引。
- 这 13 个里，直接做境内备案 / 登记的只有 **1 个**（`bettermen/algorithm-filing`）；其余集中在通用 Skill 工程、法律、隐私、财税、DevOps 合规。
- 可迁移的做法集中在六件事：自包含目录、平实问法触发、可验证断言、来源逐条可追、上线前预检、贡献友好。
- 没有照搬：多 Skill 市场、通过率营销、自动提交、外部具名审核背书、源码级 PII 扫描。

## 一览

| # | 项目 | 类型 | 规模（自述） | 主要借鉴点 |
|---|---|---|---|---|
| 1 | [anthropics/skills](https://github.com/anthropics/skills) | 官方示例集 | 官方 Skill 示例，按目录自包含 | `SKILL.md` + scripts + references；渐进披露 |
| 2 | [alirezarezvani/claude-skills](https://github.com/alirezarezvani/claude-skills) | 通用 Skill 合集 | 435 个 Skill，13 个宿主 | 用平实问法测试是否被加载，并公开结果 |
| 3 | [Sushegaad/Claude-Skills-Governance-Risk-and-Compliance](https://github.com/Sushegaad/Claude-Skills-Governance-Risk-and-Compliance) | 合规 Skill 集 | 36 个 Skill；180 个用例、902 条断言 | 按框架拆分；用可验证断言评测 |
| 4 | [ThomasMoreAI/legal-skills-open](https://github.com/ThomasMoreAI/legal-skills-open) | 法律 Skill 库 | 18,000+ Skill，54 个法域，410+ 插件 | 多法域目录；贡献友好；不锁定宿主 |
| 5 | [mhfed/vn-law-check](https://github.com/mhfed/vn-law-check) | 上线前合规审计 | 网站 + App，支持 6 个宿主 | 上线前检查清单；先定位风险再给建议 |
| 6 | [goul4rt/lgpd-skills](https://github.com/goul4rt/lgpd-skills) | 隐私工程 Skill 工具包 | 模块化工具包，5 个宿主，带 CI | 模块化拆分；CI 自检；宿主无关 |
| 7 | [goSprinto/compliance-skills](https://github.com/goSprinto/compliance-skills) | 合规 Skill | PII 检测，覆盖 8 部法规 | 在规划、生成、仓库审计阶段自动触发 |
| 8 | [openaccountants/openaccountants](https://github.com/openaccountants/openaccountants) | 财税 Skill 库 | 100+ 经具名会计师审核；34 名会计师、28 个国家/地区、283 个法域 | 每个数字链接官方来源；具名复核；发布前校验 |
| 9 | [BagelHole/DevOps-Security-Agent-Skills](https://github.com/BagelHole/DevOps-Security-Agent-Skills) | DevOps / 安全 Skill 集 | 160+ 个 Skill | 30 秒安装；按目录编目；入口清楚 |
| 10 | [borghei/Claude-Skills](https://github.com/borghei/Claude-Skills) | 通用 Skill 集 | 411 个 Skill | 单入口；按职能编目；一句话说明适用对象 |
| 11 | [bettermen/algorithm-filing](https://github.com/bettermen/algorithm-filing) | 算法备案 Skill | 1 个 Skill，6 个参考文件 | 判型、20 项材料清单、报告框架、驳回、备案后 |
| 12 | [ComposioHQ/awesome-claude-skills](https://github.com/ComposioHQ/awesome-claude-skills) | 精选索引 | 社区 Skill 索引 | 分类索引；安装入口；降低发现成本 |
| 13 | [travisvn/awesome-claude-skills](https://github.com/travisvn/awesome-claude-skills) | 精选索引 | 社区 Skill 索引，标注更新时间 | 标注更新时间；欢迎 PR；索引可维护 |

## 逐项记录

### 1. anthropics/skills

Anthropic 官方的 Skill 示例集。每个 skill 一个目录，核心是 `SKILL.md`，需要时再带脚本和参考文件。

**借鉴**：目录自包含；主文件只放触发条件、流程和输出标准，细节放到 `references/`，避免一次性塞进上下文。

**落点**：`SKILL.md`、`scripts/`、`references/` 的现有分层。

### 2. alirezarezvani/claude-skills

435 个 Skill，覆盖工程、产品、营销、合规、财务等角色，并声称用平实问法逐个验证是否会被加载。

**借鉴**：不要只写“触发词：算法备案”，还要用真实用户会说的话测试；验证结果公开，后续改动能回归。

**落点**：`SKILL.md` 的中英文触发词；`tests/` 里的判型与流程用例。

**没照搬**：多插件市场式的安装与分层。

### 3. Sushegaad/Claude-Skills-Governance-Risk-and-Compliance

按 ISO 27001、SOC 2、GDPR、HIPAA 等框架拆成 36 个 Skill，并用 180 个测试用例、902 条断言做评测。其 README 自述 94% 对 51% 的基线。

**借鉴**：合规结论要能被断言检查；按框架拆能力，比写一份大而全的说明更容易维护。

**落点**：`scripts/validate_pack.py` 的结构与数量校验；`tests/` 的判型、证据、预检用例。

**没照搬**：对外宣称通过率分数。本仓库没有可复现的官方结果数据，不写这类指标。

### 4. ThomasMoreAI/legal-skills-open

18,000+ Skill、54 个法域、410+ 插件，Apache-2.0，强调贡献友好和 no lock-in。

**借鉴**：法域和主题要能增量扩展；贡献流程要短；不把用户锁在某个宿主。

**落点**：`references/laws/local-authorities.csv` 的 32 个地区入口；README 的贡献说明；安装方式保持宿主无关。

**没照搬**：54 个法域。本仓库只做境内备案 / 登记及其周边事项。

### 5. mhfed/vn-law-check

面向越南网站和 App 的上线前合规审计，支持 Claude Code、Cursor、Copilot、Windsurf、Cline、Codex。

**借鉴**：把检查放在上线前，而不是被驳回后；输出先定位风险，再给修改建议。

**落点**：`references/workflow/` 的递交前走查；`anxiaobei/preflight.py` 的阻断项。

**没照搬**：源码级隐私扫描。这不是本仓库的范围。

### 6. goul4rt/lgpd-skills

巴西 LGPD 隐私工程工具包，模块化 Agent Skills，支持 5 个宿主，带 CI。

**借鉴**：模块化拆分；把自检放进 CI；同一套内容在多个宿主里可用。

**落点**：`scripts/selfcheck.sh`；`tests/`；宿主无关的安装说明。

**没照搬**：LGPD 专属条款和葡萄牙语内容。

### 7. goSprinto/compliance-skills

Sprinto 的合规 Skill 集，核心是 PII 检测，覆盖 CCPA、HIPAA、PCI-DSS、COPPA、GLBA、BIPA、FERPA、FTC Act。

**借鉴**：在规划、代码生成、仓库审计阶段自动触发，而不是等用户想起来再问。

**落点**：`SKILL.md` 的触发场景；`references/diagnosis/` 的判型入口。

**没照搬**：PII 扫描器实现。

### 8. openaccountants/openaccountants

财税 Skill 库。每个税率、阈值、期限都链接到官方页面；100+ Skill 经具名会计师审核，README 标注 34 名会计师、28 个国家/地区、283 个法域。

**借鉴**：数字必须能回到官方来源；发布前校验；把“谁复核的”写进流程，而不是只写“仅供参考”。

**落点**：`references/laws/official-sources.csv` 的 28 条来源与 `verified_on`；证据台账的复核人字段；`scripts/validate_pack.py` 的来源校验。

**没照搬**：外部具名审核人背书。本仓库没有认证审核人，改用“来源 + 复核人 + 边界”三件套。

### 9. BagelHole/DevOps-Security-Agent-Skills

160+ 个 DevOps / 安全 Skill，MIT，强调 30 秒安装和按目录编目。

**借鉴**：安装路径要短；目录要能一眼找到入口；不要让用户先读完整份 README。

**落点**：README 的安装段；两张功能卡片图；`promo/` 的一页式素材索引。

**没照搬**：160+ 细分 Skill。本仓库保持一个 Skill、八个阶段。

### 10. borghei/Claude-Skills

411 个 Skill，覆盖董事会、产品、合规审计、代码审查、营销等职能。

**借鉴**：单入口；按职能编目；一句话说明适用对象。

**落点**：README 的“能办什么”表；`SKILL.md` 的角色说明。

**没照搬**：按职能拆成数百个入口。

### 11. bettermen/algorithm-filing

境内算法 / 大模型备案 Skill，6 个参考文件：判型、20 项材料清单、安全评估报告框架、填报流程、驳回应对、备案后合规。README 声明 MIT，但仓库没有 LICENSE 文件。

**借鉴**：备案领域的服务分型、材料清单、报告框架、驳回原因、备案后事项。

**落点**：`references/materials/`、`references/reports/`、`references/workflow/`；`LICENSE` 已署名。

**没照搬**：只给文档、不做本地证据闭环。本仓库在其流程框架上增加了确定性判型、证据台账、组包预检和本地命令。

### 12. ComposioHQ/awesome-claude-skills

社区维护的精选索引，按主题收录 Skill、工具和资源。

**借鉴**：索引本身是产品的一部分；分类、安装入口、一句话说明，能显著降低发现成本。

**落点**：`references/prior-art/` 的调研索引；README 的同类调研表。

**没照搬**：复制整份清单。索引会变，复制很快过期。

### 13. travisvn/awesome-claude-skills

另一份精选索引，标注更新时间，明确欢迎 PR。

**借鉴**：索引要标“最后核对时间”；贡献入口要显眼；过期条目要能被人修。

**落点**：本文件与 CSV 的 `checked_on`；README 的“参与与贡献”。

**没照搬**：复制整份清单。

## 落到本仓库的六条

| 做法 | 来源 | 本仓库位置 |
|---|---|---|
| 自包含目录，主文件只放入口 | anthropics/skills、BagelHole | `SKILL.md`、`scripts/`、`references/` |
| 用平实问法测试触发 | alirezarezvani、Sprinto | `SKILL.md` 触发词、`tests/` |
| 用可验证断言检查结论 | Sushegaad、lgpd-skills | `scripts/validate_pack.py`、`tests/` |
| 每个数字回到官方来源 | OpenAccountants | `references/laws/official-sources.csv`、证据复核人 |
| 上线前预检，不等驳回 | vn-law-check、bettermen | `anxiaobei/preflight.py`、递交前走查 |
| 贡献友好，索引可维护 | ThomasMore、travisvn | README“参与与贡献”、本目录 CSV |

## 没有照搬的做法

- **多 Skill 市场**：用户要先选 skill，再办事。本仓库保持一个 `SKILL.md`，按八阶段推进。
- **通过率营销**：没有可复现的官方结果数据，不写“通过率 94%”这类数字。
- **自动提交 / 自动盖章**：工具只做申报辅助，边界写在 README 和 `SKILL.md`。
- **外部具名审核背书**：没有认证审核人，改用官方来源、复核人字段和明确的边界。
- **源码级 PII 扫描**：不是备案 / 登记的核心路径，不在本仓库范围。

## 覆盖缺口

- 这 13 个里只有 1 个直接做境内备案 / 登记。本调研不能证明“市面上只有一个”，只能证明这次抽样的结果。
- 多数合规 Skill 集中在 GDPR、LGPD、SOC 2、HIPAA 和税务；境内备案的判型、材料、系统填报样例很少。
- 没有找到公开的备案判型评测集。本仓库的测试只覆盖自身规则，不能替代属地口径。
- 各项目的规模数字来自 README，未逐条复算；许可和链接会变，引用前请复核。

## 维护方式

新增或修改条目时，同步更新：

1. `references/prior-art/skill-survey.csv`；
2. 本文件的“一览”“逐项记录”和“调研日期”；
3. 跑 `python3 -m unittest tests.test_prior_art`，确认条目数、链接格式、落点路径没有断。

链接失效、许可变化、规模数字过期，直接开 Issue。无法公开访问、需要登录、或无法确认来源的项目，不收录。
