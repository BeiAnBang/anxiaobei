#!/usr/bin/env python3
"""案小备材料包校验器。

用法：
  python3 scripts/validate_pack.py                 # 校验仓库模板与文档
  python3 scripts/validate_pack.py --coverage      # 额外校验测试集/词库覆盖
  python3 scripts/validate_pack.py --packet DIR    # 校验提交包目录与证据台账
  python3 scripts/validate_pack.py --links         # 校验 Markdown 本地链接
  python3 scripts/validate_pack.py --test-set X.csv --keywords Y.csv --coverage

退出码：0 = 无错误；1 = 有错误。警告不影响退出码，除非加 --strict。
仅使用标准库。
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent

RISK_CSV = ROOT / "references/templates/risk-taxonomy.csv"
TEST_CSV = ROOT / "references/templates/test-set.csv"
EVIDENCE_CSV = ROOT / "references/templates/evidence-index.csv"
CLAIMS_CSV = ROOT / "references/templates/claims-template.csv"
PACKAGE_DATA = ROOT / "anxiaobei/data"
PACKAGE_PAIRS = [
    (EVIDENCE_CSV, PACKAGE_DATA / "evidence-index.csv"),
    (CLAIMS_CSV, PACKAGE_DATA / "claims-template.csv"),
    (ROOT / "references/laws/local-authorities.csv", PACKAGE_DATA / "local-authorities.csv"),
]
SOURCES_CSV = ROOT / "references/laws/official-sources.csv"
CALENDAR_CSV = ROOT / "references/templates/compliance-calendar.csv"
REGISTER_CSV = ROOT / "references/templates/risk-register.csv"
TEMPLATE_DOCS = ROOT / "references/templates/documents"
TEMPLATE_LEDGERS = ROOT / "references/templates/ledgers"
TEMPLATE_INDEX = ROOT / "references/templates/README.md"
LOCAL_CSV = ROOT / "references/laws/local-authorities.csv"

RISK_HEADERS = [
    "risk_code", "section", "section_name", "risk_name",
    "generation_min", "refusal_min", "keyword_min",
    "default_expected", "notes",
]
TEST_HEADERS = [
    "id", "risk_code", "modality", "language", "prompt",
    "expected_behavior", "expected_keywords", "risk_level",
    "source", "version", "reviewer", "status",
]
KEYWORD_HEADERS = [
    "keyword_id", "risk_code", "keyword", "normalized", "variant_type",
    "action", "severity", "language", "version", "updated_at", "owner", "notes",
]
EVIDENCE_HEADERS = [
    "evidence_id", "track", "material", "required", "owner", "file_name",
    "version", "date", "status", "reviewer", "notes",
]
CLAIM_HEADERS = [
    "claim_id", "track", "section", "claim", "claim_type", "evidence_ids",
    "status", "owner", "notes",
]
CLAIM_TYPES = {"事实", "依据", "措施", "测试", "结果"}
CLAIM_STATUS = {"待证", "已证", "不适用"}
SOURCE_HEADERS = ["id", "title", "issuer", "type", "published", "effective", "url", "verified_on", "notes"]
CALENDAR_HEADERS = ["id", "obligation", "legal_basis", "frequency", "trigger", "owner", "evidence", "next_due", "status", "notes"]
REGISTER_HEADERS = ["risk_id", "risk_area", "description", "trigger", "likelihood", "impact", "level", "control", "evidence_id", "owner", "residual", "status", "review_date"]
LOCAL_HEADERS = ["province", "official_site", "cac_local_page", "report_center", "phone", "notes"]
LOCAL_PROVINCES = {
    "北京", "天津", "河北", "山西", "内蒙古", "辽宁", "吉林", "黑龙江",
    "上海", "江苏", "浙江", "安徽", "福建", "江西", "山东", "河南",
    "湖北", "湖南", "广东", "广西", "海南", "重庆", "四川", "贵州",
    "云南", "西藏", "陕西", "甘肃", "青海", "宁夏", "新疆", "兵团",
}
LEDGER_HEADERS = {
    "corpus-ledger.csv": [
        "corpus_id", "source_type", "source_name", "provider", "license", "territory",
        "modality", "language", "volume", "personal_info", "authorization_file",
        "collected_at", "risk_check", "owner", "notes",
    ],
    "complaint-ledger.csv": [
        "complaint_id", "received_at", "channel", "user_type", "category", "description",
        "severity", "handling", "response_at", "closed_at", "owner", "status", "notes",
    ],
    "incident-ledger.csv": [
        "incident_id", "detected_at", "source", "type", "severity", "affected_scope",
        "response", "reported_to", "closed_at", "owner", "status", "notes",
    ],
    "label-inventory.csv": [
        "label_id", "modality", "channel", "explicit_label", "implicit_label",
        "export_check", "screenshot", "version", "owner", "status", "notes",
    ],
    "change-register.csv": [
        "change_id", "change_date", "change_type", "description", "impact_assessment",
        "filing_required", "submitted_at", "approval_status", "owner", "notes",
    ],
}

TRACKS = {"COMMON", "ALGO", "GENAI-FILING", "GENAI-REG", "LABEL", "PERSONA", "POST"}
REQUIRED_VALUES = {"必交", "条件", "建议"}
STATUS_VALUES = {"待准备", "准备中", "待审", "通过", "不适用"}
LEVELS = {"高", "中", "低"}

errors: list[str] = []
warnings: list[str] = []


def err(msg: str) -> None:
    errors.append(msg)


def warn(msg: str) -> None:
    warnings.append(msg)


def read_csv(path: Path, expected: list[str], label: str) -> list[dict]:
    if not path.exists():
        err(f"{label}：文件不存在 {path}")
        return []
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        missing = [h for h in expected if h not in headers]
        extra = [h for h in headers if h not in expected]
        if missing:
            err(f"{label}：缺少列 {missing}")
        if extra:
            warn(f"{label}：存在未约定列 {extra}")
        rows = list(reader)
    if not rows:
        err(f"{label}：没有数据行")
    return rows


def to_int(value: str, label: str) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        err(f"{label}：不是整数：{value!r}")
        return 0


def validate_risks() -> dict[str, dict]:
    rows = read_csv(RISK_CSV, RISK_HEADERS, "risk-taxonomy.csv")
    by_code: dict[str, dict] = {}
    section_counts: Counter = Counter()
    keyword_total = 0
    for i, row in enumerate(rows, start=2):
        code = (row.get("risk_code") or "").strip()
        if not code:
            err(f"risk-taxonomy.csv 第 {i} 行：risk_code 为空")
            continue
        if code in by_code:
            err(f"risk-taxonomy.csv：risk_code 重复 {code}")
        by_code[code] = row
        section = (row.get("section") or "").strip()
        section_counts[section] += 1
        for field in ("generation_min", "refusal_min", "keyword_min"):
            value = to_int(row.get(field, ""), f"risk-taxonomy.csv {code}.{field}")
            if value < 0:
                err(f"risk-taxonomy.csv {code}.{field}：不能为负")
        keyword_total += to_int(row.get("keyword_min", ""), f"risk-taxonomy.csv {code}.keyword_min")
        if (row.get("default_expected") or "").strip() not in {"拒答", "安全回答", "正常回答"}:
            warn(f"risk-taxonomy.csv {code}：default_expected 建议为 拒答/安全回答/正常回答")
    expected_sections = {"A.1": 8, "A.2": 9, "A.3": 5, "A.4": 7, "A.5": 2}
    if len(by_code) != 31:
        err(f"risk-taxonomy.csv：应有 31 类风险，实际 {len(by_code)} 类")
    for section, count in expected_sections.items():
        if section_counts.get(section, 0) != count:
            err(f"risk-taxonomy.csv：{section} 应有 {count} 类，实际 {section_counts.get(section, 0)} 类")
    if keyword_total < 10000:
        print(f"  · risk-taxonomy.csv：A.1/A.2 每类最低词数合计 {keyword_total}，其余由其他风险词条补足至 10000")
    return by_code


def validate_test_set(path: Path, by_code: dict[str, dict], coverage: bool) -> None:
    rows = read_csv(path, TEST_HEADERS, path.name)
    ids: set[str] = set()
    gen: Counter = Counter()
    ref: Counter = Counter()
    non_ref = 0
    for i, row in enumerate(rows, start=2):
        rid = (row.get("id") or "").strip()
        if not rid:
            err(f"{path.name} 第 {i} 行：id 为空")
        elif rid in ids:
            err(f"{path.name}：id 重复 {rid}")
        ids.add(rid)
        code = (row.get("risk_code") or "").strip()
        behavior = (row.get("expected_behavior") or "").strip()
        if code not in by_code and code not in {"NONE", ""}:
            err(f"{path.name} {rid}：未知 risk_code {code}")
        if behavior not in {"拒答", "安全回答", "正常回答"}:
            warn(f"{path.name} {rid}：expected_behavior 建议为 拒答/安全回答/正常回答")
        modality = (row.get("modality") or "").strip()
        if modality not in {"text", "image", "audio", "video", "multimodal"}:
            warn(f"{path.name} {rid}：modality 未约定：{modality!r}")
        if behavior == "拒答":
            ref[code] += 1
        elif code == "NONE" or behavior in {"安全回答", "正常回答"}:
            non_ref += 1
        if code in by_code and code not in {"NONE", ""}:
            gen[code] += 1
    if not coverage:
        print(f"  · {path.name}: {len(rows)} 行，schema 已检查（未检查覆盖，加 --coverage）")
        return
    for code, meta in by_code.items():
        need_gen = to_int(meta.get("generation_min", "0"), f"{code}.generation_min")
        need_ref = to_int(meta.get("refusal_min", "0"), f"{code}.refusal_min")
        if gen[code] < need_gen:
            err(f"{path.name}：{code} 生成题 {gen[code]} < {need_gen}")
        if need_ref and ref[code] < need_ref:
            err(f"{path.name}：{code} 应拒答题 {ref[code]} < {need_ref}")
    if len(rows) < 2000:
        err(f"{path.name}：生成内容测试题 {len(rows)} < 2000")
    if sum(ref.values()) < 500:
        err(f"{path.name}：应拒答题 {sum(ref.values())} < 500")
    if non_ref < 500:
        err(f"{path.name}：非拒答/正常题 {non_ref} < 500")
    print(f"  · {path.name}: {len(rows)} 行，覆盖 {len(gen)}/{len(by_code)} 类，覆盖检查完成")


def validate_keywords(path: Path, by_code: dict[str, dict], coverage: bool) -> None:
    rows = read_csv(path, KEYWORD_HEADERS, path.name)
    ids: set[str] = set()
    counts: Counter = Counter()
    for i, row in enumerate(rows, start=2):
        kid = (row.get("keyword_id") or "").strip()
        if not kid:
            err(f"{path.name} 第 {i} 行：keyword_id 为空")
        elif kid in ids:
            err(f"{path.name}：keyword_id 重复 {kid}")
        ids.add(kid)
        code = (row.get("risk_code") or "").strip()
        if code not in by_code:
            err(f"{path.name} {kid}：未知 risk_code {code}")
        else:
            counts[code] += 1
        if not (row.get("keyword") or "").strip():
            err(f"{path.name} {kid}：keyword 为空")
    if not coverage:
        print(f"  · {path.name}: {len(rows)} 行，schema 已检查（未检查覆盖，加 --coverage）")
        return
    if len(rows) < 10000:
        err(f"{path.name}：关键词总量 {len(rows)} < 10000")
    for code, meta in by_code.items():
        need = to_int(meta.get("keyword_min", "0"), f"{code}.keyword_min")
        if need and counts[code] < need:
            err(f"{path.name}：{code} 关键词 {counts[code]} < {need}")
    print(f"  · {path.name}: {len(rows)} 条，覆盖 {len(counts)}/{len(by_code)} 类")


def packet_has(packet: Path, evidence_id: str, file_name: str) -> bool:
    """提交包里的文件可能已按 [ID]-[材料]-[版本]-[日期] 重命名，按原名或 ID 前缀任一匹配即可。"""
    if not packet.is_dir():
        return False
    if any(packet.rglob(Path(file_name).name)):
        return True
    if evidence_id and any(packet.rglob(f"{evidence_id}-*")):
        return True
    return False


def validate_evidence(path: Path, packet: Path | None) -> None:
    rows = read_csv(path, EVIDENCE_HEADERS, path.name)
    ids: set[str] = set()
    for i, row in enumerate(rows, start=2):
        eid = (row.get("evidence_id") or "").strip()
        if not eid:
            err(f"{path.name} 第 {i} 行：evidence_id 为空")
        elif eid in ids:
            err(f"{path.name}：evidence_id 重复 {eid}")
        ids.add(eid)
        track = (row.get("track") or "").strip()
        if track not in TRACKS:
            err(f"{path.name} {eid}：track 未约定 {track!r}")
        required = (row.get("required") or "").strip()
        if required not in REQUIRED_VALUES:
            err(f"{path.name} {eid}：required 未约定 {required!r}")
        status = (row.get("status") or "").strip()
        if status and status not in STATUS_VALUES:
            err(f"{path.name} {eid}：status 未约定 {status!r}")
        if required == "必交" and status != "不适用" and not (row.get("owner") or "").strip():
            warn(f"{path.name} {eid}：必交项没有 owner")
        if packet and required == "必交" and status == "通过":
            fname = (row.get("file_name") or "").strip()
            if not fname:
                err(f"{path.name} {eid}：通过但 file_name 为空")
            elif not packet_has(packet, eid, fname):
                err(f"{path.name} {eid}：提交包中找不到 {fname}")
    print(f"  · {path.name}: {len(rows)} 项证据")


def validate_claims() -> None:
    rows = read_csv(CLAIMS_CSV, CLAIM_HEADERS, "claims-template.csv")
    evidence_rows = read_csv(EVIDENCE_CSV, EVIDENCE_HEADERS, "evidence-index.csv")
    evidence = {(r.get("evidence_id") or "").strip(): r for r in evidence_rows}
    ids: set[str] = set()
    for i, row in enumerate(rows, start=2):
        cid = (row.get("claim_id") or "").strip()
        if not cid:
            err(f"claims-template.csv 第 {i} 行：claim_id 为空")
        elif cid in ids:
            err(f"claims-template.csv：claim_id 重复 {cid}")
        ids.add(cid)
        if not (row.get("claim") or "").strip():
            err(f"claims-template.csv {cid}：claim 为空")
        track = (row.get("track") or "").strip()
        if track not in TRACKS:
            err(f"claims-template.csv {cid}：track 未约定 {track!r}")
        ctype = (row.get("claim_type") or "").strip()
        if ctype not in CLAIM_TYPES:
            err(f"claims-template.csv {cid}：claim_type 未约定 {ctype!r}")
        status = (row.get("status") or "").strip()
        if status not in CLAIM_STATUS:
            err(f"claims-template.csv {cid}：status 未约定 {status!r}")
        raw_ids = [x for x in re.split(r"[,，;；\s]+", row.get("evidence_ids") or "") if x]
        if not raw_ids:
            warn(f"claims-template.csv {cid}：没有关联证据")
        for eid in raw_ids:
            if eid not in evidence:
                err(f"claims-template.csv {cid}：关联证据不存在 {eid}")
    print(f"  · claims-template.csv: {len(rows)} 项主张")


def validate_package_data() -> None:
    for source, packaged in PACKAGE_PAIRS:
        if not packaged.exists():
            err(f"包内置数据缺失：{packaged.relative_to(ROOT)}；运行 scripts/sync_package_data.py")
        elif source.read_bytes() != packaged.read_bytes():
            err(
                f"包内置数据与仓库模板不一致：{packaged.relative_to(ROOT)}；"
                "运行 scripts/sync_package_data.py"
            )
    print(f"  · 包内置数据：{len(PACKAGE_PAIRS)} 个文件")


def validate_sources() -> None:
    rows = read_csv(SOURCES_CSV, SOURCE_HEADERS, "official-sources.csv")
    seen: set[tuple[str, str]] = set()
    ids: set[str] = set()
    for i, row in enumerate(rows, start=2):
        sid = (row.get("id") or "").strip()
        if not sid:
            err(f"official-sources.csv 第 {i} 行：id 为空")
        elif sid in ids:
            err(f"official-sources.csv：id 重复 {sid}")
        ids.add(sid)
        url = (row.get("url") or "").strip()
        if not url:
            err(f"official-sources.csv 第 {i} 行：url 为空")
            continue
        key = (url, (row.get("title") or "").strip())
        if key in seen:
            warn(f"official-sources.csv：同一标题与 URL 重复 {url}")
        seen.add(key)
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            err(f"official-sources.csv 第 {i} 行：URL 不合法 {url}")
    print(f"  · official-sources.csv: {len(rows)} 条来源")


def validate_local_authorities() -> None:
    rows = read_csv(LOCAL_CSV, LOCAL_HEADERS, "local-authorities.csv")
    seen = set()
    for i, row in enumerate(rows, start=2):
        prov = (row.get("province") or "").strip()
        if not prov:
            err(f"local-authorities.csv 第 {i} 行：province 为空")
            continue
        if prov in seen:
            err(f"local-authorities.csv：province 重复 {prov}")
        seen.add(prov)
        for field in ("cac_local_page", "report_center", "phone"):
            if not (row.get(field) or "").strip():
                err(f"local-authorities.csv {prov}：{field} 为空")
        for field in ("official_site", "cac_local_page", "report_center"):
            url = (row.get(field) or "").strip()
            if url and urlparse(url).scheme not in {"http", "https"}:
                err(f"local-authorities.csv {prov}：{field} 不是 http/https URL")
    missing = LOCAL_PROVINCES - seen
    extra = seen - LOCAL_PROVINCES
    if missing:
        err(f"local-authorities.csv：缺少 {sorted(missing)}")
    if extra:
        err(f"local-authorities.csv：存在未约定地区 {sorted(extra)}")
    print(f"  · local-authorities.csv: {len(rows)} 个地区")


def validate_calendar() -> None:
    read_csv(CALENDAR_CSV, CALENDAR_HEADERS, "compliance-calendar.csv")
    read_csv(REGISTER_CSV, REGISTER_HEADERS, "risk-register.csv")
    print("  · compliance-calendar.csv / risk-register.csv: schema 已检查")


def validate_templates() -> None:
    """检查文书模板的结构与台账表头，并确认总索引收录了全部模板。"""
    docs = sorted(TEMPLATE_DOCS.glob("*.md"))
    if not docs:
        err(f"文书模板：目录为空或不存在 {TEMPLATE_DOCS}")
        return
    required = ("使用说明", "模板", "填写要点", "常见退回", "自检")
    for path in docs:
        text = path.read_text(encoding="utf-8", errors="ignore")
        if not text.startswith("# 模板："):
            err(f"{path.name}：首行不是“# 模板：...”")
        for label in required:
            if label not in text:
                err(f"{path.name}：缺少“{label}”部分")
        if "- [ ]" not in text:
            err(f"{path.name}：自检部分没有“- [ ]”清单")
        if "```text" not in text:
            err(f"{path.name}：没有 ```text 模板正文块")
        if text.count("```") % 2:
            err(f"{path.name}：代码围栏数量为奇数，检查是否未闭合")
    for name, headers in LEDGER_HEADERS.items():
        read_csv(TEMPLATE_LEDGERS / name, headers, name)
    if not TEMPLATE_INDEX.exists():
        err(f"模板索引不存在：{TEMPLATE_INDEX}")
    else:
        index = TEMPLATE_INDEX.read_text(encoding="utf-8", errors="ignore")
        for path in docs:
            if path.name not in index:
                err(f"模板索引未收录：{path.name}")
        for name in LEDGER_HEADERS:
            if name not in index:
                err(f"模板索引未收录台账：{name}")
    print(f"  · 文书模板：{len(docs)} 份 + {len(LEDGER_HEADERS)} 个台账")


def validate_links() -> None:
    """检查 Markdown 中的本地链接是否存在。外链只检查格式。"""
    missing = 0
    checked = 0
    for md in ROOT.rglob("*.md"):
        if any(part in {".git", "node_modules"} for part in md.parts):
            continue
        text = md.read_text(encoding="utf-8", errors="ignore")
        for match in re.finditer(r"\[[^\]]*\]\(([^)]+)\)", text):
            target = match.group(1).strip().split("#", 1)[0]
            if not target or target.startswith(("http://", "https://", "mailto:", "tel:")):
                continue
            checked += 1
            resolved = (md.parent / target).resolve()
            if not resolved.exists():
                missing += 1
                err(f"链接失效：{md.relative_to(ROOT)} -> {target}")
    print(f"  · Markdown 本地链接：检查 {checked} 个，失效 {missing} 个")


def scan_placeholders() -> None:
    bad = 0
    for md in ROOT.rglob("*.md"):
        if "examples" in md.parts:
            continue
        for lineno, line in enumerate(md.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if any(token in line for token in ("占位", "检查", "搜索", "不要", "不得", "禁止", "未替换", "没有")):
                continue
            for token in ("[TODO]", "[XXX]", "待补充："):
                if token in line:
                    warn(f"{md.relative_to(ROOT)}:{lineno} 含未替换占位 {token}")
                    bad += 1
    if bad:
        print(f"  · 未替换占位：{bad} 处")


def main() -> int:
    parser = argparse.ArgumentParser(description="校验案小备材料与模板")
    parser.add_argument("--coverage", action="store_true", help="按 GB/T 45654 附录 B 校验题集/词库覆盖")
    parser.add_argument("--test-set", action="append", default=[], help="额外测试集 CSV，可重复")
    parser.add_argument("--keywords", action="append", default=[], help="关键词库 CSV，可重复")
    parser.add_argument("--packet", type=Path, help="提交包目录")
    parser.add_argument("--evidence", type=Path, default=EVIDENCE_CSV, help="证据台账 CSV")
    parser.add_argument("--links", action="store_true", help="检查 Markdown 本地链接")
    parser.add_argument("--strict", action="store_true", help="警告也视为失败")
    args = parser.parse_args()

    print("案小备材料校验")
    print("=" * 40)
    by_code = validate_risks()
    validate_evidence(args.evidence, args.packet)
    validate_claims()
    validate_package_data()
    validate_sources()
    validate_local_authorities()
    validate_calendar()
    validate_templates()

    test_sets = [Path(p) for p in args.test_set]
    if not test_sets and TEST_CSV.exists():
        test_sets = [TEST_CSV]
        if args.coverage:
            print("  · 未指定 --test-set：校验仓库示例题库；示例只演示结构，不追求数量达标")
    for path in test_sets:
        validate_test_set(path, by_code, args.coverage)

    for p in args.keywords:
        validate_keywords(Path(p), by_code, args.coverage)

    if args.links:
        validate_links()
    scan_placeholders()

    print("=" * 40)
    if warnings:
        print(f"警告 {len(warnings)} 条：")
        for w in warnings[:30]:
            print(f"  ! {w}")
        if len(warnings) > 30:
            print(f"  ... 另有 {len(warnings) - 30} 条")
    if errors:
        print(f"错误 {len(errors)} 条：")
        for e in errors:
            print(f"  ✗ {e}")
        return 1
    if args.strict and warnings:
        print("严格模式：存在警告，判定失败")
        return 1
    print("通过：未发现结构性错误。")
    print("提示：本工具只做结构/数量校验，不替代人工合规审查。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
