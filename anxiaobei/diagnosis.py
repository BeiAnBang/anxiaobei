"""确定性判型引擎。

设计原则：
- 只使用结构化输入和显式规则；
- 每个结论都带法条依据、置信度和待确认项；
- 不把“不确定”包装成“需要”或“不需要”；
- 输入变化后通过哈希检测旧判型是否过期。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .constants import (
    BASIS,
    DIAGNOSIS_JSON,
    DIAGNOSIS_MD,
    QUESTIONS,
    TRACKS,
)
from .util import (
    AnxiaobeiError,
    canonical_json,
    ensure_list,
    now_iso,
    save_json,
    sha256_text,
)

DECISION_LABELS = {
    "required": "需要",
    "not_required": "不需要",
    "not_applicable": "不适用",
    "conditional": "视情况",
    "blocked": "路径受阻",
    "unknown": "待确认",
}
CONFIDENCE_LABELS = {"high": "高", "medium": "中", "low": "低"}


def _join_reasons(reasons: list[str]) -> str:
    parts = [str(reason).strip().rstrip("。；; ") for reason in reasons if str(reason).strip()]
    return "；".join(parts) + ("。" if parts else "")


def diagnostic_input(case: dict[str, Any]) -> dict[str, Any]:
    intake = case.get("intake") or {}
    product = case.get("product") or {}
    model = case.get("model") or {}
    return {
        "serves_prc_public": intake.get("serves_prc_public", "unknown"),
        "public_opinion": intake.get("public_opinion", "unknown"),
        "has_generative_ai": intake.get("has_generative_ai", "unknown"),
        "model_origin": model.get("origin", "unknown"),
        "provider_model_filed": model.get("provider_model_filed", "unknown"),
        "parameters_changed_by_us": model.get("parameters_changed_by_us", "unknown"),
        "persistent_emotional_interaction": intake.get(
            "persistent_emotional_interaction", "unknown"
        ),
        "algorithm_types": sorted(ensure_list(intake.get("algorithm_types"))),
        "content_modalities": sorted(ensure_list(product.get("content_modalities"))),
        "forms": sorted(ensure_list(product.get("forms"))),
        "user_type": product.get("user_type", "unknown"),
        "minors": product.get("minors", "unknown"),
        "sectors": sorted(ensure_list(intake.get("sectors"))),
        "commercial": product.get("commercial", "unknown"),
        "personal_info": intake.get("personal_info", "unknown"),
        "sensitive_personal_info": intake.get("sensitive_personal_info", "unknown"),
        "automated_decision": intake.get("automated_decision", "unknown"),
        "cross_border": intake.get("cross_border", "unknown"),
        "existing": intake.get("existing") or {},
    }


def input_hash(case: dict[str, Any]) -> str:
    return sha256_text(canonical_json(diagnostic_input(case)))


def is_diagnosis_stale(case: dict[str, Any], diagnosis: dict[str, Any] | None) -> bool:
    if not diagnosis:
        return True
    return diagnosis.get("input_hash") != input_hash(case)


def _yes(value: Any) -> bool:
    return str(value).lower() == "yes"


def _no(value: Any) -> bool:
    return str(value).lower() == "no"


def _unknown(value: Any) -> bool:
    return str(value or "unknown").lower() in {"unknown", "", "none"}


def _has(values: list[str], *candidates: str) -> bool:
    return any(item in values for item in candidates)


def _basis(*keys: str) -> list[dict[str, str]]:
    return [dict(BASIS[key], key=key) for key in keys if key in BASIS]


def _track(
    track_id: str,
    decision: str,
    confidence: str,
    reasons: list[str],
    actions: list[str] | None = None,
    basis_keys: list[str] | None = None,
    unknowns: list[str] | None = None,
    satisfied: bool = False,
    note: str = "",
) -> dict[str, Any]:
    meta = TRACKS[track_id]
    return {
        "id": track_id,
        "name": meta["name"],
        "short": meta["short"],
        "authority": meta["authority"],
        "evidence_track": meta["evidence"],
        "decision": decision,
        "decision_label": DECISION_LABELS.get(decision, decision),
        "confidence": confidence,
        "confidence_label": CONFIDENCE_LABELS.get(confidence, confidence),
        "reasons": reasons,
        "actions": actions or [],
        "basis": _basis(*(basis_keys or [])),
        "unknowns": unknowns or [],
        "satisfied": satisfied,
        "note": note,
    }


def _required_question(key: str) -> dict[str, Any]:
    for question in QUESTIONS:
        if question["key"] == key:
            return dict(question)
    return {"key": key, "label": key, "priority": "P1", "why": "", "choices": []}


def _open_questions(data: dict[str, Any], tracks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    raw = {
        "intake.serves_prc_public": data["serves_prc_public"],
        "intake.public_opinion": data["public_opinion"],
        "intake.has_generative_ai": data["has_generative_ai"],
        "model.origin": data["model_origin"],
        "model.provider_model_filed": data["provider_model_filed"],
        "model.parameters_changed_by_us": data["parameters_changed_by_us"],
        "intake.persistent_emotional_interaction": data["persistent_emotional_interaction"],
        "intake.algorithm_types": data["algorithm_types"],
        "product.forms": data["forms"],
        "product.user_type": data["user_type"],
        "product.minors": data["minors"],
        "intake.sensitive_personal_info": data["sensitive_personal_info"],
        "intake.automated_decision": data["automated_decision"],
        "intake.cross_border": data["cross_border"],
        "intake.personal_info": data["personal_info"],
        "product.commercial": data["commercial"],
    }
    relevant = {
        "intake.serves_prc_public",
        "intake.public_opinion",
        "intake.has_generative_ai",
        "model.origin",
        "intake.persistent_emotional_interaction",
        "product.forms",
        "product.user_type",
    }
    if data["model_origin"] == "api":
        relevant.update({"model.provider_model_filed", "model.parameters_changed_by_us"})
    if data["serves_prc_public"] != "no":
        relevant.update(
            {
                "intake.sensitive_personal_info",
                "intake.automated_decision",
                "intake.cross_border",
                "intake.personal_info",
            }
        )
    if data["public_opinion"] in {"yes", "unknown"}:
        relevant.add("intake.algorithm_types")
    if data["user_type"] in {"public", "mixed"} or _has(
        data["sectors"], "news", "social", "forum", "live", "short_video"
    ):
        relevant.add("product.minors")
    questions = []
    for key in relevant:
        value = raw.get(key)
        missing = value in (None, "", "unknown", [], "none")
        if not missing:
            continue
        q = _required_question(key)
        if q.get("key") in {t for track in tracks for t in track.get("unknowns", [])}:
            q["priority"] = "P0"
        questions.append(q)
    order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
    questions.sort(key=lambda q: (order.get(q.get("priority", "P1"), 9), q.get("key", "")))
    return questions


def diagnose(case: dict[str, Any]) -> dict[str, Any]:
    data = diagnostic_input(case)
    public = data["serves_prc_public"]
    opinion = data["public_opinion"]
    genai = data["has_generative_ai"]
    origin = data["model_origin"]
    provider_filed = data["provider_model_filed"]
    params_changed = data["parameters_changed_by_us"]
    persona = data["persistent_emotional_interaction"]
    types = data["algorithm_types"]
    forms = data["forms"]
    existing = data["existing"]
    sectors = data["sectors"]
    tracks: list[dict[str, Any]] = []

    # ---------- 生成式 AI 备案 / 登记 ----------
    filing_decision = "unknown"
    filing_confidence = "low"
    filing_reasons: list[str] = []
    filing_actions: list[str] = []
    filing_unknowns: list[str] = []
    registration_decision = "unknown"
    registration_confidence = "low"
    registration_reasons: list[str] = []
    registration_actions: list[str] = []
    registration_unknowns: list[str] = []

    if public == "no":
        filing_decision = registration_decision = "not_applicable"
        filing_confidence = registration_confidence = "high"
        filing_reasons = registration_reasons = [
            "服务不面向中国境内公众，通常不触发境内生成式 AI 备案/登记；如内容实际流入境内，需重新评估。"
        ]
    elif genai == "no":
        filing_decision = registration_decision = "not_applicable"
        filing_confidence = registration_confidence = "high"
        filing_reasons = registration_reasons = [
            "产品不生成文本、图片、音频、视频等新内容，不落入生成式 AI 服务备案/登记。"
        ]
    elif genai == "unknown":
        filing_unknowns = registration_unknowns = ["intake.has_generative_ai"]
        filing_reasons = registration_reasons = ["尚未确认产品是否生成新内容，无法判断是否适用生成式 AI 规则。"]
    elif origin in {"none"}:
        filing_decision = registration_decision = "not_applicable"
        filing_confidence = registration_confidence = "high"
        filing_reasons = registration_reasons = ["未使用生成式 AI 模型。"]
    elif origin == "unknown":
        filing_unknowns = registration_unknowns = ["model.origin"]
        filing_reasons = registration_reasons = ["尚未确认模型来源，无法区分备案与登记。"]
    elif opinion == "no":
        filing_decision = registration_decision = "not_required"
        filing_confidence = registration_confidence = "medium"
        filing_reasons = registration_reasons = [
            "不具有舆论属性或社会动员能力，通常不触发《生成式人工智能服务管理暂行办法》第十七条的备案/登记；"
            "应书面记录判断理由，并保留属地确认记录。"
        ]
        filing_actions = [
            "形成一页《不触发备案/登记的理由说明》，附产品入口、用户范围、内容传播路径。",
            "向属地网信办确认是否认可该判断，并留存邮件/电话记录。",
        ]
    elif opinion == "unknown":
        filing_unknowns = registration_unknowns = ["intake.public_opinion"]
        filing_reasons = registration_reasons = [
            "尚未确认是否具有舆论属性或社会动员能力；这是备案/登记的法定触发点，不能先假定不需要。"
        ]
    else:  # opinion == yes
        if origin in {"self-trained", "fine-tuned", "open-source-deployed"}:
            filing_decision = "required"
            registration_decision = "not_applicable"
            filing_confidence = "high"
            filing_reasons = [
                "自研、微调、重训或自行部署模型，通常属于生成式 AI 服务提供者，不能按“仅调用已备案模型”登记。",
                "服务面向境内公众且具有舆论属性或社会动员能力，触发备案。",
            ]
            filing_actions = [
                "按属地模板准备上线备案表、安全评估报告、语料与标注材料、测试记录和标识方案。",
                "先完成 ICP/App 备案等基础资质，再向属地网信办递交材料。",
            ]
        elif origin == "api":
            if params_changed == "yes":
                filing_decision = "required"
                registration_decision = "not_applicable"
                filing_confidence = "high"
                filing_reasons = [
                    "虽然通过 API 接入，但已对模型参数做微调、重训或继续预训练，不能按“仅调用已备案模型”登记。",
                    "应确认模型提供方授权范围；如授权不允许微调或再备案，需调整技术方案。",
                ]
                filing_actions = [
                    "取得模型提供方对微调、再训练和申报的书面授权。",
                    "按生成式 AI 服务备案准备材料，不能沿用原模型备案号。",
                ]
            elif provider_filed == "no":
                registration_decision = "blocked"
                filing_decision = "not_applicable"
                registration_confidence = "high"
                registration_reasons = [
                    "被调用模型未在境内备案，不能直接完成生成式 AI 服务登记。",
                ]
                registration_actions = [
                    "更换为已备案的境内模型，或调整服务范围/架构。",
                    "如坚持使用该模型，重新评估是否构成自研/微调路径，并向属地网信办书面确认。",
                ]
            elif provider_filed == "unknown":
                registration_decision = "unknown"
                filing_decision = "not_applicable"
                registration_confidence = "low"
                registration_unknowns = ["model.provider_model_filed"]
                registration_reasons = [
                    "仅调用 API 时通常走登记，但必须先确认被调用模型已在境内备案。",
                ]
            elif params_changed == "unknown":
                registration_decision = "unknown"
                filing_decision = "not_applicable"
                registration_confidence = "low"
                registration_unknowns = ["model.parameters_changed_by_us"]
                registration_reasons = [
                    "尚未确认是否改过模型参数；改过参数通常不能按登记办理。",
                ]
            else:
                registration_decision = "required"
                filing_decision = "not_applicable"
                filing_confidence = "high"
                registration_confidence = "high"
                filing_reasons = [
                    "仅调用已备案模型并封装应用/功能，申报对象是应用登记，不需要把基础模型再备案一次。",
                ]
                registration_reasons = [
                    "仅调用已备案模型并封装应用/功能，登记对象是应用，不是基础模型。",
                    "服务面向境内公众且具有舆论属性或社会动员能力，触发登记。",
                ]
                registration_actions = [
                    "准备上线登记表、模型备案证明、授权协议、应用侧安全措施说明和测试记录。",
                    "核对模型备案主体、授权期限、应用名称、域名/包名在全部材料中一致。",
                ]
        else:
            filing_unknowns = registration_unknowns = ["model.origin"]
            filing_reasons = registration_reasons = ["模型来源不在已知选项内，需补充技术架构后重新判型。"]

    tracks.append(
        _track(
            "genai_filing",
            filing_decision,
            filing_confidence,
            filing_reasons,
            filing_actions,
            ["genai"],
            filing_unknowns,
            satisfied=_yes(existing.get("genai_filing")),
        )
    )
    tracks.append(
        _track(
            "genai_registration",
            registration_decision,
            registration_confidence,
            registration_reasons,
            registration_actions,
            ["genai"],
            registration_unknowns,
            satisfied=_yes(existing.get("genai_registration")),
        )
    )

    # ---------- 算法备案 ----------
    persona_required = public != "no" and persona == "yes"
    own_algorithm = _has(
        types, "recommendation", "ranking", "retrieval", "scheduling", "deep_synthesis"
    )
    algo_decision = "unknown"
    algo_confidence = "low"
    algo_reasons: list[str] = []
    algo_actions: list[str] = []
    algo_unknowns: list[str] = []
    if public == "no":
        algo_decision = "not_applicable"
        algo_confidence = "high"
        algo_reasons = ["服务不面向境内公众，通常不触发境内算法备案。"]
    elif persona_required:
        algo_decision = "required"
        algo_confidence = "high"
        algo_reasons = [
            "拟人化互动服务办法第二十六条要求按《算法推荐规定》履行算法备案和年度核验。",
            "即使舆论属性判断尚未完成，拟人化路径也应把算法备案列入计划。",
        ]
        algo_actions = [
            "按实际算法作用选择生成合成、个性化推送、排序精选等类型。",
            "准备算法安全自评估报告、拟公示内容和主体责任材料。",
        ]
    elif opinion == "no":
        algo_decision = "not_required"
        algo_confidence = "medium"
        algo_reasons = [
            "算法备案的法定触发点同样要求具有舆论属性或社会动员能力；当前判断为不具有。",
        ]
        algo_actions = ["书面记录判断理由，并在算法功能变化后重新评估。"]
    elif opinion == "unknown":
        algo_decision = "unknown"
        algo_confidence = "low"
        algo_unknowns = ["intake.public_opinion"]
        algo_reasons = ["尚未确认舆论属性/社会动员能力，无法判断算法备案是否触发。"]
    elif origin in {"self-trained", "fine-tuned", "open-source-deployed"}:
        algo_decision = "required"
        algo_confidence = "high"
        algo_reasons = [
            "自研/微调/自行部署模型并面向公众提供生成合成能力，通常需要按实际算法办理算法备案。",
        ]
        algo_actions = [
            "按生成合成类算法准备自评估报告；如另有推荐/排序/检索，分别说明。",
            "算法名称、版本、产品关联关系与生成式 AI 备案材料保持一致。",
        ]
    elif origin == "api":
        if own_algorithm:
            algo_decision = "required"
            algo_confidence = "high"
            algo_reasons = [
                "生成能力来自已备案模型，但应用自身还使用推荐、排序、检索、调度或深度合成算法，且具有舆论属性。",
            ]
            algo_actions = [
                "把应用侧算法与模型提供方算法分开描述，不把模型备案号当作应用算法备案号。",
            ]
        else:
            algo_decision = "not_required"
            algo_confidence = "medium"
            algo_reasons = [
                "仅调用已备案模型完成生成，未发现应用自身控制推荐、排序、检索或调度算法；生成合成算法通常由模型提供方备案。",
            ]
            algo_actions = [
                "如后续增加个性化推荐、排序、检索或深度合成功能，重新评估算法备案。",
                "如属地要求应用侧算法一并备案，以属地书面口径为准。",
            ]
    else:
        algo_unknowns = ["model.origin"]
        algo_reasons = ["模型来源未知，无法判断算法备案路径。"]

    tracks.append(
        _track(
            "algorithm_filing",
            algo_decision,
            algo_confidence,
            algo_reasons,
            algo_actions,
            ["algorithm"] + (["deep_synthesis"] if _has(types, "deep_synthesis") else []),
            algo_unknowns,
            satisfied=_yes(existing.get("algorithm_filing")),
        )
    )

    # ---------- 拟人化互动评估 ----------
    persona_actions: list[str] = []
    persona_unknowns: list[str] = []
    if public == "no":
        persona_decision = "not_applicable"
        persona_confidence = "high"
        persona_reasons = ["不面向境内公众，通常不触发拟人化互动安全评估。"]
    elif persona == "yes":
        persona_decision = "required"
        persona_confidence = "high"
        persona_reasons = [
            "服务模拟自然人人格特征、思维模式和沟通风格，提供持续性情感互动。",
            "上线或增设相关功能本身即触发安全评估，不以用户规模为唯一门槛。",
        ]
        persona_actions = [
            "按第二十三条八项重点编写评估报告，重点写极端情境、情感依赖、未成年人和退出机制。",
            "向所在地省级网信部门提交评估报告，并同步算法备案与年度核验。",
        ]
    elif persona == "no":
        persona_decision = "not_required"
        persona_confidence = "medium"
        persona_reasons = [
            "当前判断不构成持续性情感互动；智能客服、知识问答、工作助手等通常不适用。",
        ]
    else:
        persona_decision = "unknown"
        persona_confidence = "low"
        persona_unknowns = ["intake.persistent_emotional_interaction"]
        persona_reasons = ["尚未确认是否存在持续性情感陪伴、角色扮演或情感支持。"]

    tracks.append(
        _track(
            "persona_assessment",
            persona_decision,
            persona_confidence,
            persona_reasons,
            persona_actions,
            ["persona", "algorithm"],
            persona_unknowns,
        )
    )

    # ---------- 内容标识 ----------
    label_actions: list[str] = []
    deep_synthesis = _has(types, "deep_synthesis")
    if public == "no":
        label_decision = "not_applicable"
        label_confidence = "high"
        label_reasons = ["不面向境内公众；如生成内容实际在境内传播，标识义务可能仍由发布/传播环节承担。"]
    elif genai == "no" and not deep_synthesis:
        label_decision = "not_required"
        label_confidence = "high"
        label_reasons = ["未发现生成合成或深度合成内容，当前不触发标识义务。"]
    elif genai == "unknown" and not deep_synthesis:
        label_decision = "unknown"
        label_confidence = "low"
        label_reasons = ["尚未确认是否生成合成内容，无法判断标识义务。"]
    else:
        label_decision = "required"
        label_confidence = "high"
        label_reasons = [
            "生成合成内容标识是普遍义务，不以是否完成备案为前提。",
            "显式标识和隐式标识都要做；下载、复制、导出、分享链路不得丢失。",
        ]
        label_actions = [
            "按内容模态列出页面、分享卡片、下载、复制、导出、API 返回的标识样例。",
            "检查文件元数据字段和转码后的保留情况，留存截图与抽检记录。",
        ]

    tracks.append(
        _track(
            "labeling",
            label_decision,
            label_confidence,
            label_reasons,
            label_actions,
            ["labeling"],
        )
    )

    # ---------- ICP / App 备案 ----------
    icp_actions: list[str] = []
    icp_unknowns: list[str] = []
    if not forms:
        icp_decision = "unknown"
        icp_confidence = "low"
        icp_reasons = ["尚未确认产品形态（网站/App/小程序）。"]
        icp_unknowns = ["product.forms"]
    elif "web" in forms:
        icp_decision = "required"
        icp_confidence = "high"
        icp_reasons = ["通过网站向用户提供服务，应办理 ICP 备案。"]
        icp_actions = ["核对 ICP 备案主体、域名与申报主体一致。"]
        if data["commercial"] == "yes":
            icp_actions.append("如构成经营性互联网信息服务，评估办理经营性 ICP 许可证。")
    else:
        icp_decision = "not_applicable"
        icp_confidence = "medium"
        icp_reasons = ["未申报网站形态；如存在官网、落地页或 Web 端，需补充评估。"]

    tracks.append(
        _track(
            "icp",
            icp_decision,
            icp_confidence,
            icp_reasons,
            icp_actions,
            ["icp"],
            icp_unknowns,
            satisfied=_yes(existing.get("icp")),
        )
    )

    app_actions: list[str] = []
    app_unknowns: list[str] = []
    if not forms:
        app_decision = "unknown"
        app_confidence = "low"
        app_reasons = ["尚未确认是否以 App/小程序形态提供服务。"]
        app_unknowns = ["product.forms"]
    elif _has(forms, "app", "miniprogram"):
        app_decision = "required"
        app_confidence = "high"
        app_reasons = ["以 App/小程序形态提供服务，应履行 App 备案。"]
        app_actions = ["核对 App 名称、包名、主体与备案信息一致。"]
    else:
        app_decision = "not_applicable"
        app_confidence = "medium"
        app_reasons = ["未申报 App/小程序形态。"]

    tracks.append(
        _track(
            "app_record",
            app_decision,
            app_confidence,
            app_reasons,
            app_actions,
            ["app_record"],
            app_unknowns,
            satisfied=_yes(existing.get("app_record")),
        )
    )

    # ---------- 等保 ----------
    mlps_decision = "conditional"
    mlps_confidence = "low"
    mlps_reasons = [
        "等保定级取决于系统规模、业务重要性、数据敏感度和主管部门意见，不能由本工具直接定级。",
        "面向公众提供 AI 服务通常应按《网络安全法》评估等保义务。",
    ]
    mlps_actions = ["按定级指南形成定级建议，咨询公安网安部门或测评机构。"]
    if _yes(existing.get("mlps")):
        mlps_decision = "required"
        mlps_confidence = "high"
        mlps_reasons.append("案件记录显示已完成等保，仍需核对定级备案和测评有效期。")
    tracks.append(
        _track(
            "mlps",
            mlps_decision,
            mlps_confidence,
            mlps_reasons,
            mlps_actions,
            ["mlps"],
            satisfied=_yes(existing.get("mlps")),
        )
    )

    # ---------- 个人信息保护影响评估 ----------
    pipia_actions: list[str] = []
    pipia_triggers = []
    if _yes(data["sensitive_personal_info"]):
        pipia_triggers.append("处理敏感个人信息")
    if _yes(data["automated_decision"]):
        pipia_triggers.append("利用个人信息进行自动化决策")
    if _yes(data["cross_border"]):
        pipia_triggers.append("向境外提供个人信息")
    if _yes(data["minors"]):
        pipia_triggers.append("处理未成年人个人信息")
    if pipia_triggers:
        pipia_decision = "required"
        pipia_confidence = "high"
        pipia_reasons = ["触发个人信息保护影响评估：" + "、".join(pipia_triggers) + "。"]
        pipia_actions = ["按 T-13 模板记录处理目的、必要性、对个人权益的影响和保护措施。"]
    elif any(
        _unknown(v)
        for v in (
            data["sensitive_personal_info"],
            data["automated_decision"],
            data["cross_border"],
            data["minors"],
        )
    ) and data["personal_info"] != "no":
        pipia_decision = "conditional"
        pipia_confidence = "low"
        pipia_reasons = ["是否触发 PIPIA 取决于敏感个人信息、自动化决策、出境和未成年人处理情况，目前仍有未知项。"]
        pipia_actions = ["补齐个人信息处理清单后再判断。"]
    else:
        pipia_decision = "not_required"
        pipia_confidence = "medium"
        pipia_reasons = ["当前未发现 PIPIA 的法定触发情形；个人信息处理情况变化后重新评估。"]

    tracks.append(
        _track(
            "pipia",
            pipia_decision,
            pipia_confidence,
            pipia_reasons,
            pipia_actions,
            ["pipia"],
        )
    )

    # ---------- 数据出境 ----------
    cb_actions: list[str] = []
    cb_unknowns: list[str] = []
    if data["cross_border"] == "yes":
        cb_decision = "required"
        cb_confidence = "high"
        cb_reasons = ["存在向境外提供个人信息或使用境外数据的情形，应判断出境合规路径。"]
        cb_actions = ["盘点数据出境场景、数据量级和接收方，判断安全评估、标准合同或认证路径。"]
    elif data["cross_border"] == "no":
        cb_decision = "not_required"
        cb_confidence = "medium"
        cb_reasons = ["当前未发现数据出境场景；如更换境外模型/云服务，需重新评估。"]
    else:
        cb_decision = "conditional"
        cb_confidence = "low"
        cb_reasons = ["尚未确认是否使用境外模型、云服务或向境外提供数据。"]
        cb_actions = ["补齐数据流和供应商清单后再判断。"]

    tracks.append(
        _track(
            "cross_border",
            cb_decision,
            cb_confidence,
            cb_reasons,
            cb_actions,
            ["data_export"],
        )
    )

    # ---------- 双新评估 ----------
    dn_actions: list[str] = []
    dn_unknowns: list[str] = []
    high_risk_sector = _has(sectors, "news", "social", "forum", "live", "short_video")
    if _yes(existing.get("double_new")):
        dn_decision = "required"
        dn_confidence = "high"
        dn_reasons = ["案件记录显示已办理双新评估，需核对评估范围与当前功能一致。"]
        dn_actions = ["核对新增功能是否触发重新评估。"]
    elif high_risk_sector or opinion == "yes":
        dn_decision = "conditional"
        dn_confidence = "medium"
        dn_reasons = [
            "服务可能具有舆论属性/社会动员能力，或涉及新闻、社交、直播、短视频等场景；"
            "上线新应用/新功能时可能触发双新评估。",
        ]
        dn_actions = ["向属地网信办确认是否要求双新评估，并保留书面口径。"]
    elif opinion == "unknown":
        dn_decision = "unknown"
        dn_confidence = "low"
        dn_reasons = ["舆论属性判断未完成，无法排除双新评估。"]
    else:
        dn_decision = "not_required"
        dn_confidence = "medium"
        dn_reasons = ["当前未发现双新评估触发情形。"]

    tracks.append(
        _track(
            "double_new",
            dn_decision,
            dn_confidence,
            dn_reasons,
            dn_actions,
            ["double_new"],
            satisfied=_yes(existing.get("double_new")),
        )
    )

    # ---------- 备案后 ----------
    post_actions: list[str] = []
    ongoing = [
        t
        for t in tracks
        if t["id"] in {"genai_filing", "genai_registration", "algorithm_filing", "persona_assessment"}
        and t["decision"] == "required"
    ]
    if ongoing:
        post_decision = "required"
        post_confidence = "high"
        post_reasons = [
            "已触发备案/登记/评估的事项，在上线后仍有变更、年度核验/自查、标识、日志、应急和注销义务。",
        ]
        post_actions = ["把变更、年度核验、日志留存、投诉和演练纳入合规日历。"]
    else:
        post_decision = "not_applicable"
        post_confidence = "medium"
        post_reasons = ["当前未触发需要持续备案后管理的事项；如后续上线相关功能，重新评估。"]

    tracks.append(
        _track(
            "post_filing",
            post_decision,
            post_confidence,
            post_reasons,
            post_actions,
            ["post_filing"],
        )
    )

    # ---------- 汇总 ----------
    open_questions = _open_questions(data, tracks)
    summary = {
        "required": sum(1 for t in tracks if t["decision"] == "required"),
        "blocked": sum(1 for t in tracks if t["decision"] == "blocked"),
        "unknown": sum(1 for t in tracks if t["decision"] == "unknown"),
        "conditional": sum(1 for t in tracks if t["decision"] == "conditional"),
        "not_required": sum(1 for t in tracks if t["decision"] == "not_required"),
        "not_applicable": sum(1 for t in tracks if t["decision"] == "not_applicable"),
    }
    next_actions: list[dict[str, str]] = []
    for track in tracks:
        if track["decision"] == "blocked":
            next_actions.append(
                {
                    "priority": "P0",
                    "action": f"解决阻断：{track['short']}",
                    "reason": _join_reasons(track["reasons"]),
                }
            )
            for action in track["actions"][:1]:
                next_actions.append({"priority": "P0", "action": action, "reason": track["short"]})
    for track in tracks:
        if track["decision"] == "required" and not track.get("satisfied"):
            next_actions.append(
                {
                    "priority": "P1",
                    "action": f"准备{track['short']}：{track['actions'][0] if track['actions'] else '按材料清单准备证据。'}",
                    "reason": _join_reasons(track["reasons"][:1]),
                }
            )
    for question in open_questions:
        if question.get("priority") == "P0":
            next_actions.append(
                {
                    "priority": "P0",
                    "action": f"确认：{question['label']}",
                    "reason": question.get("why", ""),
                }
            )
    order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
    next_actions.sort(key=lambda a: order.get(a["priority"], 9))

    result = {
        "schema_version": "1.0",
        "generated_at": now_iso(),
        "input_hash": input_hash(case),
        "input": data,
        "summary": summary,
        "tracks": tracks,
        "open_questions": open_questions,
        "next_actions": next_actions,
        "caveats": [
            "判型是申报辅助，不是法律意见；最终以属地网信办书面或电话确认口径为准。",
            "“需要”表示按当前事实应纳入申报计划，不代表一定通过；“不需要”应书面记录理由。",
            "若产品、模型、用户范围或内容形态发生变化，必须重新判型。",
        ],
    }
    return result


def render_markdown(result: dict[str, Any], case: dict[str, Any] | None = None) -> str:
    project = (case or {}).get("project", {}).get("name") or "未命名案件"
    lines = [
        f"# 判型报告：{project}",
        "",
        f"- 生成时间：{result.get('generated_at', '')}",
        f"- 判型输入哈希：`{result.get('input_hash', '')[:16]}…`",
        "- 口径：确定性规则输出；不替代属地书面确认，也不承诺审核结果。",
        "",
        "## 一、结论总表",
        "",
        "| 事项 | 结论 | 置信度 | 法律依据 | 受理方 |",
        "|---|---|---|---|---|",
    ]
    for track in result.get("tracks", []):
        basis = "；".join(f"{b['law']}{b['article']}" for b in track.get("basis", [])) or "—"
        lines.append(
            f"| {track['name']} | **{track['decision_label']}** | {track['confidence_label']} | {basis} | {track['authority']} |"
        )

    lines.extend(["", "## 二、逐项说明", ""])
    for index, track in enumerate(result.get("tracks", []), start=1):
        lines.append(f"### {index}. {track['name']}：{track['decision_label']}")
        lines.append("")
        if track.get("satisfied"):
            lines.append("- **案件记录：已完成**，仍需核对有效期和材料一致性。")
        if track.get("reasons"):
            lines.append("- **理由**：" + _join_reasons(track["reasons"]))
        if track.get("basis"):
            lines.append("- **依据**：")
            for basis in track["basis"]:
                lines.append(f"  - {basis['law']}{basis['article']}：{basis['note']}")
                lines.append(f"    <{basis['url']}>")
        if track.get("actions"):
            lines.append("- **下一步**：")
            for action in track["actions"]:
                lines.append(f"  - {action}")
        if track.get("note"):
            lines.append(f"- **备注**：{track['note']}")
        lines.append("")

    lines.extend(["## 三、待确认问题", ""])
    questions = result.get("open_questions", [])
    if not questions:
        lines.append("关键字段已齐，暂未发现因信息不足导致的待确认项。")
    else:
        lines.append("| 优先级 | 字段 | 问题 | 为什么重要 |")
        lines.append("|---|---|---|---|")
        for q in questions:
            lines.append(
                f"| {q.get('priority', 'P1')} | `{q.get('key', '')}` | {q.get('label', '')} | {q.get('why', '')} |"
            )

    lines.extend(["", "## 四、建议办理顺序", ""])
    for action in result.get("next_actions", [])[:15]:
        lines.append(f"- **{action['priority']}** {action['action']}  ")
        if action.get("reason"):
            lines.append(f"  {action['reason']}")

    lines.extend(["", "## 五、口径声明", ""])
    for caveat in result.get("caveats", []):
        lines.append(f"- {caveat}")
    lines.append("")
    return "\n".join(lines)


def _tasks_from_result(result: dict[str, Any]) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    for track in result.get("tracks", []):
        if track["decision"] in {"required", "blocked"} and not track.get("satisfied"):
            tasks.append(
                {
                    "key": f"track:{track['id']}",
                    "title": f"{track['short']}：{'解决阻断' if track['decision'] == 'blocked' else '准备材料'}",
                    "priority": "P0" if track["decision"] == "blocked" else "P1",
                    "owner": "合规",
                    "source": "diagnosis",
                    "reason": _join_reasons(track.get("reasons", [])[:1]),
                    "action": (track.get("actions") or [""])[0],
                }
            )
    for question in result.get("open_questions", []):
        if question.get("priority") == "P0":
            tasks.append(
                {
                    "key": f"question:{question['key']}",
                    "title": f"确认：{question['label']}",
                    "priority": "P0",
                    "owner": "合规",
                    "source": "diagnosis",
                    "reason": question.get("why", ""),
                    "action": f"python3 -m anxiaobei set <案件> {question['key']} <值>",
                }
            )
    tasks.append(
        {
            "key": "diagnosis:facts",
            "title": "补齐单一事实表并确认主体/产品/模型信息",
            "priority": "P1",
            "owner": "合规",
            "source": "diagnosis",
            "reason": "所有材料从同一张事实表取值，避免跨文件不一致。",
            "action": "python3 -m anxiaobei fact list <案件>",
        }
    )
    return tasks


def apply_diagnosis(store: Any) -> dict[str, Any]:
    result = diagnose(store.data)
    store.data["diagnosis"] = result
    store.save()
    save_json(store.base / DIAGNOSIS_JSON, result)
    (store.base / DIAGNOSIS_MD).write_text(
        render_markdown(result, store.data), encoding="utf-8"
    )
    store.add_tasks(_tasks_from_result(result))
    required = (result.get("summary") or {}).get("required", 0)
    store.log_event(
        "diagnosis",
        f"判型完成：{required} 项需要办理",
        actor="system",
        save=False,
    )
    if store.data.get("status") in {"intake", ""}:
        store.set_status("diagnosed", reason="判型完成", actor="system", automatic=True)
    else:
        store.save()
    return result
