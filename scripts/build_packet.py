#!/usr/bin/env python3
"""按证据台账组装提交包（仓库脚本入口）。

规则与 `anxiaobei packet build` 一致；本脚本保留给不安装 CLI 的仓库维护者，
支持任意证据台账和材料目录。

用法：
  python3 scripts/build_packet.py --source-dir ./materials --output ./提交包
  python3 scripts/build_packet.py --source-dir ./materials --output ./提交包 --strict
  python3 scripts/build_packet.py --source-dir ./materials --output ./提交包 --dry-run
  python3 scripts/build_packet.py --evidence my-evidence.csv --source-dir ./materials --output ./包
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from anxiaobei.packet import build_packet  # noqa: E402

DEFAULT_EVIDENCE = ROOT / "references/templates/evidence-index.csv"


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

    result = build_packet(
        args.evidence,
        args.source_dir,
        args.output,
        include_status=args.include_status.split(","),
        strict=args.strict,
        force=args.force,
        dry_run=args.dry_run,
    )
    for warning in result["warnings"]:
        print(f"警告：{warning}", file=sys.stderr)
    if result["errors"]:
        print("发现错误：", file=sys.stderr)
        for error in result["errors"]:
            print(f"  ✗ {error}", file=sys.stderr)
        return 1

    print(f"计划收录 {result['files']} 个文件 -> {result['output']}")
    for item in result["planned"]:
        print(f"  {Path(item['source']).name} -> {item['packet_path']}")
    if result["dry_run"]:
        print("dry-run：未复制文件。")
        return 0
    print(f"完成：{result['files']} 个文件，manifest: {result['manifest']}")
    print(f"目录：{result['toc']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
