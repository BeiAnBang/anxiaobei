"""提交前预检：把判型、事实、证据、主张、材料审查和提交包放在一起核对。"""

from __future__ import annotations

import csv
import hashlib
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from .constants import (
    CLAIMS_CSV,
    EVIDENCE_CSV,
    PREFLIGHT_DIR,
    REVIEW_DIR,
)
from .diagnosis import is_diagnosis_stale
from .evidence import check_claims, load_evidence
from .review import review_materials, write_review
from .util import AnxiaobeiError, load_json, now_iso, save_json

SIGNATURE_WORDS = ("承诺书", "授权书", "任命", "合同", "协议", "章程")
CORE_FACTS_ALWAYS = ("company_name", "credit_code", "product_name")


def _issue(
    severity: str,
    area: str,
    code: str,
    message: str,
    *,
    file: str = "",
    line: int | None = None,
    suggestion: str = "",
) -> dict[str, Any]:
    return {
        "severity": severity,
        "area": area,
        "code": code,
        "file": file,
        "line": line,
        "message": message,
        "suggestion": suggestion,
    }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _required_tracks(store: Any) -> set[str]:
    diagnosis = store.data.get("diagnosis") or {}
    return {
        t.get("id", "")
        for t in diagnosis.get("tracks", [])
        if t.get("decision") == "required"
    }


def _required_fact_keys(store: Any) -> list[str]:
    tracks = _required_tracks(store)
    keys = list(CORE_FACTS_ALWAYS)
    if "icp" in tracks:
        keys.extend(["domain", "icp_number"])
    if "app_record" in tracks:
        keys.extend(["app_package", "app_record_number"])
    if tracks & {"genai_filing", "genai_registration", "algorithm_filing", "persona_assessment"}:
        keys.append("model_name")
    if "genai_registration" in tracks:
        keys.append("model_filing_number")
    if tracks & {"algorithm_filing", "persona_assessment"}:
        keys.append("safety_officer")
    # 去重并保持顺序
    return list(dict.fromkeys(keys))


def _packet_manifest(packet: Path) -> list[dict[str, str]]:
    manifest = packet / "manifest.csv"
    if not manifest.exists():
        raise AnxiaobeiError(f"提交包缺少 manifest.csv：{packet}")
    with manifest.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        headers = list(reader.fieldnames or [])
    required = {"evidence_id", "packet_path", "sha256", "size_bytes"}
    missing = required - set(headers)
    if missing:
        raise AnxiaobeiError(f"manifest.csv 缺少列：{sorted(missing)}")
    return rows


def _review_from_latest(store: Any) -> dict[str, Any] | None:
    path = store.base / REVIEW_DIR / "latest.json"
    return load_json(path) if path.exists() else None


def _date_in_past(value: str) -> bool:
    if not value:
        return False
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(value, fmt).date() < datetime.now().date()
        except ValueError:
            continue
    return False


def _add_review_issues(issues: list[dict[str, Any]], review: dict[str, Any], max_items: int = 30) -> None:
    for item in review.get("issues", [])[:max_items]:
        severity = item.get("severity", "warning")
        if severity not in {"blocker", "warning", "info"}:
            severity = "warning"
        issues.append(
            _issue(
                severity,
                "材料审查",
                f"review.{item.get('code', 'issue')}",
                item.get("message", ""),
                file=item.get("file", ""),
                line=item.get("line"),
                suggestion=item.get("suggestion", ""),
            )
        )
    total = len(review.get("issues", []))
    if total > max_items:
        issues.append(
            _issue(
                "warning",
                "材料审查",
                "review.truncated",
                f"材料审查还有 {total - max_items} 条问题未在预检中展开",
                suggestion="查看 review/latest.md 的完整清单。",
            )
        )


def preflight(store: Any, packet: Path | None = None, materials: Path | None = None) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    checks: list[dict[str, str]] = []
    diagnosis = store.data.get("diagnosis") or {}

    def check(name: str, status: str, detail: str = "") -> None:
        checks.append({"name": name, "status": status, "detail": detail})

    # 1. 判型
    if not diagnosis:
        issues.append(
            _issue("blocker", "判型", "diagnosis.missing", "案件还没有判型报告", suggestion="运行 diagnose 后再组包。")
        )
        check("判型", "fail", "无判型")
    elif is_diagnosis_stale(store.data, diagnosis):
        issues.append(
            _issue(
                "blocker",
                "判型",
                "diagnosis.stale",
                "判型输入已变化，旧判型不能用于提交",
                suggestion="重新运行 diagnose，并核对材料范围是否变化。",
            )
        )
        check("判型", "fail", "已过期")
    else:
        check("判型", "pass", f"{len(diagnosis.get('tracks', []))} 条路径")
    required_tracks = _required_tracks(store)
    if not required_tracks and diagnosis:
        issues.append(
            _issue(
                "warning",
                "判型",
                "diagnosis.nothing_required",
                "判型显示当前没有需要办理的备案/登记/评估事项，确认是否仍需提交材料",
                suggestion="如属地要求提交说明材料，按属地口径处理；不要为了“有编号”而申报。",
            )
        )

    # 2. 事实表
    missing = store.missing_facts(_required_fact_keys(store))
    if missing:
        issues.append(
            _issue(
                "blocker",
                "事实表",
                "facts.missing",
                "核心事实未填写：" + "、".join(f.get("label", f.get("key", "")) for f in missing),
                suggestion="用 fact set 补齐；所有材料从同一事实表取值。",
            )
        )
        check("事实表", "fail", f"缺 {len(missing)} 项")
    else:
        check("事实表", "pass", "核心字段已填")
    for fact in store.facts():
        if fact.get("confirmed") is False:
            issues.append(
                _issue(
                    "warning",
                    "事实表",
                    "facts.unconfirmed",
                    f"事实未确认：{fact.get('label', fact.get('key', ''))}",
                    suggestion="核对营业执照、备案系统或授权协议后标记确认。",
                )
            )

    # 3. 证据
    evidence_path = store.base / EVIDENCE_CSV
    if not evidence_path.exists():
        issues.append(
            _issue("blocker", "证据", "evidence.missing", "没有证据台账 evidence.csv", suggestion="运行 evidence init。")
        )
        check("证据", "fail", "无台账")
        evidence_rows: list[dict[str, str]] = []
    else:
        _, evidence_rows = load_evidence(evidence_path)
        required_rows = [r for r in evidence_rows if (r.get("required") or "").strip() == "必交"]
        passed = [r for r in required_rows if (r.get("status") or "").strip() == "通过"]
        if len(passed) < len(required_rows):
            pending = [r.get("evidence_id", "") for r in required_rows if (r.get("status") or "").strip() != "通过"]
            issues.append(
                _issue(
                    "blocker",
                    "证据",
                    "evidence.required.pending",
                    f"必交证据未全部通过：{len(passed)}/{len(required_rows)}；待处理：{', '.join(pending[:12])}",
                    suggestion="逐项补齐文件、版本、日期和复核人，再把状态改为通过。",
                )
            )
            check("证据", "fail", f"{len(passed)}/{len(required_rows)}")
        else:
            check("证据", "pass", f"{len(passed)}/{len(required_rows)}")
        for row in evidence_rows:
            eid = row.get("evidence_id", "")
            required = (row.get("required") or "").strip()
            status = (row.get("status") or "").strip()
            if required == "必交" and status == "不适用":
                issues.append(
                    _issue(
                        "blocker",
                        "证据",
                        "evidence.required.not_applicable",
                        f"{eid} 标记为必交，但同时标记不适用",
                        suggestion="确认适用性：确属必交则准备；确不适用则把 required 改为条件并写明理由。",
                    )
                )
            if required == "条件" and status in {"待准备", "准备中", "待审"}:
                issues.append(
                    _issue(
                        "warning",
                        "证据",
                        "evidence.conditional.pending",
                        f"条件项 {eid} 尚未判断是否适用：{row.get('material', '')}",
                        suggestion="适用则改为必交并准备；不适用则标不适用并写明理由。",
                    )
                )
            if required == "必交" and status == "通过":
                for field in ("file_name", "version", "date"):
                    if not (row.get(field) or "").strip():
                        issues.append(
                            _issue(
                                "blocker",
                                "证据",
                                f"evidence.{field}.missing",
                                f"{eid} 已通过，但 {field} 为空",
                                suggestion="补齐文件、版本和日期，保证可追溯。",
                            )
                        )
                if any(word in (row.get("material") or "") for word in SIGNATURE_WORDS):
                    issues.append(
                        _issue(
                            "info",
                            "证据",
                            "evidence.signature.manual",
                            f"{eid} 涉及签字/盖章材料，需人工核对",
                            suggestion="核对签字、公章、日期、骑缝章和原件一致性。",
                        )
                    )

    # 4. 主张—证据图谱
    claims_path = store.base / CLAIMS_CSV
    if not claims_path.exists():
        issues.append(
            _issue(
                "warning",
                "证据图谱",
                "claims.missing",
                "没有 claims.csv，报告结论无法按主张追踪到证据",
                suggestion="运行 evidence init 生成标准主张模板，或手工建立主张台账。",
            )
        )
    else:
        claim_result = check_claims(store, evidence_rows=evidence_rows)
        for item in claim_result["issues"]:
            issues.append(
                _issue(
                    item["severity"],
                    "证据图谱",
                    f"claims.{item['code']}",
                    item["message"],
                    suggestion=item.get("suggestion", ""),
                )
            )
        check("证据图谱", "pass" if claim_result["summary"]["blockers"] == 0 else "fail", f"{claim_result['claim_count']} 项主张")

    # 5. 材料审查
    review = None
    if materials is not None:
        review = review_materials(store, materials)
        write_review(store, review)
        check("材料审查", "pass" if review["summary"]["blockers"] == 0 else "fail", "本次运行")
    else:
        review = _review_from_latest(store)
        if review is None:
            issues.append(
                _issue(
                    "warning",
                    "材料审查",
                    "review.missing",
                    "还没有材料审查结果",
                    suggestion="运行 review --materials <材料目录>。",
                )
            )
            check("材料审查", "warn", "未运行")
        else:
            check("材料审查", "pass" if review["summary"]["blockers"] == 0 else "fail", "读取 latest")
    if review:
        _add_review_issues(issues, review)

    # 6. 提交包
    packet_rows: list[dict[str, str]] = []
    if packet is None:
        issues.append(
            _issue(
                "warning",
                "提交包",
                "packet.not_provided",
                "未提供提交包目录，只做了案件级预检",
                suggestion="用 build_packet.py 组包后加 --packet 做最终预检。",
            )
        )
        check("提交包", "warn", "未提供")
    elif not packet.exists():
        issues.append(_issue("blocker", "提交包", "packet.missing", f"提交包目录不存在：{packet}"))
        check("提交包", "fail", "目录不存在")
    else:
        try:
            packet_rows = _packet_manifest(packet)
            check("提交包", "pass", f"{len(packet_rows)} 个文件")
        except AnxiaobeiError as exc:
            issues.append(_issue("blocker", "提交包", "packet.manifest", str(exc)))
            check("提交包", "fail", "manifest 错误")
        manifest_ids = {r.get("evidence_id", "") for r in packet_rows}
        manifest_paths = {r.get("packet_path", "") for r in packet_rows}
        for row in packet_rows:
            rel = Path(row.get("packet_path", ""))
            if rel.is_absolute() or ".." in rel.parts:
                issues.append(
                    _issue(
                        "blocker",
                        "提交包",
                        "packet.path.invalid",
                        f"manifest 路径越界：{row.get('packet_path', '')}",
                        suggestion="packet_path 必须是提交包内的相对路径；重新组包。",
                    )
                )
                continue
            path = packet / rel
            if not path.is_file():
                issues.append(
                    _issue(
                        "blocker",
                        "提交包",
                        "packet.file.missing",
                        f"manifest 中的文件不存在：{row.get('packet_path', '')}",
                        suggestion="重新组包，不要手工改 manifest。",
                    )
                )
                continue
            try:
                size = str(path.stat().st_size)
                digest = sha256_file(path)
            except OSError as exc:
                issues.append(_issue("blocker", "提交包", "packet.file.read", f"读取失败：{path.name}：{exc}"))
                continue
            if row.get("size_bytes") and str(row.get("size_bytes")) != size:
                issues.append(
                    _issue(
                        "blocker",
                        "提交包",
                        "packet.size.mismatch",
                        f"文件大小与 manifest 不一致：{row.get('packet_path')}",
                        suggestion="重新生成 manifest，确认文件未被替换。",
                    )
                )
            if row.get("sha256") and digest != row.get("sha256"):
                issues.append(
                    _issue(
                        "blocker",
                        "提交包",
                        "packet.sha256.mismatch",
                        f"SHA-256 与 manifest 不一致：{row.get('packet_path')}",
                        suggestion="文件可能被替换或损坏；重新组包并冻结版本。",
                    )
                )
            if path.stat().st_size == 0:
                issues.append(_issue("blocker", "提交包", "packet.file.empty", f"空文件：{row.get('packet_path')}"))
            if re.search(r"最终版|最新版|副本|修改后|未命名", path.name):
                issues.append(
                    _issue(
                        "warning",
                        "提交包",
                        "packet.file.nonfinal",
                        f"文件名含非定稿字样：{path.name}",
                        suggestion="重新命名并更新 manifest。",
                    )
                )
        for row in evidence_rows:
            if (row.get("required") or "").strip() == "必交" and (row.get("status") or "").strip() == "通过":
                if row.get("evidence_id") not in manifest_ids:
                    issues.append(
                        _issue(
                            "blocker",
                            "提交包",
                            "packet.required.missing",
                            f"必交证据 {row.get('evidence_id')} 不在提交包 manifest 中",
                            suggestion="检查 build_packet.py 的 --include-status 和文件命名。",
                        )
                    )
        # 额外文件：允许目录和 manifest 本身
        if packet.is_dir():
            extras = []
            for path in packet.rglob("*"):
                if path.is_file() and path.name != "manifest.csv":
                    rel = path.relative_to(packet).as_posix()
                    if rel not in manifest_paths and not rel.startswith("00-封面与目录/"):
                        extras.append(rel)
            if extras:
                issues.append(
                    _issue(
                        "warning",
                        "提交包",
                        "packet.extra",
                        f"提交包有 {len(extras)} 个文件不在 manifest 中",
                        suggestion="确认是否需要提交；不需要的移除，需要的重新组包。",
                    )
                )

    # 7. 时间
    target = (store.data.get("project") or {}).get("target_submission", "")
    if _date_in_past(target):
        issues.append(
            _issue(
                "warning",
                "排期",
                "schedule.target_past",
                f"计划提交日期已过：{target}",
                suggestion="更新项目计划，或说明延期原因。",
            )
        )

    severity_order = {"blocker": 0, "warning": 1, "info": 2}
    issues.sort(key=lambda i: (severity_order.get(i["severity"], 9), i["area"], i["code"]))
    blockers = sum(1 for i in issues if i["severity"] == "blocker")
    warnings = sum(1 for i in issues if i["severity"] == "warning")
    infos = sum(1 for i in issues if i["severity"] == "info")
    result = "blocked" if blockers else ("ready_with_warnings" if warnings else "ready")
    store.data["status"] = "ready" if result == "ready" else ("preparing" if blockers else "ready")
    store.save()
    return {
        "generated_at": now_iso(),
        "case_id": store.data.get("case_id", ""),
        "result": result,
        "summary": {"blockers": blockers, "warnings": warnings, "infos": infos},
        "checks": checks,
        "issues": issues,
        "scope": {
            "packet": str(packet) if packet else "",
            "materials": str(materials) if materials else "",
            "required_tracks": sorted(required_tracks),
            "packet_files": len(packet_rows),
        },
    }


def render_preflight(result: dict[str, Any]) -> str:
    s = result["summary"]
    result_label = {
        "ready": "可提交（仍须人工复核）",
        "ready_with_warnings": "仅有警告，可提交但需逐条确认",
        "blocked": "有阻断项，不能提交",
    }.get(result["result"], result["result"])
    lines = [
        "# 提交预检报告",
        "",
        f"- 案件：{result.get('case_id', '')}",
        f"- 生成时间：{result.get('generated_at', '')}",
        f"- 结论：**{result_label}**",
        f"- 阻断：{s['blockers']}；警告：{s['warnings']}；提示：{s['infos']}",
        "",
        "## 一、检查项",
        "",
        "| 检查 | 结果 | 说明 |",
        "|---|---|---|",
    ]
    status_label = {"pass": "通过", "warn": "警告", "fail": "失败"}
    for check in result.get("checks", []):
        lines.append(f"| {check['name']} | {status_label.get(check['status'], check['status'])} | {check.get('detail', '')} |")

    lines.extend(["", "## 二、问题清单", ""])
    if not result["issues"]:
        lines.append("未发现问题。提交前仍需人工核对签章、扫描件和线上功能。")
    else:
        lines.extend(["| 级别 | 领域 | 问题 | 建议 |", "|---|---|---|---|"])
        for issue in result["issues"]:
            prefix = f"{issue['file']}" if issue.get("file") else ""
            if issue.get("line"):
                prefix += f":{issue['line']}"
            msg = f"{prefix} {issue['message']}".strip()
            lines.append(f"| {issue['severity']} | {issue['area']} | {msg} | {issue.get('suggestion', '')} |")

    lines.extend(
        [
            "",
            "## 三、预检边界",
            "",
            "- 预检不验证公章真伪、签字笔迹、扫描件清晰度，也不保证审核通过。",
            "- 预检通过只表示当前材料在结构、证据、事实和文件完整性上未发现阻断项。",
            "- 提交前必须由企业负责人和经办人做一次人工复核，并冻结版本。",
            "",
        ]
    )
    return "\n".join(lines)


def write_preflight(store: Any, result: dict[str, Any]) -> Path:
    out = store.base / PREFLIGHT_DIR
    out.mkdir(parents=True, exist_ok=True)
    save_json(out / "latest.json", result)
    path = out / "latest.md"
    path.write_text(render_preflight(result), encoding="utf-8")
    return path
