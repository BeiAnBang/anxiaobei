"""材料解析、单一事实核对和提交前文档审查。

支持：
- .txt/.md/.csv/.json/.html/.xml 等文本；
- .docx（标准库解析 OOXML）；
- .xlsx（标准库读取共享字符串和单元格）；
- .pdf（调用 pdftotext，需安装 poppler）；
- .doc（macOS 可用 textutil）。
扫描件、图片和压缩包需要先转成可读文本或人工核对。
"""

from __future__ import annotations

import html
import os
import re
import shutil
import subprocess
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from .constants import CLAIM_STATUS, EVIDENCE_CSV, REVIEW_DIR
from .util import (
    AnxiaobeiError,
    load_json,
    normalize,
    now_iso,
    parse_count,
    relative_posix,
    save_json,
    truncate,
)

TEXT_EXTENSIONS = {
    ".txt",
    ".md",
    ".markdown",
    ".csv",
    ".json",
    ".html",
    ".htm",
    ".xml",
    ".yaml",
    ".yml",
    ".log",
}
SKIP_DIRS = {".git", ".svn", "__pycache__", "review", "preflight", "packet", "node_modules"}

PLACEHOLDER_PATTERNS = [
    (r"\[(?:待填|填写|待补充|补填|公司名称|主体名称|产品名称|姓名|日期|金额|具体[^\]]*|说明[^\]]*|示例[^\]]*|XXX+)\]", "方括号占位符"),
    (r"【(?:待填|填写|待补充|补填)】", "方括号占位符"),
    (r"(?<![A-Za-z])(?:XXX+|TODO|TBD|FIXME)(?![A-Za-z])", "未完成标记"),
    (r"待补充|待填写|此处填写|请填写", "未完成文字"),
    (r"_{4,}", "下划线占位符"),
]
NON_FINAL_NAME = re.compile(r"最终版|最终稿|最新版|最新|修改后|副本|拷贝|copy|未命名|新建", re.I)
IMAGE_VIDEO_EXT = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff",
    ".mp4", ".mov", ".avi", ".mkv", ".webm", ".mp3", ".wav", ".m4a",
}
ARCHIVE_EXT = {".zip", ".rar", ".7z", ".tar", ".gz"}


@dataclass
class Document:
    path: Path
    relative: str
    method: str = ""
    text: str = ""
    error: str = ""
    size: int = 0
    pages: int | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    @property
    def parsed(self) -> bool:
        return bool(self.text.strip()) and not self.error


def _read_bytes(path: Path) -> bytes:
    return path.read_bytes()


def _decode_text(raw: bytes, path: Path) -> str:
    if b"\x00" in raw[:4096]:
        raise AnxiaobeiError(f"疑似二进制文件，无法按文本读取：{path.name}")
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "big5"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def parse_docx(path: Path) -> str:
    with zipfile.ZipFile(path) as zf:
        names = [
            n
            for n in zf.namelist()
            if n == "word/document.xml"
            or re.match(r"word/(header|footer|footnotes|endnotes)\d*\.xml$", n)
        ]
        if "word/document.xml" not in names:
            raise AnxiaobeiError(f"不是有效的 DOCX：{path.name}")
        parts = []
        for name in sorted(names):
            xml = zf.read(name).decode("utf-8", errors="replace")
            xml = re.sub(r"<w:tab[^>]*/>", "\t", xml)
            xml = re.sub(r"<w:br[^>]*/>", "\n", xml)
            xml = re.sub(r"</w:p>", "\n", xml)
            xml = re.sub(r"</w:tr>", "\n", xml)
            text = re.sub(r"<[^>]+>", "", xml)
            parts.append(html.unescape(text))
        return "\n".join(parts)


def parse_xlsx(path: Path) -> str:
    with zipfile.ZipFile(path) as zf:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            xml = zf.read("xl/sharedStrings.xml").decode("utf-8", errors="replace")
            for si in re.findall(r"<si[^>]*>(.*?)</si>", xml, flags=re.S):
                shared.append(html.unescape(re.sub(r"<[^>]+>", "", si)))
        lines: list[str] = []
        for name in sorted(n for n in zf.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n)):
            xml = zf.read(name).decode("utf-8", errors="replace")
            for row in re.findall(r"<row[^>]*>(.*?)</row>", xml, flags=re.S):
                cells: list[str] = []
                for cell in re.findall(r"<c[^>]*>(.*?)</c>", row, flags=re.S):
                    t = re.search(r'\bt="([^"]+)"', cell)
                    v = re.search(r"<v[^>]*>(.*?)</v>", cell, flags=re.S)
                    if t and t.group(1) == "s" and v:
                        try:
                            cells.append(shared[int(v.group(1))])
                        except (ValueError, IndexError):
                            cells.append(v.group(1))
                    elif v:
                        cells.append(html.unescape(v.group(1)))
                if cells:
                    lines.append("\t".join(cells))
        return "\n".join(lines)


def parse_pdf(path: Path) -> tuple[str, int | None]:
    exe = shutil.which("pdftotext")
    if not exe:
        raise AnxiaobeiError(
            "未安装 pdftotext，无法读取 PDF。macOS 可运行 brew install poppler，"
            "或把 PDF 导出为文本/DOCX 后再审查。"
        )
    try:
        proc = subprocess.run(
            [exe, "-layout", "-enc", "UTF-8", str(path), "-"],
            capture_output=True,
            timeout=90,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise AnxiaobeiError(f"PDF 解析超时：{path.name}") from exc
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", errors="replace").strip()
        raise AnxiaobeiError(f"PDF 解析失败：{path.name}：{detail[:200]}")
    text = proc.stdout.decode("utf-8", errors="replace")
    pages = None
    pdfinfo = shutil.which("pdfinfo")
    if pdfinfo:
        try:
            info = subprocess.run(
                [pdfinfo, str(path)], capture_output=True, timeout=30, check=False
            )
            match = re.search(r"Pages:\s+(\d+)", info.stdout.decode("utf-8", errors="replace"))
            if match:
                pages = int(match.group(1))
        except (subprocess.SubprocessError, ValueError):
            pages = None
    return text, pages


def parse_doc(path: Path) -> str:
    exe = shutil.which("textutil")
    if not exe:
        raise AnxiaobeiError("未安装 textutil，无法读取 .doc；请另存为 .docx 或 PDF。")
    proc = subprocess.run(
        [exe, "-convert", "txt", "-stdout", str(path)],
        capture_output=True,
        timeout=60,
        check=False,
    )
    if proc.returncode != 0:
        raise AnxiaobeiError(f"DOC 解析失败：{path.name}")
    return proc.stdout.decode("utf-8", errors="replace")


def parse_material(path: Path, base: Path) -> Document:
    doc = Document(path=path, relative=relative_posix(path, base), size=path.stat().st_size)
    suffix = path.suffix.lower()
    try:
        if doc.size == 0:
            doc.error = "空文件"
            return doc
        if suffix in {".html", ".htm", ".xml"}:
            raw = _decode_text(_read_bytes(path), path)
            doc.text = html.unescape(re.sub(r"<[^>]+>", " ", raw))
            doc.method = "markup-text"
        elif suffix in TEXT_EXTENSIONS:
            doc.text = _decode_text(_read_bytes(path), path)
            doc.method = "text"
        elif suffix == ".docx":
            doc.text = parse_docx(path)
            doc.method = "docx"
        elif suffix == ".xlsx":
            doc.text = parse_xlsx(path)
            doc.method = "xlsx"
        elif suffix == ".pdf":
            doc.text, doc.pages = parse_pdf(path)
            doc.method = "pdftotext"
        elif suffix == ".doc":
            doc.text = parse_doc(path)
            doc.method = "textutil"
        elif suffix in IMAGE_VIDEO_EXT:
            doc.error = "图片/音视频文件不能直接抽取文字，请转成 PDF/文本或人工核对"
            doc.method = "binary"
        elif suffix in ARCHIVE_EXT:
            doc.error = "压缩包需解压后审查，或提供材料总目录"
            doc.method = "archive"
        else:
            raw = _read_bytes(path)
            doc.text = _decode_text(raw, path)
            doc.method = "fallback-text"
        if not doc.text.strip():
            doc.error = "未抽取到可读文字（可能是扫描件或空文档）"
    except (AnxiaobeiError, OSError, zipfile.BadZipFile, UnicodeError) as exc:
        doc.error = str(exc)
    return doc


def iter_materials(root: Path) -> list[Path]:
    if not root.exists():
        raise AnxiaobeiError(f"材料目录不存在：{root}")
    if root.is_file():
        return [root]
    files = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel_parts = path.relative_to(root).parts
        if any(part in SKIP_DIRS or part.startswith(".") for part in rel_parts):
            continue
        files.append(path)
    return files


def _line_of(text: str, index: int) -> tuple[int, str]:
    line = text.count("\n", 0, index) + 1
    start = text.rfind("\n", 0, index) + 1
    end = text.find("\n", index)
    if end == -1:
        end = len(text)
    return line, text[start:end]


def _issue(
    severity: str,
    code: str,
    message: str,
    *,
    file: str = "",
    line: int | None = None,
    suggestion: str = "",
    excerpt: str = "",
    fact: str = "",
) -> dict[str, Any]:
    return {
        "severity": severity,
        "code": code,
        "file": file,
        "line": line,
        "message": message,
        "suggestion": suggestion,
        "excerpt": truncate(excerpt, 160),
        "fact": fact,
    }


def _placeholder_issues(doc: Document) -> list[dict[str, Any]]:
    issues = []
    seen = set()
    for line_no, line in enumerate(doc.text.splitlines(), start=1):
        for pattern, label in PLACEHOLDER_PATTERNS:
            for match in re.finditer(pattern, line):
                key = (line_no, match.group(0))
                if key in seen:
                    continue
                seen.add(key)
                issues.append(
                    _issue(
                        "blocker",
                        "doc.placeholder",
                        f"发现{label}：{match.group(0)!r}",
                        file=doc.relative,
                        line=line_no,
                        suggestion="定稿前替换为真实内容；如为示例文档，请勿直接提交。",
                        excerpt=line,
                    )
                )
    return issues


def _filename_issues(doc: Document) -> list[dict[str, Any]]:
    issues = []
    if NON_FINAL_NAME.search(doc.path.stem):
        issues.append(
            _issue(
                "warning",
                "file.nonfinal",
                "文件名含“最终版/最新版/副本/修改后”等字样",
                file=doc.relative,
                suggestion="用“材料名称-V版本-日期”命名，避免版本歧义。",
            )
        )
    if len(doc.path.name) > 100:
        issues.append(
            _issue(
                "warning",
                "file.longname",
                "文件名过长，部分系统可能截断",
                file=doc.relative,
                suggestion="压缩到 80 字符以内，保留材料编号和版本。",
            )
        )
    return issues


def _fact_labels(fact: dict[str, Any]) -> list[str]:
    labels = [str(x) for x in fact.get("labels", []) if str(x).strip()]
    if fact.get("label"):
        labels.append(str(fact["label"]))
    return sorted(set(labels), key=len, reverse=True)


def _after_label(line: str, end: int) -> str:
    tail = line[end:]
    tail = re.sub(r"^[\s:：\-—]+", "", tail)
    tail = re.sub(r"^\|\s*", "", tail)
    return tail


def _clean_candidate(value: str) -> str:
    value = value.strip()
    value = re.split(r"[（(]", value, maxsplit=1)[0].strip()
    value = re.split(r"[，,。；;|]", value, maxsplit=1)[0].strip()
    value = re.sub(r"\s*(以下简称.*)$", "", value)
    return value.strip(" \t:：-—")


def _extract_candidate(fact: dict[str, Any], tail: str) -> str:
    kind = fact.get("type", "text")
    if kind == "id":
        match = re.search(r"[0-9A-HJ-NPQRTUWXY]{18}", tail)
        return match.group(0) if match else ""
    if kind == "icp":
        match = re.search(
            r"[\u4e00-\u9fff]{1,10}ICP[备证]?\d{4,}\d*号?(?:-\d+[A-Za-z]?)?",
            tail,
            re.I,
        )
        if match:
            return match.group(0)
        return _clean_candidate(tail)
    if kind == "filing":
        match = re.search(r"网信备[0-9A-Za-z\-]{6,}", tail)
        if match:
            return match.group(0)
        match = re.search(r"[A-Za-z0-9\-]{8,}", tail)
        return match.group(0) if match else ""
    if kind == "domain":
        match = re.search(r"(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}", tail)
        return match.group(0) if match else ""
    if kind == "count":
        match = re.search(r"\d+(?:[.,]\d+)?\s*(?:万|亿)?", tail)
        return match.group(0) if match else ""
    if kind == "date":
        match = re.search(r"\d{4}[-/年.]\d{1,2}[-/月.]\d{1,2}日?", tail)
        return match.group(0) if match else ""
    return _clean_candidate(tail)


def _values_match(fact: dict[str, Any], candidate: str) -> bool:
    kind = fact.get("type", "text")
    expected = str(fact.get("value", ""))
    if kind == "count":
        a, b = parse_count(expected), parse_count(candidate)
        return a is not None and b is not None and a == b
    left, right = normalize(expected, kind), normalize(candidate, kind)
    if not left or not right:
        return False
    if kind == "text":
        return left == right
    return left == right


def _fact_matches(doc: Document, fact: dict[str, Any]) -> tuple[bool, list[dict[str, Any]]]:
    """返回 (是否在文中出现主表值, 不一致位置列表)。"""
    value = str(fact.get("value", "")).strip()
    if not value:
        return False, []
    expected = normalize(value, fact.get("type", "text"))
    text_norm = normalize(doc.text, "text")
    found = bool(expected and expected in text_norm)
    if not found and fact.get("type") in {"domain", "icp", "filing", "id"}:
        found = normalize(doc.text, "text").upper().find(expected.upper()) >= 0
    mismatches: list[dict[str, Any]] = []
    labels = _fact_labels(fact)
    for line_no, line in enumerate(doc.text.splitlines(), start=1):
        for label in labels:
            start = 0
            while True:
                index = line.find(label, start)
                if index < 0:
                    break
                start = index + len(label)
                raw_tail = line[start:]
                if not raw_tail or not (raw_tail[0].isspace() or raw_tail[0] in "：: -—|"):
                    continue
                tail = _after_label(line, start)
                candidate = _extract_candidate(fact, tail)
                if not candidate:
                    continue
                if _values_match(fact, candidate):
                    found = True
                    continue
                # 避免把“备案号：见附件”这类说明当成不一致
                if candidate in {"见附件", "见证书", "详见附件", "不适用", "待确认", "无"}:
                    continue
                mismatches.append(
                    {
                        "line": line_no,
                        "label": label,
                        "found": candidate,
                        "expected": value,
                        "excerpt": line,
                    }
                )
    # 去重（同一行同一发现值只报一次）
    unique: dict[tuple[int, str], dict[str, Any]] = {}
    for mismatch in mismatches:
        unique[(mismatch["line"], mismatch["found"])] = mismatch
    return found, list(unique.values())


def _evidence_ref_issues(doc: Document, evidence_rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    evidence = {r.get("evidence_id", "").strip(): r for r in evidence_rows}
    issues = []
    for line_no, line in enumerate(doc.text.splitlines(), start=1):
        for match in re.finditer(r"\b([ACGRLPS]-\d{2,4})\b", line):
            eid = match.group(1)
            if eid not in evidence:
                issues.append(
                    _issue(
                        "warning",
                        "evidence.ref.unknown",
                        f"文中引用证据 {eid}，但证据台账中不存在",
                        file=doc.relative,
                        line=line_no,
                        suggestion="补充证据台账行，或删除该引用。",
                        excerpt=line,
                    )
                )
            elif (evidence[eid].get("status") or "").strip() != "通过":
                issues.append(
                    _issue(
                        "warning",
                        "evidence.ref.pending",
                        f"文中引用证据 {eid}，但该证据尚未通过",
                        file=doc.relative,
                        line=line_no,
                        suggestion="证据通过后再在报告中引用，或标注为待补。",
                        excerpt=line,
                    )
                )
    return issues


def _read_evidence_rows(store: Any) -> list[dict[str, str]]:
    path = store.base / EVIDENCE_CSV
    if not path.exists():
        return []
    import csv

    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def review_materials(store: Any, materials_dir: Path) -> dict[str, Any]:
    if materials_dir.resolve() == store.base.resolve():
        raise AnxiaobeiError("材料目录不能是案件根目录；请把材料放在 materials/ 子目录后再审查")
    files = iter_materials(materials_dir)
    documents = [parse_material(path, materials_dir) for path in files]
    evidence_rows = _read_evidence_rows(store)
    issues: list[dict[str, Any]] = []

    for doc in documents:
        if doc.error:
            severity = "blocker" if doc.size == 0 else "warning"
            issues.append(
                _issue(
                    severity,
                    "doc.unreadable",
                    doc.error,
                    file=doc.relative,
                    suggestion="转成可读 DOCX/文本，或人工核对后在预检中说明。",
                )
            )
        issues.extend(_filename_issues(doc))
        if doc.parsed:
            issues.extend(_placeholder_issues(doc))
            issues.extend(_evidence_ref_issues(doc, evidence_rows))

    fact_results = []
    for fact in store.facts():
        value = str(fact.get("value", "")).strip()
        if not value:
            continue
        found_in = []
        mismatches = []
        for doc in documents:
            if not doc.parsed:
                continue
            found, doc_mismatches = _fact_matches(doc, fact)
            if found:
                found_in.append(doc.relative)
            for mismatch in doc_mismatches:
                mismatches.append({**mismatch, "file": doc.relative})
                issues.append(
                    _issue(
                        "blocker",
                        "fact.mismatch",
                        f"{fact.get('label', fact.get('key'))}与主表不一致：主表“{mismatch['expected']}”，材料“{mismatch['found']}”",
                        file=doc.relative,
                        line=mismatch["line"],
                        suggestion="以营业执照/备案系统等权威来源为准，统一修改材料；不要逐份改数。",
                        excerpt=mismatch["excerpt"],
                        fact=fact.get("key", ""),
                    )
                )
        if not found_in and documents and not mismatches:
            issues.append(
                _issue(
                    "warning",
                    "fact.not_referenced",
                    f"主表事实“{fact.get('label', fact.get('key'))}”未在任何可读材料中出现",
                    suggestion="确认材料是否应包含该事实；如应包含，补充到备案表/报告/协议中。",
                    fact=fact.get("key", ""),
                )
            )
        fact_results.append(
            {
                "key": fact.get("key", ""),
                "label": fact.get("label", ""),
                "value": value,
                "found_in": found_in,
                "mismatches": mismatches,
                "status": "mismatch" if mismatches else ("found" if found_in else "not_found"),
            }
        )

    # 同一文件同一问题只保留一条
    deduped = []
    seen = set()
    for issue in issues:
        key = (issue["severity"], issue["code"], issue["file"], issue.get("line"), issue["message"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(issue)
    deduped.sort(key=lambda i: ({"blocker": 0, "warning": 1, "info": 2}.get(i["severity"], 9), i["file"], i.get("line") or 0))
    blockers = sum(1 for i in deduped if i["severity"] == "blocker")
    warnings = sum(1 for i in deduped if i["severity"] == "warning")
    return {
        "generated_at": now_iso(),
        "case_id": store.data.get("case_id", ""),
        "materials_dir": str(materials_dir),
        "files": [
            {
                "path": doc.relative,
                "method": doc.method,
                "size": doc.size,
                "pages": doc.pages,
                "chars": len(doc.text),
                "status": "parsed" if doc.parsed else "unreadable",
                "error": doc.error,
            }
            for doc in documents
        ],
        "facts": fact_results,
        "issues": deduped,
        "summary": {
            "files": len(documents),
            "parsed": sum(1 for doc in documents if doc.parsed),
            "blockers": blockers,
            "warnings": warnings,
        },
    }


def render_review(result: dict[str, Any]) -> str:
    s = result["summary"]
    lines = [
        "# 材料审查报告",
        "",
        f"- 案件：{result.get('case_id', '')}",
        f"- 生成时间：{result.get('generated_at', '')}",
        f"- 材料目录：`{result.get('materials_dir', '')}`",
        f"- 文件：{s['files']} 个；可读：{s['parsed']} 个",
        f"- **阻断：{s['blockers']}；警告：{s['warnings']}**",
        "",
        "## 一、结论",
        "",
    ]
    if s["blockers"]:
        lines.append("**存在阻断项，不能直接提交。** 先处理下面的阻断项，再重新审查。")
    elif s["warnings"]:
        lines.append("**没有阻断项，但有警告项。** 建议逐条确认后再进入提交预检。")
    else:
        lines.append("**未发现阻断或警告。** 仍建议人工核对签章、扫描件清晰度和线上功能。")

    lines.extend(["", "## 二、问题清单", ""])
    if not result["issues"]:
        lines.append("未发现问题。")
    else:
        lines.extend(["| 级别 | 文件 | 行 | 规则 | 问题 | 建议 |", "|---|---|---|---|---|---|"])
        for issue in result["issues"]:
            lines.append(
                f"| {issue['severity']} | {issue['file']} | {issue.get('line') or '—'} | `{issue['code']}` | {issue['message']} | {issue.get('suggestion', '')} |"
            )

    lines.extend(["", "## 三、单一事实核对", ""])
    if not result["facts"]:
        lines.append("主表没有已填写的事实。先运行 `fact set` 补齐主体、产品、模型等核心字段。")
    else:
        lines.extend(["| 事实 | 主表值 | 出现文件 | 状态 |", "|---|---|---|---|"])
        for fact in result["facts"]:
            status = {"found": "一致", "mismatch": "**不一致**", "not_found": "未引用"}.get(fact["status"], fact["status"])
            files = "、".join(fact["found_in"][:3]) or "—"
            lines.append(f"| {fact['label']} | {fact['value']} | {files} | {status} |")

    lines.extend(["", "## 四、文件清单", ""])
    if not result["files"]:
        lines.append("材料目录为空。")
    else:
        lines.extend(["| 文件 | 解析方式 | 大小 | 字数/页数 | 状态 |", "|---|---|---|---|---|"])
        for f in result["files"]:
            detail = f"{f['chars']} 字" if f["chars"] else (f"{f['pages']} 页" if f["pages"] else "—")
            lines.append(
                f"| {f['path']} | {f['method'] or '—'} | {f['size']} | {detail} | {f['status']} |"
            )

    lines.extend(
        [
            "",
            "## 五、审查边界",
            "",
            "- 本审查只做文本抽取、占位符、事实一致性、证据引用和文件可读性检查。",
            "- 不验证公章真伪、签字笔迹、扫描件清晰度，也不判断法律定性。",
            "- PDF 文本层缺失的扫描件会提示不可读；需要 OCR 或人工核对。",
            "",
        ]
    )
    return "\n".join(lines)


def write_review(store: Any, result: dict[str, Any]) -> Path:
    out = store.base / REVIEW_DIR
    out.mkdir(parents=True, exist_ok=True)
    save_json(out / "latest.json", result)
    path = out / "latest.md"
    path.write_text(render_review(result), encoding="utf-8")
    return path
