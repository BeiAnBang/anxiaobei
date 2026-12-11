"""案件工作台：初始化、状态、单一事实表、任务和下一步。"""

from __future__ import annotations

import csv
import re
import shutil
from pathlib import Path
from typing import Any, Iterable

from .constants import (
    ALGORITHM_TYPES,
    CASE_FILE,
    CLAIMS_CSV,
    DEFAULT_FACTS,
    DIAGNOSIS_JSON,
    DIAGNOSIS_MD,
    EVIDENCE_CSV,
    EXISTING_KEYS,
    GRAPH_MD,
    FORMS,
    MODALITIES,
    MODEL_ORIGINS,
    PREFLIGHT_DIR,
    REVIEW_DIR,
    SCHEMA_VERSION,
    SECTORS,
    TASK_PRIORITIES,
    TASK_STATUSES,
    USER_TYPES,
    YES_NO_UNKNOWN,
)
from .util import (
    AnxiaobeiError,
    ensure_list,
    get_path,
    load_json,
    normalize,
    now_iso,
    parse_scalar,
    write_csv,
    save_json,
    set_path,
    slugify,
    unique_id,
)

FACT_TO_CASE = {
    "company_name": "company.name",
    "credit_code": "company.credit_code",
    "legal_representative": "company.legal_representative",
    "product_name": "product.name",
    "domain": "product.domain",
    "app_package": "product.app_package",
    "icp_number": "company.icp_number",
    "app_record_number": "company.app_record_number",
    "model_name": "model.name",
    "model_filing_number": "model.filing_number",
    "safety_officer": "project.safety_officer",
}

CASE_TO_FACT = {v: k for k, v in FACT_TO_CASE.items()}
_KNOWN_PATHS: set[str] | None = None


def _collect_paths(data: dict[str, Any], prefix: str = "") -> set[str]:
    paths: set[str] = set()
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        paths.add(path)
        if isinstance(value, dict):
            paths.add(path)
            paths |= _collect_paths(value, path)
    return paths


def known_case_paths() -> set[str]:
    global _KNOWN_PATHS
    if _KNOWN_PATHS is None:
        _KNOWN_PATHS = _collect_paths(default_case())
    return _KNOWN_PATHS

CHOICE_PATHS: dict[str, tuple[str, ...]] = {
    "intake.serves_prc_public": YES_NO_UNKNOWN,
    "intake.public_opinion": YES_NO_UNKNOWN,
    "intake.has_generative_ai": YES_NO_UNKNOWN,
    "intake.persistent_emotional_interaction": YES_NO_UNKNOWN,
    "intake.personal_info": YES_NO_UNKNOWN,
    "intake.sensitive_personal_info": YES_NO_UNKNOWN,
    "intake.automated_decision": YES_NO_UNKNOWN,
    "intake.cross_border": YES_NO_UNKNOWN,
    "model.origin": MODEL_ORIGINS,
    "model.provider_model_filed": YES_NO_UNKNOWN,
    "model.parameters_changed_by_us": YES_NO_UNKNOWN,
    "product.user_type": USER_TYPES,
    "product.commercial": YES_NO_UNKNOWN,
    "product.minors": YES_NO_UNKNOWN,
    **{f"intake.existing.{key}": YES_NO_UNKNOWN for key in EXISTING_KEYS},
}
LIST_PATHS = {
    "product.forms": FORMS,
    "product.content_modalities": MODALITIES,
    "intake.algorithm_types": ALGORITHM_TYPES,
    "intake.sectors": SECTORS,
}

CORE_FACT_KEYS = (
    "company_name",
    "credit_code",
    "product_name",
    "domain",
    "icp_number",
    "model_name",
    "model_filing_number",
    "safety_officer",
)


def default_case(project_name: str = "", company: str = "", region: str = "", product: str = "") -> dict[str, Any]:
    timestamp = now_iso()
    return {
        "schema_version": SCHEMA_VERSION,
        "case_id": "",
        "created_at": timestamp,
        "updated_at": timestamp,
        "status": "intake",
        "project": {
            "name": project_name,
            "company": company,
            "owner": "",
            "safety_officer": "",
            "region": region,
            "target_submission": "",
            "target_launch": "",
            "notes": "",
        },
        "company": {
            "name": company,
            "credit_code": "",
            "legal_representative": "",
            "registered_address": "",
            "icp_number": "",
            "app_record_number": "",
            "contact": "",
        },
        "product": {
            "name": product,
            "description": "",
            "forms": [],
            "urls": [],
            "domain": "",
            "app_package": "",
            "ai_features": [],
            "content_modalities": [],
            "user_type": "unknown",
            "commercial": "unknown",
            "minors": "unknown",
        },
        "model": {
            "origin": "unknown",
            "name": "",
            "version": "",
            "provider": "",
            "filing_number": "",
            "provider_model_filed": "unknown",
            "parameters_changed_by_us": "unknown",
        },
        "intake": {
            "serves_prc_public": "unknown",
            "public_opinion": "unknown",
            "has_generative_ai": "unknown",
            "persistent_emotional_interaction": "unknown",
            "algorithm_types": [],
            "sectors": [],
            "personal_info": "unknown",
            "sensitive_personal_info": "unknown",
            "automated_decision": "unknown",
            "cross_border": "unknown",
            "existing": {key: "unknown" for key in EXISTING_KEYS},
        },
        "facts": [dict(fact) for fact in DEFAULT_FACTS],
        "diagnosis": {},
        "tasks": [],
        "timeline": [],
        "notes": [],
    }


def _deep_merge(base: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _deep_merge(base[key], value)
        else:
            base[key] = value
    return base


class CaseStore:
    def __init__(self, path: Path):
        self.path = path
        self.base = path.parent if path.name == CASE_FILE else path
        self.file = self.base / CASE_FILE
        if not self.file.exists():
            raise AnxiaobeiError(
                f"案件不存在：{self.file}。先运行 python3 -m anxiaobei init {self.base}"
            )
        self.data = load_json(self.file)
        self._normalize()

    # ---------- 基础读写 ----------

    def _normalize(self) -> None:
        self.data.setdefault("schema_version", SCHEMA_VERSION)
        self.data.setdefault("facts", [])
        self.data.setdefault("tasks", [])
        self.data.setdefault("notes", [])
        self.data.setdefault("timeline", [])
        self.data.setdefault("diagnosis", {})
        # 旧版本曾使用 ready_for_preflight；统一归入内审阶段
        if self.data.get("status") == "ready_for_preflight":
            self.data["status"] = "review"
        self.data.setdefault("intake", {})
        self.data["intake"].setdefault("existing", {})
        self.data.setdefault("project", {})
        self.data.setdefault("company", {})
        self.data.setdefault("product", {})
        self.data.setdefault("model", {})
        # 旧案件兼容
        if not self.data.get("case_id"):
            self.data["case_id"] = f"case-{slugify(self.data.get('project', {}).get('name') or self.base.name)}"
        defaults = {fact["key"]: fact for fact in DEFAULT_FACTS}
        for fact in self.data.get("facts", []):
            default = defaults.get(fact.get("key"))
            if not default:
                continue
            for field in ("label", "type", "labels", "source"):
                if not fact.get(field) or field in {"labels", "type"}:
                    fact[field] = default[field]

    def save(self) -> None:
        self.data["updated_at"] = now_iso()
        save_json(self.file, self.data)

    def get(self, dotted: str) -> Any:
        return get_path(self.data, dotted)

    def set(self, dotted: str, raw_value: str, sync_facts: bool = True) -> Any:
        if dotted not in known_case_paths():
            raise AnxiaobeiError(
                f"未知字段：{dotted}。用 intake 查看可设置字段，或运行 fact set 维护事实表。"
            )
        if dotted == "status":
            raise AnxiaobeiError(
                "状态不能直接 set；用 status --set <状态> --reason <原因>，"
                "以便校验前置条件并写入时间线。"
            )
        try:
            current = self.get(dotted)
        except AnxiaobeiError:
            current = None
        value = parse_scalar(raw_value, current)
        self._validate_value(dotted, value)
        set_path(self.data, dotted, value)
        if sync_facts:
            self.sync_facts_from_case(overwrite_empty=True)
        self.save()
        return value

    def _validate_value(self, dotted: str, value: Any) -> None:
        if dotted in CHOICE_PATHS and value not in CHOICE_PATHS[dotted]:
            raise AnxiaobeiError(
                f"{dotted} 的值必须是 {', '.join(CHOICE_PATHS[dotted])} 之一，当前为 {value!r}"
            )
        if dotted in LIST_PATHS:
            values = ensure_list(value)
            allowed = set(LIST_PATHS[dotted])
            bad = [v for v in values if v not in allowed]
            if bad:
                raise AnxiaobeiError(
                    f"{dotted} 含未知值 {bad}；可选：{', '.join(LIST_PATHS[dotted])}"
                )
            set_path(self.data, dotted, values)

    # ---------- 事实表 ----------

    def facts(self) -> list[dict[str, Any]]:
        return list(self.data.get("facts", []))

    def fact(self, key: str) -> dict[str, Any] | None:
        for fact in self.data.get("facts", []):
            if fact.get("key") == key:
                return fact
        return None

    def fact_set(
        self,
        key: str,
        value: str,
        source: str = "",
        confirmed: bool = True,
        sync_case: bool = True,
    ) -> dict[str, Any]:
        fact = self.fact(key)
        if fact is None:
            fact = {
                "key": key,
                "label": key,
                "value": "",
                "type": "text",
                "labels": [key],
                "source": source,
            }
            self.data.setdefault("facts", []).append(fact)
        fact["value"] = value
        if source:
            fact["source"] = source
        fact["confirmed"] = bool(confirmed)
        fact["updated_at"] = now_iso()
        if sync_case and key in FACT_TO_CASE:
            set_path(self.data, FACT_TO_CASE[key], value)
        self.save()
        return fact

    def fact_delete(self, key: str) -> None:
        facts = self.data.get("facts", [])
        before = len(facts)
        self.data["facts"] = [f for f in facts if f.get("key") != key]
        if len(self.data["facts"]) == before:
            raise AnxiaobeiError(f"事实不存在：{key}")
        self.save()

    def sync_facts_from_case(self, overwrite_empty: bool = True) -> None:
        for fact in self.data.get("facts", []):
            key = fact.get("key")
            case_path = FACT_TO_CASE.get(key)
            if not case_path:
                continue
            try:
                value = get_path(self.data, case_path)
            except AnxiaobeiError:
                continue
            if value and (overwrite_empty or not fact.get("value")):
                if not fact.get("value") or overwrite_empty:
                    fact["value"] = str(value)

    def missing_facts(self, keys: Iterable[str] = CORE_FACT_KEYS) -> list[dict[str, Any]]:
        missing = []
        for key in keys:
            fact = self.fact(key)
            if not fact or not str(fact.get("value", "")).strip():
                missing.append(fact or {"key": key, "label": key, "value": ""})
        return missing

    # ---------- 任务 ----------

    def tasks(self) -> list[dict[str, Any]]:
        return list(self.data.get("tasks", []))

    def add_tasks(self, tasks: Iterable[dict[str, Any]]) -> int:
        existing = {task.get("key"): task for task in self.data.get("tasks", [])}
        existing_ids = {task.get("id") for task in self.data.get("tasks", [])}
        added = 0
        for task in tasks:
            key = task.get("key")
            if key and key in existing:
                # 保留人工状态，只刷新标题/优先级/来源
                old = existing[key]
                for field in ("title", "priority", "owner", "source", "action"):
                    if task.get(field):
                        old[field] = task[field]
                continue
            task = dict(task)
            if not task.get("id"):
                task["id"] = unique_id("T", [x for x in existing_ids if x])
            task.setdefault("status", "open")
            task.setdefault("created_at", now_iso())
            self.data.setdefault("tasks", []).append(task)
            existing_ids.add(task["id"])
            added += 1
        if added:
            self.save()
        return added

    def add_task(
        self,
        title: str,
        priority: str = "P2",
        owner: str = "",
        action: str = "",
        reason: str = "",
        source: str = "manual",
    ) -> dict[str, Any]:
        title = title.strip()
        if not title:
            raise AnxiaobeiError("任务标题不能为空")
        if priority not in TASK_PRIORITIES:
            raise AnxiaobeiError(f"任务优先级必须是 {', '.join(TASK_PRIORITIES)} 之一")
        task = {
            "id": unique_id("T", [t.get("id", "") for t in self.tasks()]),
            "key": "",
            "title": title,
            "priority": priority,
            "owner": owner,
            "source": source,
            "reason": reason,
            "action": action,
            "status": "open",
            "created_at": now_iso(),
        }
        self.data.setdefault("tasks", []).append(task)
        self.save()
        return task

    def task_done(self, task_id: str, status: str = "done") -> dict[str, Any]:
        if status not in TASK_STATUSES:
            raise AnxiaobeiError(f"任务状态必须是 {', '.join(TASK_STATUSES)}")
        for task in self.data.get("tasks", []):
            if task.get("id") == task_id or task.get("key") == task_id:
                task["status"] = status
                task["updated_at"] = now_iso()
                if status == "done":
                    task["completed_at"] = now_iso()
                else:
                    task.pop("completed_at", None)
                self.save()
                return task
        raise AnxiaobeiError(f"任务不存在：{task_id}")

    # ---------- 时间线 ----------

    def timeline(self) -> list[dict[str, Any]]:
        return list(self.data.get("timeline", []))

    def log_event(
        self,
        event_type: str,
        summary: str,
        *,
        actor: str = "system",
        save: bool = True,
        **extra: Any,
    ) -> dict[str, Any]:
        event = {
            "at": now_iso(),
            "type": event_type,
            "summary": summary,
            "actor": actor,
        }
        for key, value in extra.items():
            if value not in {"", None}:
                event[key] = value
        self.data.setdefault("timeline", []).append(event)
        if save:
            self.save()
        return event

    def set_status(
        self,
        target: str,
        *,
        reason: str = "",
        actor: str = "user",
        force: bool = False,
        automatic: bool = False,
    ) -> dict[str, Any]:
        from .lifecycle import set_status

        return set_status(
            self,
            target,
            reason=reason,
            actor=actor,
            force=force,
            automatic=automatic,
        )

    # ---------- 状态 ----------

    def evidence_stats(self) -> dict[str, int]:
        path = self.base / EVIDENCE_CSV
        if not path.exists():
            return {
                "total": 0,
                "required": 0,
                "required_passed": 0,
                "attached": 0,
                "conditional": 0,
                "pending": 0,
            }
        with path.open(newline="", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        required = [r for r in rows if (r.get("required") or "").strip() == "必交"]
        stats = {
            "total": len(rows),
            "required": len(required),
            "required_passed": sum(1 for r in required if (r.get("status") or "").strip() == "通过"),
            "attached": 0,
            "conditional": sum(1 for r in rows if (r.get("required") or "").strip() == "条件"),
            "pending": sum(
                1 for r in rows if (r.get("status") or "").strip() in {"待准备", "准备中", "待审"}
            ),
        }
        try:
            from .attachments import count_attachments

            stats["attached"] = count_attachments(self)
        except Exception:
            pass
        return stats

    def claim_stats(self) -> dict[str, int]:
        path = self.base / CLAIMS_CSV
        if not path.exists():
            return {"total": 0, "proved": 0, "pending": 0}
        with path.open(newline="", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        return {
            "total": len(rows),
            "proved": sum(1 for r in rows if (r.get("status") or "").strip() == "已证"),
            "pending": sum(1 for r in rows if (r.get("status") or "").strip() == "待证"),
        }

    def diagnosis_summary(self) -> dict[str, Any]:
        diagnosis = self.data.get("diagnosis") or {}
        tracks = diagnosis.get("tracks") or []
        required = [t for t in tracks if t.get("decision") == "required"]
        unknown = [t for t in tracks if t.get("decision") in {"unknown", "blocked"}]
        return {
            "has_diagnosis": bool(diagnosis),
            "generated_at": diagnosis.get("generated_at", ""),
            "stale": diagnosis.get("stale", False),
            "required": [t.get("name", t.get("id", "")) for t in required],
            "unknown": [t.get("name", t.get("id", "")) for t in unknown],
            "required_count": len(required),
            "unknown_count": len(unknown),
        }

    def status(self) -> dict[str, Any]:
        from .diagnosis import is_diagnosis_stale  # 避免循环导入

        diagnosis = self.data.get("diagnosis") or {}
        stale = is_diagnosis_stale(self.data, diagnosis) if diagnosis else None
        if stale:
            diagnosis["stale"] = True
        ev = self.evidence_stats()
        claims = self.claim_stats()
        review_path = self.base / REVIEW_DIR / "latest.json"
        preflight_path = self.base / PREFLIGHT_DIR / "latest.json"
        review = load_json(review_path) if review_path.exists() else None
        preflight = load_json(preflight_path) if preflight_path.exists() else None
        open_tasks = [t for t in self.tasks() if t.get("status") in {"open", "doing", "blocked"}]
        return {
            "case_id": self.data.get("case_id"),
            "project": self.data.get("project", {}).get("name", ""),
            "company": self.data.get("company", {}).get("name", ""),
            "status": self.data.get("status", "intake"),
            "updated_at": self.data.get("updated_at", ""),
            "timeline": self.timeline()[-20:],
            "timeline_count": len(self.timeline()),
            "diagnosis": {
                **self.diagnosis_summary(),
                "stale": bool(stale) if diagnosis else None,
            },
            "facts": {
                "total": len(self.facts()),
                "filled": sum(1 for f in self.facts() if str(f.get("value", "")).strip()),
                "missing_core": [f.get("key") for f in self.missing_facts()],
            },
            "evidence": ev,
            "claims": claims,
            "tasks": {"open": len(open_tasks), "total": len(self.tasks())},
            "review": {
                "ran": bool(review),
                "blockers": (review or {}).get("summary", {}).get("blockers", 0),
                "warnings": (review or {}).get("summary", {}).get("warnings", 0),
                "generated_at": (review or {}).get("generated_at", ""),
            },
            "preflight": {
                "ran": bool(preflight),
                "result": (preflight or {}).get("result", ""),
                "blockers": (preflight or {}).get("summary", {}).get("blockers", 0),
                "warnings": (preflight or {}).get("summary", {}).get("warnings", 0),
                "generated_at": (preflight or {}).get("generated_at", ""),
            },
        }

    def next_actions(self) -> list[dict[str, str]]:
        actions: list[dict[str, str]] = []
        diagnosis = self.data.get("diagnosis") or {}
        summary = self.status()
        if not diagnosis:
            actions.append(
                {
                    "priority": "P0",
                    "action": "先运行判型：python3 -m anxiaobei diagnose " + str(self.base),
                    "reason": "没有判型就无法确定材料范围。",
                }
            )
            return actions
        if summary["diagnosis"]["stale"]:
            actions.append(
                {
                    "priority": "P0",
                    "action": f"判型已过期，重新运行：python3 -m anxiaobei diagnose {self.base}",
                    "reason": "产品、模型或用户范围发生变化，旧判型不能继续使用。",
                }
            )
        for question in diagnosis.get("open_questions", [])[:6]:
            actions.append(
                {
                    "priority": question.get("priority", "P1"),
                    "action": f"确认 {question.get('label')}（{question.get('key')}）",
                    "reason": question.get("why", ""),
                }
            )
        missing_facts = self.missing_facts()
        if missing_facts:
            actions.append(
                {
                    "priority": "P0",
                    "action": f"补齐 {len(missing_facts)} 项核心事实：{', '.join(f.get('label', f.get('key', '')) for f in missing_facts[:6])}",
                    "reason": "事实表是材料一致性和提交预检的主数据源。",
                }
            )
        ev = summary["evidence"]
        if ev["required"] and ev["required_passed"] < ev["required"]:
            actions.append(
                {
                    "priority": "P1",
                    "action": f"继续准备必交证据：{ev['required_passed']}/{ev['required']} 已通过",
                    "reason": "必交证据未通过会阻断提交预检。",
                }
            )
        elif not ev["required"]:
            actions.append(
                {
                    "priority": "P1",
                    "action": f"初始化证据台账：python3 -m anxiaobei evidence init {self.base}",
                    "reason": "判型完成后应把适用路径的材料转成可跟踪证据。",
                }
            )
        if summary["claims"]["total"] == 0:
            actions.append(
                {
                    "priority": "P1",
                    "action": f"建立证据图谱：python3 -m anxiaobei evidence init {self.base}",
                    "reason": "报告中的每个结论都应能追到证据。",
                }
            )
        if not summary["review"]["ran"]:
            actions.append(
                {
                    "priority": "P1",
                    "action": "材料齐后运行：python3 -m anxiaobei review <案件> --materials <材料目录>",
                    "reason": "先做跨文件一致性检查，再做提交预检。",
                }
            )
        elif summary["review"]["blockers"]:
            actions.append(
                {
                    "priority": "P0",
                    "action": f"修复材料审查的 {summary['review']['blockers']} 个阻断项",
                    "reason": "提交预检会继承材料审查的阻断项。",
                }
            )
        if not summary["preflight"]["ran"]:
            actions.append(
                {
                    "priority": "P2",
                    "action": "组包后运行：python3 -m anxiaobei preflight <案件> --packet <提交包目录>",
                    "reason": "预检会核对必交项、文件、校验和、事实和审查结论。",
                }
            )
        for task in [t for t in self.tasks() if t.get("status") in {"open", "doing", "blocked"}][:5]:
            actions.append(
                {
                    "priority": task.get("priority", "P2"),
                    "action": f"[{task.get('id')}] {task.get('title')}",
                    "reason": task.get("reason", ""),
                }
            )
        order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
        actions.sort(key=lambda a: order.get(a.get("priority", "P2"), 9))
        return actions


def init_case(
    path: Path,
    name: str = "",
    company: str = "",
    region: str = "",
    product: str = "",
    answers: dict[str, Any] | None = None,
    force: bool = False,
) -> CaseStore:
    case_dir = path
    case_file = case_dir / CASE_FILE
    if case_file.exists() and not force:
        raise AnxiaobeiError(f"案件已存在：{case_file}；加 --force 才覆盖")
    if case_file.exists() and force:
        for filename in (DIAGNOSIS_JSON, DIAGNOSIS_MD, EVIDENCE_CSV, CLAIMS_CSV, GRAPH_MD):
            (case_dir / filename).unlink(missing_ok=True)
        for dirname in (REVIEW_DIR, PREFLIGHT_DIR):
            shutil.rmtree(case_dir / dirname, ignore_errors=True)
    case_dir.mkdir(parents=True, exist_ok=True)
    data = default_case(project_name=name, company=company, region=region, product=product)
    if answers:
        _deep_merge(data, answers)
    data["case_id"] = (
        f"case-{slugify(name or company or product or case_dir.name)}-{now_iso()[:10].replace('-', '')}"
    )
    data["timeline"] = [
        {
            "at": data["created_at"],
            "type": "status",
            "summary": "创建案件：信息收集",
            "actor": "system",
            "to_status": "intake",
        }
    ]
    data["facts"] = data.get("facts") or [dict(fact) for fact in DEFAULT_FACTS]
    # 把参数写入事实表，保证单一事实表从一开始就有值
    mappings = {
        "company_name": company,
        "product_name": product,
    }
    for fact in data["facts"]:
        key = fact.get("key")
        if key in mappings and mappings[key]:
            fact["value"] = mappings[key]
    store = CaseStore.__new__(CaseStore)
    store.path = case_dir
    store.base = case_dir
    store.file = case_file
    store.data = data
    store._normalize()
    store.sync_facts_from_case(overwrite_empty=True)
    store.save()
    _write_case_readme(store)
    return store


def _write_case_readme(store: CaseStore) -> None:
    text = f"""# 案件工作台：{store.data.get('project', {}).get('name') or store.data.get('case_id')}

本目录由案小备创建，所有材料都围绕 `case.json` 中的单一事实表维护。

## 常用命令

```bash
python3 -m anxiaobei status {store.base}
python3 -m anxiaobei next {store.base}
python3 -m anxiaobei diagnose {store.base}
python3 -m anxiaobei evidence init {store.base}
python3 -m anxiaobei evidence check {store.base}
python3 -m anxiaobei review {store.base} --materials {store.base}/materials
python3 -m anxiaobei preflight {store.base} --packet {store.base}/packet
```

## 目录

- `case.json`：案件状态、主体/产品/模型、判型输入、事实表、任务；
- `diagnosis.json` / `diagnosis.md`：确定性判型和依据；
- `evidence.csv`：材料证据台账；
- `claims.csv`：主张—证据图谱；
- `review/`：材料审查结果；
- `preflight/`：提交预检结果。

> 本工具只做辅助，不代替企业提交，不承诺审核通过。
"""
    (store.base / "README.md").write_text(text, encoding="utf-8")
