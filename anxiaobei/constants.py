"""共享常量：案件字段、路径、枚举与法条引用。"""

from __future__ import annotations

from pathlib import Path

SCHEMA_VERSION = "1.0"
CASE_FILE = "case.json"
DIAGNOSIS_JSON = "diagnosis.json"
DIAGNOSIS_MD = "diagnosis.md"
EVIDENCE_CSV = "evidence.csv"
CLAIMS_CSV = "claims.csv"
REVIEW_DIR = "review"
PREFLIGHT_DIR = "preflight"
GRAPH_MD = "evidence-graph.md"

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(__file__).resolve().parent / "data"


def _template_path(name: str, canonical: Path) -> Path:
    """优先使用仓库最新模板；安装为 wheel 时退回包内置数据。"""
    if canonical.exists():
        return canonical
    packaged = DATA_DIR / name
    return packaged if packaged.exists() else canonical


TEMPLATE_EVIDENCE = _template_path(
    "evidence-index.csv", REPO_ROOT / "references/templates/evidence-index.csv"
)
TEMPLATE_CLAIMS = _template_path(
    "claims-template.csv", REPO_ROOT / "references/templates/claims-template.csv"
)
LOCAL_AUTHORITIES = _template_path(
    "local-authorities.csv", REPO_ROOT / "references/laws/local-authorities.csv"
)

YES_NO_UNKNOWN = ("yes", "no", "unknown")
YES_NO = ("yes", "no")
MODEL_ORIGINS = (
    "self-trained",
    "fine-tuned",
    "api",
    "open-source-deployed",
    "none",
    "unknown",
)
USER_TYPES = ("public", "business", "internal", "mixed", "unknown")
FORMS = ("web", "app", "miniprogram", "api", "offline", "unknown")
MODALITIES = ("text", "image", "audio", "video", "digital_human", "3d", "unknown")
ALGORITHM_TYPES = (
    "generation",
    "deep_synthesis",
    "recommendation",
    "ranking",
    "retrieval",
    "scheduling",
    "none",
    "unknown",
)
SECTORS = (
    "news",
    "social",
    "forum",
    "live",
    "short_video",
    "education",
    "medical",
    "finance",
    "ecommerce",
    "game",
    "other",
    "unknown",
)
EXISTING_KEYS = (
    "icp",
    "app_record",
    "algorithm_filing",
    "genai_filing",
    "genai_registration",
    "mlps",
    "double_new",
)

EVIDENCE_HEADERS = [
    "evidence_id",
    "track",
    "material",
    "required",
    "owner",
    "file_name",
    "version",
    "date",
    "status",
    "reviewer",
    "notes",
]
CLAIM_HEADERS = [
    "claim_id",
    "track",
    "section",
    "claim",
    "claim_type",
    "evidence_ids",
    "status",
    "owner",
    "notes",
]
CLAIM_TYPES = ("事实", "依据", "措施", "测试", "结果")
CLAIM_STATUS = ("待证", "已证", "不适用")
EVIDENCE_STATUS = ("待准备", "准备中", "待审", "通过", "不通过", "不适用")
EVIDENCE_REQUIRED = ("必交", "条件", "建议")
EVIDENCE_FILES_DIR = "evidence-files"
ATTACHMENTS_JSON = "attachments.json"
CASE_STATUSES = ("intake", "diagnosed", "preparing", "review", "ready", "submitted", "archived")
CASE_STATUS_LABELS = {
    "intake": "信息收集",
    "diagnosed": "已判型",
    "preparing": "材料准备",
    "review": "内审中",
    "ready": "可提交",
    "submitted": "已提交",
    "archived": "已归档",
}
TASK_STATUSES = ("open", "doing", "blocked", "done")
TASK_PRIORITIES = ("P0", "P1", "P2", "P3")
PREFLIGHT_RESULT_LABELS = {
    "ready": "可提交",
    "ready_with_warnings": "有警告",
    "blocked": "阻断",
}

TRACKS = {
    "genai_filing": {
        "name": "生成式人工智能服务备案",
        "short": "生成式 AI 备案",
        "evidence": "GENAI-FILING",
        "authority": "属地网信办",
    },
    "genai_registration": {
        "name": "生成式人工智能服务登记",
        "short": "生成式 AI 登记",
        "evidence": "GENAI-REG",
        "authority": "属地网信办",
    },
    "algorithm_filing": {
        "name": "互联网信息服务算法备案",
        "short": "算法备案",
        "evidence": "ALGO",
        "authority": "国家/属地网信办",
    },
    "persona_assessment": {
        "name": "人工智能拟人化互动服务安全评估",
        "short": "拟人化互动评估",
        "evidence": "PERSONA",
        "authority": "省级网信办",
    },
    "labeling": {
        "name": "人工智能生成合成内容标识",
        "short": "AI 内容标识",
        "evidence": "LABEL",
        "authority": "自查 + 应用商店/传播平台核验",
    },
    "icp": {
        "name": "ICP 备案",
        "short": "ICP 备案",
        "evidence": "COMMON",
        "authority": "省通信管理局",
    },
    "app_record": {
        "name": "App 备案",
        "short": "App 备案",
        "evidence": "COMMON",
        "authority": "工业和信息化部",
    },
    "mlps": {
        "name": "网络安全等级保护",
        "short": "等保",
        "evidence": "COMMON",
        "authority": "公安机关",
    },
    "pipia": {
        "name": "个人信息保护影响评估",
        "short": "PIPIA",
        "evidence": "COMMON",
        "authority": "企业内部",
    },
    "cross_border": {
        "name": "数据出境合规",
        "short": "数据出境",
        "evidence": "COMMON",
        "authority": "网信部门",
    },
    "double_new": {
        "name": "具有舆论属性或社会动员能力的互联网信息服务安全评估",
        "short": "双新评估",
        "evidence": "COMMON",
        "authority": "属地网信办/公安",
    },
    "post_filing": {
        "name": "备案后变更与年度合规",
        "short": "备案后",
        "evidence": "POST",
        "authority": "网信办/工信部",
    },
}

BASIS = {
    "genai": {
        "law": "《生成式人工智能服务管理暂行办法》",
        "article": "第十七条",
        "url": "https://www.cac.gov.cn/2023-07/13/c_1690898327029107.htm",
        "note": "具有舆论属性或社会动员能力的生成式 AI 服务，应开展安全评估并履行备案/变更/注销手续。",
    },
    "algorithm": {
        "law": "《互联网信息服务算法推荐管理规定》",
        "article": "第二十四条",
        "url": "https://www.cac.gov.cn/2022-01/04/c_1642894606364259.htm",
        "note": "具有舆论属性或社会动员能力的算法推荐服务提供者，应办理备案及变更、注销手续。",
    },
    "deep_synthesis": {
        "law": "《互联网信息服务深度合成管理规定》",
        "article": "第十九条",
        "url": "https://www.cac.gov.cn/2022-12/11/c_1672221949354811.htm",
        "note": "具有舆论属性或社会动员能力的深度合成服务提供者，按算法推荐规定履行备案手续。",
    },
    "persona": {
        "law": "《人工智能拟人化互动服务管理暂行办法》",
        "article": "第二十二条、第二十六条",
        "url": "https://www.cac.gov.cn/2026-04/10/c_1777558395078289.htm",
        "note": "特定情形应开展安全评估并向省级网信部门提交报告；并按算法推荐规定办理算法备案与年度核验。",
    },
    "labeling": {
        "law": "《人工智能生成合成内容标识办法》",
        "article": "第四条至第七条",
        "url": "https://www.cac.gov.cn/2025-03/14/c_1743654684782215.htm",
        "note": "生成合成内容应同时落实显式标识和隐式标识；导出、复制、下载等场景不得丢失标识。",
    },
    "icp": {
        "law": "《互联网信息服务管理办法》",
        "article": "第四条、第七条",
        "url": "https://www.gov.cn/gongbao/content/2000/content_60531.htm",
        "note": "经营性互联网信息服务实行许可制度；非经营性互联网信息服务实行备案制度。",
    },
    "app_record": {
        "law": "《移动互联网应用程序信息服务管理规定》及 App 备案要求",
        "article": "备案相关条款",
        "url": "https://beian.miit.gov.cn/",
        "note": "App 主办者应依法履行备案手续；具体字段以工信部备案系统为准。",
    },
    "mlps": {
        "law": "《中华人民共和国网络安全法》",
        "article": "第二十一条",
        "url": "http://www.npc.gov.cn/npc/c2/c30834/202510/t20251028_449048.html",
        "note": "网络运营者应按网络安全等级保护制度要求履行安全保护义务；定级以公安机关及测评机构意见为准。",
    },
    "pipia": {
        "law": "《中华人民共和国个人信息保护法》",
        "article": "第五十五条、第五十六条",
        "url": "http://www.npc.gov.cn/npc/c30834/202108/a8c4e3672c74491a80b53a172bb753fe.shtml",
        "note": "处理敏感个人信息、利用个人信息进行自动化决策、委托处理、共享、出境等情形，应事前开展个人信息保护影响评估并记录。",
    },
    "data_export": {
        "law": "《中华人民共和国个人信息保护法》《网络数据安全管理条例》",
        "article": "个人信息出境相关条款",
        "url": "https://www.gov.cn/zhengce/content/202409/content_6977766.htm",
        "note": "向境外提供个人信息或重要数据，应判断适用安全评估、标准合同、认证等路径。",
    },
    "double_new": {
        "law": "《具有舆论属性或社会动员能力的互联网信息服务安全评估规定》",
        "article": "第二条、第三条",
        "url": "https://www.cac.gov.cn/2018-11/15/c_1123716072.htm",
        "note": "具有舆论属性或社会动员能力的信息服务上线新应用、新功能等情形，应按规定开展安全评估。",
    },
    "post_filing": {
        "law": "《互联网信息服务算法推荐管理规定》《生成式人工智能服务管理暂行办法》",
        "article": "变更、注销与年度核验相关条款",
        "url": "https://beian.cac.gov.cn/",
        "note": "备案/登记不是一次性动作；变更、注销、年度核验、标识、日志和应急需持续管理。",
    },
}

# 关键问题。key 使用案件 JSON 的点路径，便于 CLI 设置。
QUESTIONS = [
    {
        "key": "intake.serves_prc_public",
        "label": "是否向中国境内公众提供服务？",
        "choices": YES_NO_UNKNOWN,
        "priority": "P0",
        "why": "决定是否适用境内生成式 AI、算法备案和拟人化监管。",
    },
    {
        "key": "intake.public_opinion",
        "label": "服务是否具有舆论属性或社会动员能力？",
        "choices": YES_NO_UNKNOWN,
        "priority": "P0",
        "why": "这是生成式 AI 备案/登记和算法备案的法定触发点，不是所有 AI 都要备案。",
    },
    {
        "key": "intake.has_generative_ai",
        "label": "产品是否生成文本、图片、音频、视频等新内容？",
        "choices": YES_NO_UNKNOWN,
        "priority": "P0",
        "why": "决定是否落入生成式 AI 与内容标识义务。",
    },
    {
        "key": "model.origin",
        "label": "模型来源是什么？",
        "choices": MODEL_ORIGINS,
        "priority": "P0",
        "why": "自研/微调/开源部署通常走备案；仅调用已备案模型通常走登记。",
    },
    {
        "key": "model.provider_model_filed",
        "label": "若调用 API，被调用模型是否已在境内备案？",
        "choices": YES_NO_UNKNOWN,
        "priority": "P0",
        "why": "调用未备案模型不能直接完成生成式 AI 登记。",
    },
    {
        "key": "model.parameters_changed_by_us",
        "label": "你们是否对模型参数做过微调、重训或继续预训练？",
        "choices": YES_NO_UNKNOWN,
        "priority": "P0",
        "why": "参数发生变化通常不能按“仅调用已备案模型”登记。",
    },
    {
        "key": "intake.persistent_emotional_interaction",
        "label": "是否提供持续性的情感陪伴、角色扮演或情感支持？",
        "choices": YES_NO_UNKNOWN,
        "priority": "P0",
        "why": "拟人化互动是独立监管线，上线或增设功能即可能触发安全评估。",
    },
    {
        "key": "intake.algorithm_types",
        "label": "产品涉及哪些算法能力？",
        "choices": ALGORITHM_TYPES,
        "priority": "P1",
        "why": "算法类型是技术分类；是否备案仍看舆论属性/社会动员能力。",
    },
    {
        "key": "product.forms",
        "label": "产品以什么形态提供服务？",
        "choices": FORMS,
        "priority": "P1",
        "why": "决定 ICP、App 备案等基础资质。",
    },
    {
        "key": "product.user_type",
        "label": "主要用户是谁？",
        "choices": USER_TYPES,
        "priority": "P1",
        "why": "内部工具、企业客户和公众服务的判型不同。",
    },
    {
        "key": "product.minors",
        "label": "是否有未成年人使用？",
        "choices": YES_NO_UNKNOWN,
        "priority": "P1",
        "why": "触发未成年人保护、监护人同意和特殊内容限制。",
    },
    {
        "key": "intake.sensitive_personal_info",
        "label": "是否处理敏感个人信息？",
        "choices": YES_NO_UNKNOWN,
        "priority": "P1",
        "why": "可能触发个人信息保护影响评估。",
    },
    {
        "key": "intake.automated_decision",
        "label": "是否利用个人信息进行自动化决策？",
        "choices": YES_NO_UNKNOWN,
        "priority": "P1",
        "why": "可能触发个人信息保护影响评估与用户权利说明。",
    },
    {
        "key": "intake.cross_border",
        "label": "是否向境外提供个人信息或使用境外数据？",
        "choices": YES_NO_UNKNOWN,
        "priority": "P1",
        "why": "可能触发数据出境合规路径评估。",
    },
    {
        "key": "intake.sectors",
        "label": "涉及哪些行业或内容场景？",
        "choices": SECTORS,
        "priority": "P2",
        "why": "新闻、社交、直播、教育、医疗、金融等场景可能有额外要求。",
    },
    {
        "key": "intake.personal_info",
        "label": "是否处理用户个人信息？",
        "choices": YES_NO_UNKNOWN,
        "priority": "P2",
        "why": "触发隐私政策、告知同意和个人信息保护义务。",
    },
    {
        "key": "product.commercial",
        "label": "是否收费或从事经营性互联网信息服务？",
        "choices": YES_NO_UNKNOWN,
        "priority": "P2",
        "why": "可能涉及经营性 ICP 许可证。",
    },
]

# 案件初始化时建立的单一事实表。value 为空表示待填写。
DEFAULT_FACTS = [
    {
        "key": "company_name",
        "label": "主体全称",
        "value": "",
        "type": "text",
        "labels": ["主体名称", "公司名称", "企业名称", "申报主体"],
        "source": "营业执照",
    },
    {
        "key": "credit_code",
        "label": "统一社会信用代码",
        "value": "",
        "type": "id",
        "labels": ["统一社会信用代码", "信用代码"],
        "source": "营业执照",
    },
    {
        "key": "legal_representative",
        "label": "法定代表人",
        "value": "",
        "type": "text",
        "labels": ["法定代表人", "法人代表"],
        "source": "营业执照",
    },
    {
        "key": "product_name",
        "label": "产品名称",
        "value": "",
        "type": "text",
        "labels": ["产品名称", "服务名称", "应用名称", "备案名称"],
        "source": "应用商店/官网",
    },
    {
        "key": "domain",
        "label": "域名",
        "value": "",
        "type": "domain",
        "labels": ["域名", "服务域名", "网站域名"],
        "source": "ICP 备案",
    },
    {
        "key": "app_package",
        "label": "App 包名",
        "value": "",
        "type": "text",
        "labels": ["App 包名", "包名", "应用包名"],
        "source": "App 备案",
    },
    {
        "key": "icp_number",
        "label": "ICP 备案号",
        "value": "",
        "type": "icp",
        "labels": ["ICP 备案号", "ICP备案号", "ICP 证号", "ICP证号"],
        "source": "工信部备案系统",
    },
    {
        "key": "app_record_number",
        "label": "App 备案号",
        "value": "",
        "type": "icp",
        "labels": ["App 备案号", "APP备案号", "应用备案号"],
        "source": "工信部备案系统",
    },
    {
        "key": "model_name",
        "label": "模型名称",
        "value": "",
        "type": "text",
        "labels": ["模型名称", "大模型名称"],
        "source": "模型备案证明/授权协议",
    },
    {
        "key": "model_filing_number",
        "label": "模型备案号",
        "value": "",
        "type": "filing",
        "labels": ["模型备案号", "算法备案号", "大模型备案号"],
        "source": "备案系统查询",
    },
    {
        "key": "safety_officer",
        "label": "算法安全责任人",
        "value": "",
        "type": "text",
        "labels": ["算法安全责任人", "安全责任人", "合规负责人"],
        "source": "任命文件",
    },
]
