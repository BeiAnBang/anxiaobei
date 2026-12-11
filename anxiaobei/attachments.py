"""证据文件闭环：把源文件复制进案件目录，记录路径、大小和 SHA-256。

台账里的 `file_name` 仍然保留，用于人工识别和旧流程兼容；附件索引是
组包时的权威来源。附件不会改变证据结论，只把状态从“待准备/准备中”
推进到“待审”，是否“通过”仍由复核人决定。
"""

from __future__ import annotations

import hashlib
import re
import shutil
from pathlib import Path
from typing import Any

from .constants import (
    ATTACHMENTS_JSON,
    EVIDENCE_CSV,
    EVIDENCE_FILES_DIR,
    EVIDENCE_STATUS,
)
from .util import AnxiaobeiError, load_json, now_iso, save_json, write_csv


def _index_path(store: Any) -> Path:
    return store.base / EVIDENCE_FILES_DIR / ATTACHMENTS_JSON


def _index(store: Any) -> dict[str, Any]:
    path = _index_path(store)
    if not path.exists():
        return {"schema_version": "1.0", "attachments": {}}
    data = load_json(path)
    attachments = data.get("attachments")
    if not isinstance(attachments, dict):
        raise AnxiaobeiError(f"附件索引格式错误：{path} 的 attachments 必须是对象")
    return data


def load_attachments(store: Any) -> dict[str, dict[str, Any]]:
    return dict(_index(store).get("attachments", {}))


def count_attachments(store: Any) -> int:
    return len(load_attachments(store))


def attachment_path(store: Any, meta: dict[str, Any]) -> Path:
    relative = str(meta.get("path") or "").strip()
    if not relative:
        raise AnxiaobeiError("附件索引缺少 path")
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts:
        raise AnxiaobeiError(f"附件路径必须是案件内相对路径：{relative}")
    return store.base / path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_name(name: str) -> str:
    value = Path(name).name
    value = re.sub(r'[\\/:*?"<>|\r\n\t]', "-", value)
    value = value.strip(" .")
    return value[:120] or "attachment.bin"


def _find_row(store: Any, evidence_id: str) -> tuple[list[str], list[dict[str, str]], dict[str, str]]:
    from .evidence import load_evidence

    headers, rows = load_evidence(store.base / EVIDENCE_CSV)
    for row in rows:
        if (row.get("evidence_id") or "").strip() == evidence_id:
            return headers, rows, row
    raise AnxiaobeiError(f"证据不存在：{evidence_id}")


def attach_file(
    store: Any,
    evidence_id: str,
    source: Path,
    *,
    version: str = "",
    date: str = "",
    reviewer: str = "",
    status: str = "",
    force: bool = False,
) -> dict[str, Any]:
    evidence_id = evidence_id.strip()
    if not evidence_id:
        raise AnxiaobeiError("evidence_id 不能为空")
    source = source.expanduser()
    if not source.exists():
        raise AnxiaobeiError(f"文件不存在：{source}")
    if not source.is_file():
        raise AnxiaobeiError(f"不是文件：{source}")
    if source.stat().st_size == 0:
        raise AnxiaobeiError(f"空文件不能作为证据附件：{source}")

    headers, rows, row = _find_row(store, evidence_id)
    current_status = (row.get("status") or "").strip()
    if status:
        if status not in EVIDENCE_STATUS:
            raise AnxiaobeiError(f"status 必须是 {', '.join(EVIDENCE_STATUS)} 之一")
        new_status = status
    elif current_status in {"待准备", "准备中", ""}:
        new_status = "待审"
    else:
        new_status = current_status

    data = _index(store)
    attachments = data.setdefault("attachments", {})
    previous = attachments.get(evidence_id) or {}

    target_dir = store.base / EVIDENCE_FILES_DIR / evidence_id
    target_dir.mkdir(parents=True, exist_ok=True)
    file_name = _safe_name(source.name)
    target = target_dir / file_name
    source_resolved = source.resolve()
    digest = sha256_file(source)
    size = source.stat().st_size

    replaced = False
    if target.exists() and target.resolve() != source_resolved:
        existing_digest = sha256_file(target)
        if existing_digest != digest and not force:
            raise AnxiaobeiError(
                f"同名附件已存在且内容不同：{target}；加 --force 覆盖"
            )
        replaced = existing_digest != digest

    if target.resolve() != source_resolved:
        shutil.copy2(source, target)

    old_path = str(previous.get("path") or "")
    new_path = target.relative_to(store.base).as_posix()
    if old_path and old_path != new_path:
        old_file = store.base / old_path
        if old_file.is_file() and old_file.resolve() != target.resolve():
            old_file.unlink()

    attachments[evidence_id] = {
        "evidence_id": evidence_id,
        "file_name": file_name,
        "path": new_path,
        "source_name": source.name,
        "sha256": digest,
        "size_bytes": size,
        "attached_at": now_iso(),
    }
    save_json(_index_path(store), data)

    row["file_name"] = new_path
    row["status"] = new_status
    if version:
        row["version"] = version
    if date:
        row["date"] = date
    if reviewer:
        row["reviewer"] = reviewer
    write_csv(store.base / EVIDENCE_CSV, headers, rows)

    store.log_event(
        "evidence.attach",
        f"附加证据 {evidence_id}：{file_name}（{new_status}）",
        actor="user",
    )
    if store.data.get("status") in {"intake", "diagnosed"}:
        store.set_status("preparing", reason=f"附加证据 {evidence_id}", actor="system", automatic=True)

    return {
        "evidence_id": evidence_id,
        "file_name": file_name,
        "path": new_path,
        "sha256": digest,
        "size_bytes": size,
        "status": new_status,
        "version": row.get("version", ""),
        "date": row.get("date", ""),
        "reviewer": row.get("reviewer", ""),
        "replaced": replaced,
    }


def attachment_issues(store: Any, evidence_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """校验附件索引与证据台账、磁盘文件是否一致。"""

    issues: list[dict[str, str]] = []
    attachments = load_attachments(store)
    rows = {(row.get("evidence_id") or "").strip(): row for row in evidence_rows}

    for evidence_id, meta in attachments.items():
        row = rows.get(evidence_id)
        if row is None:
            issues.append(
                {
                    "severity": "warning",
                    "code": "evidence.attachment.orphan",
                    "evidence_id": evidence_id,
                    "message": f"附件索引中的证据不存在：{evidence_id}",
                    "suggestion": "从 attachments.json 删除该条，或恢复证据台账行。",
                }
            )
            continue
        try:
            path = attachment_path(store, meta)
        except AnxiaobeiError as exc:
            issues.append(
                {
                    "severity": "blocker",
                    "code": "evidence.attachment.path",
                    "evidence_id": evidence_id,
                    "message": str(exc),
                    "suggestion": "重新附加文件。",
                }
            )
            continue
        if not path.is_file():
            issues.append(
                {
                    "severity": "blocker",
                    "code": "evidence.attachment.missing",
                    "evidence_id": evidence_id,
                    "message": f"附件文件不存在：{meta.get('path', '')}",
                    "suggestion": "重新附加文件；不要手工移动 evidence-files 目录。",
                }
            )
            continue
        if meta.get("size_bytes") is not None and str(path.stat().st_size) != str(meta.get("size_bytes")):
            issues.append(
                {
                    "severity": "blocker",
                    "code": "evidence.attachment.size",
                    "evidence_id": evidence_id,
                    "message": f"附件大小与索引不一致：{meta.get('path', '')}",
                    "suggestion": "文件可能被替换；重新附加并复核。",
                }
            )
        if meta.get("sha256") and sha256_file(path) != meta["sha256"]:
            issues.append(
                {
                    "severity": "blocker",
                    "code": "evidence.attachment.sha256",
                    "evidence_id": evidence_id,
                    "message": f"附件 SHA-256 与索引不一致：{meta.get('path', '')}",
                    "suggestion": "文件可能被替换；重新附加并复核。",
                }
            )
        if (row.get("file_name") or "").strip() != meta.get("path"):
            issues.append(
                {
                    "severity": "warning",
                    "code": "evidence.attachment.file_name",
                    "evidence_id": evidence_id,
                    "message": "证据台账 file_name 与附件索引不一致",
                    "suggestion": "用 evidence attach 重新登记，或手工同步 file_name。",
                }
            )

    for row in evidence_rows:
        evidence_id = (row.get("evidence_id") or "").strip()
        if not evidence_id or evidence_id in attachments:
            continue
        if (row.get("status") or "").strip() == "通过":
            issues.append(
                {
                    "severity": "warning",
                    "code": "evidence.attachment.unattached",
                    "evidence_id": evidence_id,
                    "message": "证据已标记通过，但没有本工具管理的附件文件",
                    "suggestion": "用 evidence attach 附加原件，确保组包时能找到文件。",
                }
            )
    return issues
