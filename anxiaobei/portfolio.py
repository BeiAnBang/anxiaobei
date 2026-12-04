"""案件组合视图：扫描一个目录下的多个案件。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .case import CaseStore
from .constants import PREFLIGHT_RESULT_LABELS
from .util import AnxiaobeiError


def find_case_dirs(root: Path) -> list[Path]:
    if not root.exists():
        raise AnxiaobeiError(f"目录不存在：{root}")
    if not root.is_dir():
        raise AnxiaobeiError(f"不是目录：{root}")
    if (root / "case.json").is_file():
        return [root]
    return sorted(
        path for path in root.iterdir() if path.is_dir() and (path / "case.json").is_file()
    )


def collect_cases(root: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in find_case_dirs(root):
        try:
            store = CaseStore(path)
            status = store.status()
            review = status["review"]
            preflight = status["preflight"]
            blockers = preflight["blockers"] if preflight["ran"] else review["blockers"]
            warnings = preflight["warnings"] if preflight["ran"] else review["warnings"]
            rows.append(
                {
                    "path": str(path),
                    "case_id": status["case_id"],
                    "project": status["project"] or path.name,
                    "company": status["company"],
                    "status": status["status"],
                    "updated_at": status["updated_at"],
                    "diagnosis": status["diagnosis"],
                    "facts": status["facts"],
                    "evidence": status["evidence"],
                    "claims": status["claims"],
                    "tasks": status["tasks"],
                    "review": review,
                    "preflight": preflight,
                    "blockers": blockers,
                    "warnings": warnings,
                }
            )
        except Exception as exc:  # 单个案件损坏不应拖垮整个组合视图
            rows.append(
                {
                    "path": str(path),
                    "case_id": "",
                    "project": path.name,
                    "company": "",
                    "status": "error",
                    "updated_at": "",
                    "diagnosis": {},
                    "facts": {},
                    "evidence": {},
                    "claims": {},
                    "tasks": {},
                    "review": {},
                    "preflight": {},
                    "blockers": 0,
                    "warnings": 0,
                    "error": str(exc),
                }
            )
    rows.sort(key=lambda row: row.get("updated_at", ""), reverse=True)
    return rows


def render_cases(rows: list[dict[str, Any]], root: Path) -> str:
    lines = [
        f"# 案件总览：{root}",
        "",
        f"发现 **{len(rows)}** 个案件。按更新时间倒序。",
        "",
    ]
    if not rows:
        lines.append("没有发现案件。先运行 `anxiaobei init <目录>` 创建。")
        return "\n".join(lines)
    lines.extend(
        [
            "| 案件 | 主体 | 状态 | 判型 | 必交证据 | 阻断 | 预检 | 更新 |",
            "|---|---|---|---|---|---|---|---|",
        ]
    )
    for row in rows:
        if row.get("error"):
            lines.append(
                f"| {_cell(row['project'])} | — | **error** | — | — | — | — | {_cell(row['error'])} |"
            )
            continue
        diagnosis = row["diagnosis"]
        if not diagnosis.get("has_diagnosis"):
            diagnosis_text = "未生成"
        elif diagnosis.get("stale"):
            diagnosis_text = "已过期"
        else:
            diagnosis_text = "已生成"
        evidence = row["evidence"]
        evidence_text = f"{evidence.get('required_passed', 0)}/{evidence.get('required', 0)}"
        preflight = row["preflight"]
        preflight_text = PREFLIGHT_RESULT_LABELS.get(
            preflight.get("result", ""),
            preflight.get("result") or ("已运行" if preflight.get("ran") else "未运行"),
        )
        lines.append(
            "| {project} | {company} | {status} | {diagnosis} | {evidence} | {blockers} | {preflight} | {updated} |".format(
                project=_cell(row["project"]),
                company=_cell(row["company"] or "—"),
                status=_cell(row["status"]),
                diagnosis=diagnosis_text,
                evidence=evidence_text,
                blockers=row.get("blockers", 0),
                preflight=_cell(preflight_text),
                updated=_cell(row.get("updated_at", "")[:16].replace("T", " ")),
            )
        )
    return "\n".join(lines)


def _cell(value: Any) -> str:
    return str(value).replace("|", "/").replace("\n", " ")
