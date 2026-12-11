"""证据台账与主张—证据图谱。"""

from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any, Iterable

from .constants import (
    CLAIM_HEADERS,
    CLAIM_STATUS,
    CLAIM_TYPES,
    CLAIMS_CSV,
    EVIDENCE_CSV,
    EVIDENCE_HEADERS,
    EVIDENCE_REQUIRED,
    EVIDENCE_STATUS,
    GRAPH_MD,
    TEMPLATE_CLAIMS,
    TEMPLATE_EVIDENCE,
    TRACKS,
)
from .util import (
    AnxiaobeiError,
    normalize,
    now_iso,
    read_csv,
    split_ids,
    unique_id,
    write_csv,
)


def track_map() -> dict[str, str]:
    return {meta["evidence"]: track_id for track_id, meta in TRACKS.items()}


def selected_evidence_tracks(store: Any) -> list[str]:
    diagnosis = store.data.get("diagnosis") or {}
    tracks = {t.get("id"): t for t in diagnosis.get("tracks", [])}
    selected = {"COMMON"}
    if not tracks:
        selected.add("LABEL")
        return sorted(selected)
    for track_id in ("genai_filing", "genai_registration", "algorithm_filing", "persona_assessment"):
        track = tracks.get(track_id)
        if track and track.get("decision") == "required":
            selected.add(track.get("evidence_track", TRACKS[track_id]["evidence"]))
    label = tracks.get("labeling")
    if label and label.get("decision") == "required":
        selected.add("LABEL")
    post = tracks.get("post_filing")
    if post and post.get("decision") == "required":
        selected.add("POST")
    return sorted(selected)


def _template_rows(template: Path, headers: list[str]) -> list[dict[str, str]]:
    if not template.exists():
        raise AnxiaobeiError(f"模板不存在：{template}")
    actual, rows = read_csv(template)
    missing = [h for h in headers if h not in actual]
    if missing:
        raise AnxiaobeiError(f"{template.name} 缺少列：{missing}")
    return rows


def init_evidence(store: Any, tracks: list[str] | None = None, force: bool = False) -> dict[str, Any]:
    evidence_path = store.base / EVIDENCE_CSV
    claims_path = store.base / CLAIMS_CSV
    if evidence_path.exists() and not force:
        raise AnxiaobeiError(f"证据台账已存在：{evidence_path}；加 --force 才覆盖")
    if not tracks:
        from .diagnosis import is_diagnosis_stale

        diagnosis = store.data.get("diagnosis") or {}
        if not diagnosis:
            raise AnxiaobeiError("先运行 diagnose 再初始化证据台账；或用 --tracks 显式指定证据轨道")
        if is_diagnosis_stale(store.data, diagnosis):
            raise AnxiaobeiError("判型已过期，先重新运行 diagnose 再初始化证据台账")
    selected = [t.strip().upper() for t in tracks] if tracks else selected_evidence_tracks(store)
    allowed = {meta["evidence"] for meta in TRACKS.values()} | {"COMMON"}
    bad = [t for t in selected if t not in allowed]
    if bad:
        raise AnxiaobeiError(f"未知证据轨道：{bad}；可选：{', '.join(sorted(allowed))}")
    rows = []
    for row in _template_rows(TEMPLATE_EVIDENCE, EVIDENCE_HEADERS):
        if (row.get("track") or "").strip() not in selected:
            continue
        row = dict(row)
        row["status"] = "待准备"
        row["version"] = ""
        row["date"] = ""
        row["reviewer"] = ""
        rows.append(row)
    write_csv(evidence_path, EVIDENCE_HEADERS, rows)

    claim_rows = []
    if TEMPLATE_CLAIMS.exists():
        for row in _template_rows(TEMPLATE_CLAIMS, CLAIM_HEADERS):
            if (row.get("track") or "").strip() not in selected:
                continue
            row = dict(row)
            row["status"] = "待证"
            row["notes"] = row.get("notes", "")
            claim_rows.append(row)
    write_csv(claims_path, CLAIM_HEADERS, claim_rows)

    store.log_event(
        "evidence",
        f"初始化证据台账：{len(rows)} 项证据、{len(claim_rows)} 项主张",
        actor="system",
        save=False,
    )
    if store.data.get("status") in {"diagnosed", "intake", ""}:
        store.set_status("preparing", reason="初始化证据台账", actor="system", automatic=True)
    else:
        store.save()
    return {
        "evidence": len(rows),
        "claims": len(claim_rows),
        "tracks": selected,
        "evidence_path": str(evidence_path),
        "claims_path": str(claims_path),
    }


def load_evidence(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    if not path.exists():
        raise AnxiaobeiError(f"证据台账不存在：{path}")
    headers, rows = read_csv(path)
    missing = [h for h in EVIDENCE_HEADERS if h not in headers]
    if missing:
        raise AnxiaobeiError(f"证据台账缺少列：{missing}")
    return headers, rows


def load_claims(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    if not path.exists():
        return list(CLAIM_HEADERS), []
    headers, rows = read_csv(path)
    missing = [h for h in CLAIM_HEADERS if h not in headers]
    if missing:
        raise AnxiaobeiError(f"主张台账缺少列：{missing}")
    return headers, rows


def set_evidence(
    store: Any,
    evidence_id: str,
    field: str,
    value: str,
) -> dict[str, str]:
    headers, rows = load_evidence(store.base / EVIDENCE_CSV)
    if field not in EVIDENCE_HEADERS:
        raise AnxiaobeiError(f"未知字段：{field}；可选：{', '.join(EVIDENCE_HEADERS)}")
    target = None
    for row in rows:
        if (row.get("evidence_id") or "").strip() == evidence_id:
            target = row
            break
    if target is None:
        raise AnxiaobeiError(f"证据不存在：{evidence_id}")
    if field == "status" and value not in EVIDENCE_STATUS:
        raise AnxiaobeiError(f"status 必须是 {', '.join(EVIDENCE_STATUS)} 之一")
    if field == "required" and value not in EVIDENCE_REQUIRED:
        raise AnxiaobeiError(f"required 必须是 {', '.join(EVIDENCE_REQUIRED)} 之一")
    target[field] = value
    write_csv(store.base / EVIDENCE_CSV, headers, rows)
    return target


def _issue(severity: str, code: str, message: str, evidence_id: str = "", suggestion: str = "") -> dict[str, str]:
    return {
        "severity": severity,
        "code": code,
        "evidence_id": evidence_id,
        "message": message,
        "suggestion": suggestion,
    }


def check_evidence(store: Any) -> dict[str, Any]:
    path = store.base / EVIDENCE_CSV
    headers, rows = load_evidence(path)
    issues: list[dict[str, str]] = []
    seen: set[str] = set()
    for index, row in enumerate(rows, start=2):
        eid = (row.get("evidence_id") or "").strip()
        if not eid:
            issues.append(_issue("blocker", "evidence.id.empty", f"第 {index} 行 evidence_id 为空"))
            continue
        if eid in seen:
            issues.append(_issue("blocker", "evidence.id.duplicate", f"evidence_id 重复：{eid}", eid))
        seen.add(eid)
        required = (row.get("required") or "").strip()
        status = (row.get("status") or "").strip()
        if required not in EVIDENCE_REQUIRED:
            issues.append(
                _issue("warning", "evidence.required.invalid", f"required 值不约定：{required!r}", eid, "改为 必交/条件/建议")
            )
        if status not in EVIDENCE_STATUS:
            issues.append(
                _issue("warning", "evidence.status.invalid", f"status 值不约定：{status!r}", eid, "改为待准备/准备中/待审/通过/不通过/不适用")
            )
        if required == "必交" and status == "通过":
            for field in ("file_name", "version", "date"):
                if not (row.get(field) or "").strip():
                    issues.append(
                        _issue("blocker", f"evidence.{field}.missing", f"必交项已标记通过，但 {field} 为空", eid)
                    )
        if required == "条件" and status in {"待准备", "准备中", "待审"}:
            issues.append(
                _issue("warning", "evidence.conditional.pending", "条件项尚未判断是否适用或尚未处理", eid, "判断适用则改必交并准备；不适用则标不适用")
            )
    if not rows:
        issues.append(_issue("blocker", "evidence.empty", "证据台账没有数据行"))
    graph = check_claims(store, evidence_rows=rows)
    issues.extend(graph["issues"])
    from .attachments import attachment_issues

    issues.extend(attachment_issues(store, rows))
    blockers = sum(1 for i in issues if i["severity"] == "blocker")
    warnings = sum(1 for i in issues if i["severity"] == "warning")
    return {
        "generated_at": now_iso(),
        "case_id": store.data.get("case_id", ""),
        "evidence_count": len(rows),
        "claim_count": graph["claim_count"],
        "summary": {"blockers": blockers, "warnings": warnings},
        "issues": issues,
    }


def _claim_rows(store: Any) -> tuple[list[str], list[dict[str, str]]]:
    return load_claims(store.base / CLAIMS_CSV)


def check_claims(store: Any, evidence_rows: list[dict[str, str]] | None = None) -> dict[str, Any]:
    if evidence_rows is None:
        _, evidence_rows = load_evidence(store.base / EVIDENCE_CSV)
    evidence = {r.get("evidence_id", "").strip(): r for r in evidence_rows}
    _, rows = _claim_rows(store)
    issues: list[dict[str, str]] = []
    seen: set[str] = set()
    for index, row in enumerate(rows, start=2):
        cid = (row.get("claim_id") or "").strip()
        if not cid:
            issues.append(_issue("blocker", "claim.id.empty", f"第 {index} 行 claim_id 为空"))
            continue
        if cid in seen:
            issues.append(_issue("blocker", "claim.id.duplicate", f"claim_id 重复：{cid}", cid))
        seen.add(cid)
        if not (row.get("claim") or "").strip():
            issues.append(_issue("blocker", "claim.text.empty", "主张内容为空", cid))
        ctype = (row.get("claim_type") or "").strip()
        status = (row.get("status") or "").strip()
        if ctype and ctype not in CLAIM_TYPES:
            issues.append(_issue("warning", "claim.type.invalid", f"claim_type 不约定：{ctype!r}", cid))
        if status not in CLAIM_STATUS:
            issues.append(_issue("warning", "claim.status.invalid", f"status 不约定：{status!r}", cid))
        ids = split_ids(row.get("evidence_ids", ""))
        if status == "已证" and not ids:
            issues.append(_issue("blocker", "claim.evidence.missing", "标记已证但没有关联证据", cid))
        for eid in ids:
            if eid not in evidence:
                issues.append(_issue("blocker", "claim.evidence.unknown", f"关联证据不存在：{eid}", cid))
                continue
            if status == "已证" and (evidence[eid].get("status") or "").strip() != "通过":
                issues.append(
                    _issue("blocker", "claim.evidence.not_passed", f"标记已证，但证据 {eid} 状态不是“通过”", cid)
                )
        if status == "待证":
            issues.append(_issue("warning", "claim.pending", "主张仍待证，报告定稿前应补齐", cid))
    if not rows:
        issues.append(
            _issue(
                "warning",
                "claim.empty",
                "主张台账没有数据行，报告结论无法按主张追踪到证据",
                suggestion="运行 evidence init 生成标准主张模板，或手工添加主张。",
            )
        )
    for issue in issues:
        if issue.get("evidence_id") and not issue["message"].startswith(issue["evidence_id"]):
            issue["message"] = f"{issue['evidence_id']}: {issue['message']}"
    return {
        "claim_count": len(rows),
        "issues": issues,
        "summary": {
            "blockers": sum(1 for i in issues if i["severity"] == "blocker"),
            "warnings": sum(1 for i in issues if i["severity"] == "warning"),
        },
    }


def add_claim(
    store: Any,
    claim: str,
    section: str = "",
    track: str = "COMMON",
    claim_type: str = "事实",
    evidence_ids: str = "",
    owner: str = "",
    claim_id: str = "",
) -> dict[str, str]:
    headers, rows = _claim_rows(store)
    ids = [r.get("claim_id", "") for r in rows]
    cid = claim_id.strip() or unique_id("CL", ids)
    if any((r.get("claim_id") or "").strip() == cid for r in rows):
        raise AnxiaobeiError(f"claim_id 已存在：{cid}")
    if claim_type not in CLAIM_TYPES:
        raise AnxiaobeiError(f"claim_type 必须是 {', '.join(CLAIM_TYPES)} 之一")
    allowed_tracks = {"COMMON"} | {meta["evidence"] for meta in TRACKS.values()}
    track_value = track.strip().upper()
    if track_value not in allowed_tracks:
        raise AnxiaobeiError(f"track 必须是 {', '.join(sorted(allowed_tracks))} 之一")
    row = {
        "claim_id": cid,
        "track": track_value,
        "section": section,
        "claim": claim.strip(),
        "claim_type": claim_type,
        "evidence_ids": ";".join(split_ids(evidence_ids)),
        "status": "待证",
        "owner": owner,
        "notes": "",
    }
    if not row["claim"]:
        raise AnxiaobeiError("claim 不能为空")
    rows.append(row)
    write_csv(store.base / CLAIMS_CSV, headers, rows)
    return row


def _validate_claim_evidence(store: Any, evidence_ids: str) -> None:
    ids = split_ids(evidence_ids)
    if not ids:
        raise AnxiaobeiError("主张标“已证”前，至少要关联一项证据")
    _, rows = load_evidence(store.base / EVIDENCE_CSV)
    evidence = {(r.get("evidence_id") or "").strip(): r for r in rows}
    missing = [eid for eid in ids if eid not in evidence]
    if missing:
        raise AnxiaobeiError(f"关联证据不存在：{', '.join(missing)}")
    pending = [
        eid
        for eid in ids
        if (evidence[eid].get("status") or "").strip() != "通过"
    ]
    if pending:
        raise AnxiaobeiError(
            f"关联证据尚未通过：{', '.join(pending)}；先补齐文件、版本、日期和复核人，再把证据状态改为通过"
        )


def set_claim(
    store: Any,
    claim_id: str,
    field: str,
    value: str,
) -> dict[str, str]:
    headers, rows = _claim_rows(store)
    if field not in CLAIM_HEADERS:
        raise AnxiaobeiError(f"未知字段：{field}；可选：{', '.join(CLAIM_HEADERS)}")
    target = None
    for row in rows:
        if (row.get("claim_id") or "").strip() == claim_id:
            target = row
            break
    if target is None:
        raise AnxiaobeiError(f"主张不存在：{claim_id}")
    if field == "status" and value not in CLAIM_STATUS:
        raise AnxiaobeiError(f"status 必须是 {', '.join(CLAIM_STATUS)} 之一")
    if field == "claim_type" and value not in CLAIM_TYPES:
        raise AnxiaobeiError(f"claim_type 必须是 {', '.join(CLAIM_TYPES)} 之一")
    if field == "track":
        allowed_tracks = {"COMMON"} | {meta["evidence"] for meta in TRACKS.values()}
        if value.strip().upper() not in allowed_tracks:
            raise AnxiaobeiError(f"track 必须是 {', '.join(sorted(allowed_tracks))} 之一")
        value = value.strip().upper()
    if field == "evidence_ids":
        value = ";".join(split_ids(value))
    if field == "status" and value == "已证":
        _validate_claim_evidence(store, target.get("evidence_ids") or "")
    target[field] = value
    write_csv(store.base / CLAIMS_CSV, headers, rows)
    return target


def prove_claim(store: Any, claim_id: str, evidence_ids: str) -> dict[str, str]:
    _validate_claim_evidence(store, evidence_ids)
    set_claim(store, claim_id, "evidence_ids", evidence_ids)
    return set_claim(store, claim_id, "status", "已证")


def render_evidence_check(result: dict[str, Any]) -> str:
    s = result["summary"]
    lines = [
        "# 证据与主张自检",
        "",
        f"- 生成时间：{result.get('generated_at', '')}",
        f"- 证据：{result.get('evidence_count', 0)} 项",
        f"- 主张：{result.get('claim_count', 0)} 项",
        f"- 阻断：{s['blockers']}；警告：{s['warnings']}",
        "",
        "## 问题清单",
        "",
    ]
    if not result["issues"]:
        lines.append("未发现问题。")
    else:
        lines.extend(["| 级别 | 代码 | 对象 | 问题 | 建议 |", "|---|---|---|---|---|"])
        for issue in result["issues"]:
            lines.append(
                f"| {issue['severity']} | `{issue['code']}` | {issue.get('evidence_id', '')} | {issue['message']} | {issue.get('suggestion', '')} |"
            )
    lines.append("")
    return "\n".join(lines)


def _mermaid_label(text: str) -> str:
    return text.replace('"', "'").replace("\n", " ")[:80]


def render_graph(store: Any) -> str:
    _, evidence_rows = load_evidence(store.base / EVIDENCE_CSV)
    _, claim_rows = _claim_rows(store)
    evidence = {r.get("evidence_id", ""): r for r in evidence_rows}
    lines = [
        "# 主张—证据图谱",
        "",
        "> 实线表示主张引用的证据；证据状态来自 `evidence.csv`。",
        "",
        "```mermaid",
        "flowchart LR",
        '  subgraph claims["主张"]',
    ]
    for row in claim_rows:
        cid = (row.get("claim_id") or "").replace("-", "_")
        label = _mermaid_label(f"{row.get('claim_id', '')} {row.get('claim', '')}")
        lines.append(f'    {cid}["{label}"]')
    lines.append("  end")
    lines.append('  subgraph evidence["证据"]')
    used = set()
    for row in claim_rows:
        for eid in split_ids(row.get("evidence_ids", "")):
            if eid in evidence and eid not in used:
                used.add(eid)
                node = re.sub(r"[^A-Za-z0-9_]", "_", eid)
                status = evidence[eid].get("status", "")
                label = _mermaid_label(f"{eid} {evidence[eid].get('material', '')}（{status}）")
                lines.append(f'    {node}["{label}"]')
    lines.append("  end")
    for row in claim_rows:
        cid = (row.get("claim_id") or "").replace("-", "_")
        for eid in split_ids(row.get("evidence_ids", "")):
            if eid in evidence:
                node = re.sub(r"[^A-Za-z0-9_]", "_", eid)
                lines.append(f"  {cid} --> {node}")
    lines.extend(["```", ""])
    return "\n".join(lines)


def write_graph(store: Any, path: Path | None = None) -> Path:
    target = path or (store.base / GRAPH_MD)
    target.write_text(render_graph(store), encoding="utf-8")
    return target
