"""通用工具：文件、CSV、JSON、值解析和归一化。"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import tempfile
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable


class AnxiaobeiError(Exception):
    """可预期的用户错误。"""


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise AnxiaobeiError(f"文件不存在：{path}")
    try:
        with path.open(encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as exc:
        raise AnxiaobeiError(f"JSON 解析失败：{path}：{exc}") from exc
    if not isinstance(data, dict):
        raise AnxiaobeiError(f"JSON 顶层必须是对象：{path}")
    return data


def save_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=False) + "\n"
    atomic_write(path, body)


def atomic_write(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(body)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    if not path.exists():
        raise AnxiaobeiError(f"文件不存在：{path}")
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        headers = list(reader.fieldnames or [])
        rows = [dict(row) for row in reader]
    return headers, rows


def write_csv(path: Path, headers: list[str], rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=headers, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in headers})


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def parse_scalar(raw: str, current: Any | None = None) -> Any:
    """把 CLI 字符串转成 bool/int/list/字符串。

    当前值是列表时，逗号分隔的输入会转成列表；当前值是 bool 时，
    接受 yes/no/true/false/是/否。
    """
    text = raw.strip()
    if isinstance(current, list):
        return [part.strip() for part in re.split(r"[,，;；]", text) if part.strip()]
    if isinstance(current, bool):
        lowered = text.lower()
        if lowered in {"true", "yes", "y", "1", "是"}:
            return True
        if lowered in {"false", "no", "n", "0", "否"}:
            return False
        raise AnxiaobeiError(f"无法解析布尔值：{raw!r}")
    if isinstance(current, int) and not isinstance(current, bool):
        try:
            return int(text.replace(",", ""))
        except ValueError as exc:
            raise AnxiaobeiError(f"无法解析整数：{raw!r}") from exc
    if text.lower() in {"true", "false"}:
        return text.lower() == "true"
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    return text


def split_ids(raw: str) -> list[str]:
    return [part.strip() for part in re.split(r"[,，;；\s]+", raw) if part.strip()]


def normalize(text: str, kind: str = "text") -> str:
    """归一化比较值。

    只做展示层比较，不改变案件中的原始值。
    """
    value = unicodedata.normalize("NFKC", str(text or "")).strip()
    value = value.replace("\u3000", " ")
    value = re.sub(r"\s+", " ", value)
    if kind == "domain":
        value = value.lower().strip()
        value = re.sub(r"^https?://", "", value)
        value = value.split("/", 1)[0].strip("。.,，;；")
        value = re.sub(r"^www\.", "", value)
    elif kind == "icp":
        value = re.sub(r"\s+", "", value).upper()
        value = value.replace("－", "-").rstrip("号")
    elif kind == "filing":
        value = re.sub(r"\s+", "", value)
        value = value.replace("：", ":").rstrip("号")
    elif kind == "id":
        value = re.sub(r"\s+", "", value).upper()
    elif kind == "count":
        value = re.sub(r"[,，\s]", "", value)
    return value


def parse_count(value: str) -> int | None:
    """解析“42 万”“1,200”“2.5万”等计数。"""
    text = normalize(value).replace(" ", "")
    match = re.search(r"(\d+(?:\.\d+)?)\s*(万|亿)?", text)
    if not match:
        return None
    number = float(match.group(1))
    unit = match.group(2)
    if unit == "万":
        number *= 10_000
    elif unit == "亿":
        number *= 100_000_000
    return int(number)


def get_path(data: dict[str, Any], dotted: str) -> Any:
    current: Any = data
    for part in dotted.split("."):
        if not isinstance(current, dict) or part not in current:
            raise AnxiaobeiError(f"字段不存在：{dotted}")
        current = current[part]
    return current


def set_path(data: dict[str, Any], dotted: str, value: Any) -> None:
    parts = dotted.split(".")
    current: Any = data
    for part in parts[:-1]:
        child = current.get(part)
        if child is None:
            child = {}
            current[part] = child
        if not isinstance(child, dict):
            raise AnxiaobeiError(f"字段不是对象，不能写入子字段：{part}")
        current = child
    current[parts[-1]] = value


def ensure_list(value: Any) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    return [part.strip() for part in re.split(r"[,，;；]", str(value)) if part.strip()]


def slugify(value: str) -> str:
    text = unicodedata.normalize("NFKC", value).strip().lower()
    text = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "-", text)
    text = text.strip("-")
    return text[:48] or "case"


def unique_id(prefix: str, existing: Iterable[str]) -> str:
    used = set(existing)
    n = 1
    while True:
        candidate = f"{prefix}-{n:03d}"
        if candidate not in used:
            return candidate
        n += 1


def relative_posix(path: Path, base: Path) -> str:
    try:
        return path.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def marker_count(text: str, marker: str) -> int:
    return len(re.findall(marker, text))


def truncate(text: str, limit: int = 120) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"
