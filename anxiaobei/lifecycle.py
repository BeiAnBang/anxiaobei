"""案件状态机与状态变更守卫。

状态只描述案件当前处在哪一步，不替代判型或预检结论。
`ready` 和 `submitted` 必须建立在最近一次提交预检之上；需要人工越级时，
必须显式使用 force 并写明 reason，事件会写入案件时间线。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .constants import CASE_STATUSES, CASE_STATUS_LABELS, PREFLIGHT_DIR
from .util import AnxiaobeiError, load_json, now_iso

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "intake": {"diagnosed", "preparing", "archived"},
    "diagnosed": {"intake", "preparing", "review", "archived"},
    "preparing": {"diagnosed", "review", "ready", "archived"},
    "review": {"preparing", "ready", "archived"},
    "ready": {"preparing", "review", "submitted", "archived"},
    "submitted": {"ready", "archived"},
    "archived": {"preparing"},
}

TERMINAL_STATUSES = {"submitted", "archived"}


def status_label(value: str) -> str:
    return CASE_STATUS_LABELS.get(value, value or "—")


def latest_preflight(store: Any) -> dict[str, Any] | None:
    path = store.base / PREFLIGHT_DIR / "latest.json"
    return load_json(path) if path.exists() else None


def preflight_is_stale(store: Any, preflight: dict[str, Any]) -> bool:
    """预检之后又改了证据、主张、审查或组包文件，旧结论不能再用。"""

    raw = str(preflight.get("generated_at") or "").strip()
    if not raw:
        return True
    try:
        generated = datetime.fromisoformat(raw).timestamp()
    except ValueError:
        return True
    watched = (
        "evidence.csv",
        "claims.csv",
        "review/latest.json",
        "packet/manifest.csv",
    )
    for relative in watched:
        path = store.base / relative
        if path.exists() and path.stat().st_mtime > generated + 1:
            return True
    return False


def _status_guard(store: Any, target: str) -> list[str]:
    issues: list[str] = []
    preflight = latest_preflight(store)
    if target == "ready":
        if preflight is None:
            issues.append("提交预检尚未运行；先运行 preflight 或 packet build")
        elif preflight.get("result") == "blocked":
            issues.append("最近一次提交预检仍有阻断项")
        elif preflight.get("result") not in {"ready", "ready_with_warnings"}:
            issues.append(f"最近一次提交预检结论为 {preflight.get('result') or '未知'}")
        elif preflight_is_stale(store, preflight):
            issues.append("最近一次提交预检之后，证据、主张、审查或组包文件又有变化；请重新预检")
    if target == "submitted":
        current = store.data.get("status", "intake")
        if current != "ready":
            issues.append("只有 ready 状态可以直接标记为 submitted")
        if preflight is None:
            issues.append("提交预检尚未运行")
        elif preflight.get("result") == "blocked":
            issues.append("最近一次提交预检仍有阻断项")
        elif preflight_is_stale(store, preflight):
            issues.append("最近一次提交预检之后，证据、主张、审查或组包文件又有变化；请重新预检")
    return issues


def set_status(
    store: Any,
    target: str,
    *,
    reason: str = "",
    actor: str = "user",
    force: bool = False,
    automatic: bool = False,
) -> dict[str, Any]:
    """切换案件状态并写入时间线。

    automatic=True 供 diagnose/review/preflight 等内部流程使用；
    对 submitted/archived 不做自动降级。人工切换受 ALLOWED_TRANSITIONS 约束。
    """

    if target not in CASE_STATUSES:
        raise AnxiaobeiError(f"未知状态：{target}；可选：{', '.join(CASE_STATUSES)}")
    current = store.data.get("status") or "intake"
    if current == "ready_for_preflight":
        current = "review"
        store.data["status"] = current

    if target == current:
        return {
            "at": now_iso(),
            "type": "status",
            "summary": f"状态保持：{status_label(current)}",
            "actor": actor,
            "from_status": current,
            "to_status": target,
            "reason": reason,
            "changed": False,
        }

    if automatic and current in TERMINAL_STATUSES:
        return {
            "at": now_iso(),
            "type": "status",
            "summary": f"案件已处于 {status_label(current)}，保持状态",
            "actor": actor,
            "from_status": current,
            "to_status": current,
            "reason": reason,
            "changed": False,
        }
    if not automatic and not force and target not in ALLOWED_TRANSITIONS.get(current, set()):
        allowed = "、".join(status_label(item) for item in sorted(ALLOWED_TRANSITIONS.get(current, set())))
        raise AnxiaobeiError(
            f"不能从 {status_label(current)} 直接变为 {status_label(target)}；"
            f"可转为：{allowed or '无'}。确需越级时加 --force 并写明 --reason。"
        )

    issues = _status_guard(store, target)
    if issues and not force:
        raise AnxiaobeiError(
            "；".join(issues) + "。如确需继续，加 --force 并写明 --reason。"
        )
    if issues and force and not reason.strip():
        raise AnxiaobeiError("使用 --force 变更状态必须提供 --reason")

    summary = f"{status_label(current)} → {status_label(target)}"
    if reason.strip():
        summary += f"：{reason.strip()}"
    event = store.log_event(
        "status",
        summary,
        actor=actor,
        save=False,
        from_status=current,
        to_status=target,
        reason=reason.strip(),
        changed=True,
    )
    store.data["status"] = target
    store.save()
    return event
