"""环境与案件健康诊断：让用户在提交前先确认工具链可用。"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .case import CaseStore
from .constants import LOCAL_AUTHORITIES, REPO_ROOT, TEMPLATE_CLAIMS, TEMPLATE_EVIDENCE
from .util import AnxiaobeiError, read_csv


def _check(name: str, status: str, detail: str) -> dict[str, str]:
    if status not in {"pass", "warn", "fail"}:
        raise ValueError(status)
    return {"name": name, "status": status, "detail": detail}


def _template_detail(path: Path, headers: list[str]) -> tuple[str, int]:
    if not path.exists():
        raise AnxiaobeiError(f"模板不存在：{path}")
    actual, rows = read_csv(path)
    missing = [header for header in headers if header not in actual]
    if missing:
        raise AnxiaobeiError(f"{path.name} 缺少列：{', '.join(missing)}")
    try:
        source = str(path.resolve().relative_to(REPO_ROOT.resolve()))
    except ValueError:
        source = "内置数据"
    return source, len(rows)


def run_doctor(case_path: Path | None = None) -> dict[str, Any]:
    checks: list[dict[str, str]] = []
    py_ok = sys.version_info >= (3, 10)
    checks.append(
        _check(
            "Python",
            "pass" if py_ok else "fail",
            f"{sys.version.split()[0]}（要求 >=3.10）",
        )
    )
    checks.append(_check("案小备", "pass", f"v{__version__}"))

    for label, path, headers in (
        ("证据模板", TEMPLATE_EVIDENCE, ["evidence_id", "track", "material", "required", "status"]),
        ("主张模板", TEMPLATE_CLAIMS, ["claim_id", "track", "claim", "claim_type", "status"]),
        ("属地表", LOCAL_AUTHORITIES, ["province", "official_site", "cac_local_page"]),
    ):
        try:
            source, count = _template_detail(path, headers)
            checks.append(_check(label, "pass", f"{source}（{count} 行）"))
        except (AnxiaobeiError, OSError) as exc:
            checks.append(_check(label, "fail", str(exc)))

    for tool, label, required in (
        ("pdftotext", "PDF 文本抽取", False),
        ("pdfinfo", "PDF 页数识别", False),
        ("textutil", "旧版 .doc 读取", False),
    ):
        found = shutil.which(tool)
        checks.append(
            _check(
                label,
                "pass" if found else ("warn" if not required else "fail"),
                found or "未安装；对应格式会提示降级",
            )
        )

    if case_path is not None:
        try:
            store = CaseStore(case_path)
            checks.append(_check("案件", "pass", f"{store.data.get('project', {}).get('name', '') or store.base.name}"))
            diagnosis = store.data.get("diagnosis") or {}
            checks.append(
                _check(
                    "判型",
                    "pass" if diagnosis else "warn",
                    "已生成" if diagnosis else "尚未运行 diagnose",
                )
            )
            for filename, label in (
                ("evidence.csv", "证据台账"),
                ("claims.csv", "主张台账"),
            ):
                path = store.base / filename
                checks.append(
                    _check(
                        label,
                        "pass" if path.exists() else "warn",
                        str(path.name) + (" 已存在" if path.exists() else " 未生成"),
                    )
                )
        except Exception as exc:
            checks.append(_check("案件", "fail", str(exc)))

    passed = sum(1 for item in checks if item["status"] == "pass")
    warned = sum(1 for item in checks if item["status"] == "warn")
    failed = sum(1 for item in checks if item["status"] == "fail")
    return {
        "version": __version__,
        "summary": {"pass": passed, "warn": warned, "fail": failed},
        "checks": checks,
        "ok": failed == 0,
    }


def render_doctor(result: dict[str, Any]) -> str:
    lines = [
        "# 环境诊断",
        "",
        f"- 通过：{result['summary']['pass']}；警告：{result['summary']['warn']}；失败：{result['summary']['fail']}",
        "",
        "| 检查 | 结果 | 说明 |",
        "|---|---|---|",
    ]
    labels = {"pass": "通过", "warn": "警告", "fail": "失败"}
    for item in result["checks"]:
        lines.append(
            f"| {item['name']} | {labels[item['status']]} | {item['detail']} |"
        )
    if result["summary"]["fail"]:
        lines.extend(["", "**存在失败项，先修复再继续。**"])
    else:
        lines.extend(["", "环境可用。可选工具缺失只会影响对应格式的解析。"])
    return "\n".join(lines)
