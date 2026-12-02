#!/usr/bin/env bash
# 案小备仓库自检：结构、模板、台账、链接、示例证据、脚本语法。
set -euo pipefail

cd "$(dirname "$0")/.."

echo "== 1/4 结构、模板、台账、链接 =="
python3 scripts/validate_pack.py --links

echo
echo "== 2/4 示例证据台账 =="
python3 scripts/validate_pack.py --evidence examples/fictional-ai-news/evidence-index.csv

echo
echo "== 3/4 脚本语法 =="
python3 -m py_compile scripts/*.py

echo
echo "== 4/4 示例题库覆盖（预期报数量不足，仅演示） =="
if python3 scripts/validate_pack.py --coverage \
  --test-set examples/fictional-ai-news/test-set-sample.csv; then
  echo "提示：示例题库意外通过了覆盖检查；请确认是否被替换为达标题库。"
else
  echo "提示：示例题库数量不足属于预期结果，不是仓库结构错误。"
fi

echo
echo "自检完成：第 1—3 步应通过；第 4 步的覆盖不足是演示用途。"
