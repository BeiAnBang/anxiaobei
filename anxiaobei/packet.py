"""按证据台账组装提交包。

与 `scripts/build_packet.py` 共用同一套规则。命令行入口 `anxiaobei packet build`
会优先使用 `evidence attach` 登记的附件，再回退到材料目录搜索。
"""

from __future__ import annotations

import hashlib
import re
import shutil
from pathlib import Path
from typing import Any, Iterable

from .constants import EVIDENCE_CSV
from .util import AnxiaobeiError, atomic_write, read_csv, write_csv

FOLDER_BY_PREFIX = {
    "C": "01-主体资质",
    "A": "02-算法备案",
    "G": "03-生成式AI备案",
    "R": "04-生成式AI登记",
    "L": "05-标识",
    "P": "06-拟人化互动",
    "S": "07-备案后",
}
FOLDER_BY_TRACK = {
    "COMMON": "01-主体资质",
    "ALGO": "02-算法备案",
    "GENAI-FILING": "03-生成式AI备案",
    "GENAI-REG": "04-生成式AI登记",
    "LABEL": "05-标识",
    "PERSONA": "06-拟人化互动",
    "POST": "07-备案后",
}
MANIFEST_HEADERS = [
    "evidence_id",
    "track",
    "material",
    "required",
    "version",
    "date",
    "status",
    "packet_path",
    "source_file",
    "size_bytes",
    "sha256",
]
REQUIRED_COLUMNS = {
    "evidence_id",
    "track",
    "material",
    "required",
    "file_name",
    "version",
    "date",
    "status",
}


def sanitize(value: str, fallback: str = "材料") -> str:
    value = (value or "").strip()
    value = re.sub(r'[\\/:*?"<>|\r\n\t]', "-", value)
    value = re.sub(r"\s+", "", value)
    value = value.strip(".-_")
    return value[:80] or fallback


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def find_source(source_dir: Path | None, file_name: str, evidence_id: str) -> Path | None:
    if source_dir is None or not file_name.strip():
        return None
    raw = Path(file_name)
    if raw.is_absolute() and raw.is_file():
        return raw
    direct = source_dir / raw
    if direct.is_file():
        return direct
    name = raw.name
    candidates = [p for p in source_dir.rglob(name) if p.is_file()]
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        tagged = [p for p in candidates if evidence_id.lower() in str(p).lower()]
        if tagged:
            return sorted(tagged)[0]
        return sorted(candidates)[0]
    return None


def target_name(row: dict[str, Any], source: Path) -> str:
    eid = sanitize(str(row.get("evidence_id", "")), "E")
    material = sanitize(str(row.get("material", "")), "材料")
    version = sanitize(str(row.get("version", "") or "V1.0"), "V1.0")
    date = sanitize(str(row.get("date", "") or "未定稿"), "未定稿")
    suffix = source.suffix.lower() or ".bin"
    return f"{eid}-{material}-{version}-{date}{suffix}"


def _source_label(source: Path, case_base: Path | None, source_dir: Path | None) -> str:
    for base in (case_base, source_dir):
        if base is None:
            continue
        try:
            return source.resolve().relative_to(base.resolve()).as_posix()
        except ValueError:
            continue
    return source.name


def _result(
    *,
    output: Path,
    evidence_path: Path,
    include_status: Iterable[str],
    planned: list[dict[str, Any]],
    errors: list[str],
    warnings: list[str],
    manifest: Path | None = None,
    toc: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    return {
        "output": str(output),
        "evidence": str(evidence_path),
        "include_status": sorted(set(include_status)),
        "dry_run": dry_run,
        "files": len(planned),
        "planned": [
            {
                "evidence_id": item["row"].get("evidence_id", ""),
                "material": item["row"].get("material", ""),
                "source": str(item["source"]),
                "packet_path": item["rel"].as_posix(),
                "size_bytes": item["size"],
                "sha256": item["sha256"],
            }
            for item in planned
        ],
        "errors": errors,
        "warnings": warnings,
        "manifest": str(manifest) if manifest else "",
        "toc": str(toc) if toc else "",
    }


def build_packet(
    evidence_path: Path,
    source_dir: Path | None,
    output: Path,
    *,
    case_base: Path | None = None,
    attachments: dict[str, dict[str, Any]] | None = None,
    include_status: Iterable[str] = ("通过",),
    strict: bool = False,
    force: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """按证据台账组包，返回计划、警告、错误和 manifest 路径。"""

    include = {value.strip() for value in include_status if value.strip()}
    errors: list[str] = []
    warnings: list[str] = []
    planned: list[dict[str, Any]] = []
    attachments = attachments or {}

    if not evidence_path.exists():
        return _result(
            output=output,
            evidence_path=evidence_path,
            include_status=include,
            planned=planned,
            errors=[f"证据台账不存在：{evidence_path}"],
            warnings=warnings,
            dry_run=dry_run,
        )
    if source_dir is not None and not source_dir.is_dir():
        return _result(
            output=output,
            evidence_path=evidence_path,
            include_status=include,
            planned=planned,
            errors=[f"材料目录不存在：{source_dir}"],
            warnings=warnings,
            dry_run=dry_run,
        )
    if output.exists() and not output.is_dir():
        return _result(
            output=output,
            evidence_path=evidence_path,
            include_status=include,
            planned=planned,
            errors=[f"输出路径不是目录：{output}"],
            warnings=warnings,
            dry_run=dry_run,
        )
    if output.exists() and any(output.iterdir()) and not force:
        return _result(
            output=output,
            evidence_path=evidence_path,
            include_status=include,
            planned=planned,
            errors=[f"输出目录非空：{output}；加 --force 覆盖同名文件"],
            warnings=warnings,
            dry_run=dry_run,
        )

    headers, rows = read_csv(evidence_path)
    missing = sorted(REQUIRED_COLUMNS - set(headers))
    if missing:
        return _result(
            output=output,
            evidence_path=evidence_path,
            include_status=include,
            planned=planned,
            errors=[f"证据台账缺少列：{', '.join(missing)}"],
            warnings=warnings,
            dry_run=dry_run,
        )

    seen_ids: set[str] = set()
    seen_paths: set[str] = set()
    for row in rows:
        eid = (row.get("evidence_id") or "").strip()
        if not eid:
            errors.append("存在 evidence_id 为空的行")
            continue
        if eid in seen_ids:
            errors.append(f"{eid}：evidence_id 重复")
        seen_ids.add(eid)
        required = (row.get("required") or "").strip()
        status = (row.get("status") or "").strip()
        if required == "必交" and status != "通过":
            message = f"{eid}：必交项状态为 {status or '空'}"
            if strict:
                errors.append(message)
            else:
                warnings.append(message + "，已跳过")
            continue
        if status not in include:
            continue

        file_name = (row.get("file_name") or "").strip()
        source: Path | None = None
        attachment = attachments.get(eid)
        if attachment:
            try:
                relative = Path(str(attachment.get("path") or ""))
                if relative.is_absolute() or ".." in relative.parts:
                    raise AnxiaobeiError(f"附件路径越界：{relative}")
                candidate = (case_base / relative) if case_base else relative
                if candidate.is_file():
                    source = candidate
                else:
                    errors.append(f"{eid}：附件文件不存在：{relative}")
                    continue
            except AnxiaobeiError as exc:
                errors.append(f"{eid}：{exc}")
                continue
        if source is None:
            source = find_source(source_dir, file_name, eid)
        if source is None and case_base is not None and file_name:
            candidate = case_base / file_name
            if candidate.is_file():
                source = candidate
        if source is None:
            errors.append(
                f"{eid}：未找到文件 {file_name or '（file_name 为空）'}；"
                "先用 evidence attach 附加，或用 --source-dir 指定材料目录"
            )
            continue

        if source.stat().st_size == 0:
            warnings.append(f"{eid}：文件为空：{source.name}")
        prefix = eid.split("-", 1)[0].upper()
        folder = (
            FOLDER_BY_PREFIX.get(prefix)
            or FOLDER_BY_TRACK.get((row.get("track") or "").strip())
            or "09-其他"
        )
        relative_path = Path(folder) / target_name(row, source)
        key = relative_path.as_posix()
        if key in seen_paths:
            errors.append(f"{eid}：组包路径重复：{key}")
            continue
        seen_paths.add(key)
        planned.append(
            {
                "row": row,
                "source": source,
                "rel": relative_path,
                "sha256": sha256_file(source),
                "size": source.stat().st_size,
            }
        )

    if errors:
        return _result(
            output=output,
            evidence_path=evidence_path,
            include_status=include,
            planned=planned,
            errors=errors,
            warnings=warnings,
            dry_run=dry_run,
        )
    if not planned:
        return _result(
            output=output,
            evidence_path=evidence_path,
            include_status=include,
            planned=planned,
            errors=[
                f"没有可收录的文件；当前收录状态为 {', '.join(sorted(include)) or '空'}。"
                "先把证据状态改为通过并附加文件，或用 --include-status 调整范围。"
            ],
            warnings=warnings,
            dry_run=dry_run,
        )
    if dry_run:
        return _result(
            output=output,
            evidence_path=evidence_path,
            include_status=include,
            planned=planned,
            errors=errors,
            warnings=warnings,
            dry_run=True,
        )

    output.mkdir(parents=True, exist_ok=True)
    manifest_rows: list[dict[str, Any]] = []
    for item in planned:
        destination = output / item["rel"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item["source"], destination)
        row = item["row"]
        manifest_rows.append(
            {
                "evidence_id": row.get("evidence_id", ""),
                "track": row.get("track", ""),
                "material": row.get("material", ""),
                "required": row.get("required", ""),
                "version": row.get("version", ""),
                "date": row.get("date", ""),
                "status": row.get("status", ""),
                "packet_path": item["rel"].as_posix(),
                "source_file": _source_label(item["source"], case_base, source_dir),
                "size_bytes": item["size"],
                "sha256": item["sha256"],
            }
        )

    manifest = output / "manifest.csv"
    write_csv(manifest, MANIFEST_HEADERS, manifest_rows)
    toc = output / "00-封面与目录" / "材料总目录.md"
    lines = [
        "# 提交材料总目录",
        "",
        f"- 证据台账：`{evidence_path.name}`",
        f"- 收录状态：{', '.join(sorted(include))}",
        f"- 文件数量：{len(manifest_rows)}",
        "",
        "| 编号 | 材料 | 版本 | 日期 | 路径 |",
        "|---|---|---|---|---|",
    ]
    for row in manifest_rows:
        lines.append(
            f"| {row['evidence_id']} | {row['material']} | {row['version']} | "
            f"{row['date']} | `{row['packet_path']}` |"
        )
    lines.extend(
        [
            "",
            "> 本目录由案小备组包生成。提交前请人工核对盖章、签字、页码和测试账号。",
            "> manifest 只证明文件与台账的对应关系和校验和，不代表审核通过。",
        ]
    )
    atomic_write(toc, "\n".join(lines) + "\n")
    return _result(
        output=output,
        evidence_path=evidence_path,
        include_status=include,
        planned=planned,
        errors=errors,
        warnings=warnings,
        manifest=manifest,
        toc=toc,
    )


def default_output(store: Any) -> Path:
    return store.base / "packet"


def default_source_dir(store: Any) -> Path | None:
    materials = store.base / "materials"
    return materials if materials.is_dir() else None


def case_evidence_path(store: Any) -> Path:
    return store.base / EVIDENCE_CSV
