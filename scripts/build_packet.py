#!/usr/bin/env python3
"""按证据台账组装提交包。

用法：
  python3 scripts/build_packet.py --source-dir ./materials --output ./提交包
  python3 scripts/build_packet.py --source-dir ./materials --output ./提交包 --strict
  python3 scripts/build_packet.py --source-dir ./materials --output ./提交包 --dry-run
  python3 scripts/build_packet.py --evidence my-evidence.csv --source-dir ./materials --output ./包

规则：
- 读取 evidence-index.csv；
- 只收录 status 在 --include-status 中的行（默认“通过”）；
- 按 evidence_id 前缀分目录；
- 文件名统一为 [ID]-[材料简称]-[版本]-[日期].[扩展名]；
- 生成 manifest.csv 与 00-封面与目录/材料总目录.md；
- --strict：必交项缺失或状态不为“通过”时失败。

仅使用标准库。
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_EVIDENCE = ROOT / "references/templates/evidence-index.csv"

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


def sanitize(value: str, fallback: str = "材料") -> str:
    value = (value or "").strip()
    value = re.sub(r"[\\/:*?\"<>|\r\n\t]", "-", value)
    value = re.sub(r"\s+", "", value)
    value = value.strip(".-_")
    return value[:80] or fallback


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def find_source(source_dir: Path, file_name: str, evidence_id: str) -> Path | None:
    """先按文件名精确找，再按 ID 前缀找，最后递归按文件名后缀找。"""
    name = Path(file_name).name
    direct = source_dir / name
    if direct.is_file():
        return direct
    candidates = [p for p in source_dir.rglob(name) if p.is_file()]
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        # 优先路径中包含 evidence_id 的
        tagged = [p for p in candidates if evidence_id.lower() in str(p).lower()]
        if tagged:
            return sorted(tagged)[0]
        return sorted(candidates)[0]
    return None


def target_name(row: dict, source: Path) -> str:
    eid = sanitize(row.get("evidence_id", ""), "E")
    material = sanitize(row.get("material", ""), "材料")
    version = sanitize(row.get("version", "") or "V1.0", "V1.0")
    date = sanitize(row.get("date", "") or "未定稿", "未定稿")
    suffix = source.suffix.lower() or ".bin"
    return f"{eid}-{material}-{version}-{date}{suffix}"


def main() -> int:
    parser = argparse.ArgumentParser(description="按证据台账组装提交包")
    parser.add_argument("--evidence", type=Path, default=DEFAULT_EVIDENCE, help="证据台账 CSV")
    parser.add_argument("--source-dir", type=Path, required=True, help="材料源目录")
    parser.add_argument("--output", type=Path, required=True, help="输出目录")
    parser.add_argument("--include-status", default="通过", help="收录的状态，逗号分隔，默认“通过”")
    parser.add_argument("--strict", action="store_true", help="必交项缺失/未通过时失败")
    parser.add_argument("--dry-run", action="store_true", help="只打印计划，不复制")
    parser.add_argument("--force", action="store_true", help="输出目录非空时仍继续")
    args = parser.parse_args()

    if not args.evidence.exists():
        print(f"错误：证据台账不存在 {args.evidence}", file=sys.stderr)
        return 1
    if not args.source_dir.is_dir():
        print(f"错误：材料目录不存在 {args.source_dir}", file=sys.stderr)
        return 1
    if args.output.exists() and any(args.output.iterdir()) and not args.force:
        print(f"错误：输出目录非空 {args.output}；加 --force 覆盖同名文件", file=sys.stderr)
        return 1

    include = {s.strip() for s in args.include_status.split(",") if s.strip()}

    with args.evidence.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    errors: list[str] = []
    planned: list[dict] = []
    seen_ids: set[str] = set()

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
        file_name = (row.get("file_name") or "").strip()
        if required == "必交" and status != "通过":
            msg = f"{eid}：必交项状态为 {status or '空'}"
            if args.strict:
                errors.append(msg)
            else:
                print(f"警告：{msg}，跳过")
            continue
        if status not in include:
            continue
        if not file_name:
            errors.append(f"{eid}：file_name 为空")
            continue
        source = find_source(args.source_dir, file_name, eid)
        if not source:
            errors.append(f"{eid}：在 {args.source_dir} 中找不到 {file_name}")
            continue
        prefix = eid.split("-", 1)[0].upper()
        folder = FOLDER_BY_PREFIX.get(prefix) or FOLDER_BY_TRACK.get((row.get("track") or "").strip()) or "09-其他"
        rel = Path(folder) / target_name(row, source)
        planned.append({
            "row": row,
            "source": source,
            "rel": rel,
            "sha256": sha256(source),
            "size": source.stat().st_size,
        })

    if errors:
        print("发现错误：", file=sys.stderr)
        for e in errors:
            print(f"  ✗ {e}", file=sys.stderr)
        return 1

    print(f"计划收录 {len(planned)} 个文件 -> {args.output}")
    for item in planned:
        print(f"  {item['source'].name} -> {item['rel']}")

    if args.dry_run:
        print("dry-run：未复制文件。")
        return 0

    args.output.mkdir(parents=True, exist_ok=True)
    manifest_rows = []
    for item in planned:
        dest = args.output / item["rel"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item["source"], dest)
        row = item["row"]
        manifest_rows.append({
            "evidence_id": row.get("evidence_id", ""),
            "track": row.get("track", ""),
            "material": row.get("material", ""),
            "required": row.get("required", ""),
            "version": row.get("version", ""),
            "date": row.get("date", ""),
            "status": row.get("status", ""),
            "packet_path": str(item["rel"]),
            "source_file": str(item["source"]),
            "size_bytes": item["size"],
            "sha256": item["sha256"],
        })

    manifest = args.output / "manifest.csv"
    with manifest.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(manifest_rows[0].keys()) if manifest_rows else [
            "evidence_id", "track", "material", "required", "version", "date",
            "status", "packet_path", "source_file", "size_bytes", "sha256",
        ])
        writer.writeheader()
        writer.writerows(manifest_rows)

    toc = args.output / "00-封面与目录" / "材料总目录.md"
    toc.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# 提交材料总目录",
        "",
        f"- 证据台账：`{args.evidence.name}`",
        f"- 收录状态：{', '.join(sorted(include))}",
        f"- 文件数量：{len(manifest_rows)}",
        "",
        "| 编号 | 材料 | 版本 | 日期 | 路径 |",
        "|---|---|---|---|---|",
    ]
    for m in manifest_rows:
        lines.append(
            f"| {m['evidence_id']} | {m['material']} | {m['version']} | {m['date']} | `{m['packet_path']}` |"
        )
    lines += [
        "",
        "> 本目录由 `scripts/build_packet.py` 生成。提交前请人工核对盖章、签字、页码、测试账号。",
    ]
    toc.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"完成：{len(manifest_rows)} 个文件，manifest: {manifest}")
    print(f"目录：{toc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
