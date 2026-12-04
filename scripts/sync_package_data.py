#!/usr/bin/env python3
"""把仓库中的权威模板同步到 Python 包内置数据。

维护者改完 references/ 下的模板后运行一次，保证 wheel 安装也能初始化案件。
普通用户不需要运行本脚本。
"""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAIRS = {
    ROOT / "references/templates/evidence-index.csv": ROOT / "anxiaobei/data/evidence-index.csv",
    ROOT / "references/templates/claims-template.csv": ROOT / "anxiaobei/data/claims-template.csv",
    ROOT / "references/laws/local-authorities.csv": ROOT / "anxiaobei/data/local-authorities.csv",
}


def main() -> int:
    for source, target in PAIRS.items():
        if not source.exists():
            raise SystemExit(f"源文件不存在：{source}")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        print(f"已同步：{source.relative_to(ROOT)} -> {target.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
