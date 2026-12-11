"""命令行入口。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .attachments import attach_file, load_attachments
from .case import CaseStore, init_case
from .constants import (
    CASE_STATUSES,
    CASE_STATUS_LABELS,
    CLAIM_STATUS,
    EVIDENCE_CSV,
    EVIDENCE_STATUS,
    PREFLIGHT_RESULT_LABELS,
    QUESTIONS,
    TASK_PRIORITIES,
    TASK_STATUSES,
    TRACKS,
)
from .dashboard import write_dashboard
from .doctor import render_doctor, run_doctor
from .diagnosis import apply_diagnosis, render_markdown as render_diagnosis
from .evidence import (
    add_claim,
    check_evidence,
    init_evidence,
    load_claims,
    load_evidence,
    prove_claim,
    render_evidence_check,
    render_graph,
    set_claim,
    set_evidence,
    write_graph,
)
from .lifecycle import status_label
from .packet import build_packet, case_evidence_path, default_output, default_source_dir
from .portfolio import collect_cases, render_cases
from .preflight import preflight, render_preflight, write_preflight
from .review import render_review, review_materials, write_review
from .util import AnxiaobeiError, ensure_list, load_json


def _print_json(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _load(path: str) -> CaseStore:
    return CaseStore(Path(path))


def _case_summary(store: CaseStore) -> dict[str, Any]:
    return {
        "case_id": store.data.get("case_id", ""),
        "project": store.data.get("project", {}).get("name", ""),
        "company": store.data.get("company", {}).get("name", ""),
        "product": store.data.get("product", {}).get("name", ""),
        "status": store.data.get("status", ""),
        "path": str(store.base),
        "facts": len(store.facts()),
        "tasks": len(store.tasks()),
        "diagnosis": store.diagnosis_summary(),
        "evidence": store.evidence_stats(),
    }


def cmd_init(args: argparse.Namespace) -> int:
    answers = None
    if args.answers:
        answers = load_json(Path(args.answers))
    store = init_case(
        path=Path(args.path),
        name=args.name,
        company=args.company,
        region=args.region,
        product=args.product,
        answers=answers,
        force=args.force,
    )
    summary = _case_summary(store)
    if args.json:
        _print_json(summary)
    else:
        print(f"已创建案件：{store.base}")
        print(f"  case_id：{summary['case_id']}")
        print(f"  项目：{summary['project'] or '—'}")
        print("下一步：")
        print(f"  1. python3 -m anxiaobei intake {store.base}")
        print(f"  2. python3 -m anxiaobei diagnose {store.base}")
    return 0


def cmd_set(args: argparse.Namespace) -> int:
    from .diagnosis import input_hash

    store = _load(args.path)
    if len(args.pairs) % 2:
        raise AnxiaobeiError("set 的字段和值必须成对出现，例如 intake.public_opinion yes")
    before = input_hash(store.data)
    changed = []
    for index in range(0, len(args.pairs), 2):
        key, value = args.pairs[index], args.pairs[index + 1]
        store.set(key, value)
        changed.append({"key": key, "value": store.get(key)})
    stale = bool(store.data.get("diagnosis")) and before != input_hash(store.data)
    if args.json:
        _print_json({"changed": changed, "diagnosis_stale": stale})
    else:
        for item in changed:
            print(f"{item['key']} = {item['value']}")
        if stale:
            print("提示：判型输入已变化；重新运行 diagnose 生成新报告。")
        elif store.data.get("diagnosis"):
            print("提示：本次修改不影响判型输入；现有判型仍有效。")
    return 0


def _render_status(summary: dict[str, Any]) -> str:
    d = summary["diagnosis"]
    ev = summary["evidence"]
    claims = summary["claims"]
    lines = [
        f"# 案件状态：{summary['project'] or summary['case_id']}",
        "",
        f"- 主体：{summary['company'] or '—'}",
        f"- 状态：{status_label(summary['status'])}（{summary['status']}）",
        f"- 更新时间：{summary['updated_at']}",
        f"- 判型：{'已生成' if d['has_diagnosis'] else '未生成'}"
        + (f"（已过期：{d['generated_at']}）" if d.get("stale") else ""),
        f"- 事实表：{summary['facts']['filled']}/{summary['facts']['total']} 已填；核心缺失：{', '.join(summary['facts']['missing_core']) or '无'}",
        f"- 证据：{ev['required_passed']}/{ev['required']} 必交通过；{ev['total']} 项总数；已附加 {ev.get('attached', 0)} 项",
        f"- 主张：{claims['proved']}/{claims['total']} 已证；{claims['pending']} 待证",
        f"- 材料审查：{'已运行' if summary['review']['ran'] else '未运行'}；阻断 {summary['review']['blockers']}，警告 {summary['review']['warnings']}",
        f"- 提交预检：{'已运行' if summary['preflight']['ran'] else '未运行'}；{summary['preflight']['result'] or '—'}",
        "",
        "## 判型结论",
        "",
    ]
    if d["required"]:
        lines.append("**需要**：")
        for item in d["required"]:
            lines.append(f"- {item}")
    else:
        lines.append("当前没有判为“需要”的事项。")
    if d["unknown"]:
        lines.append("")
        lines.append("**待确认/受阻**：")
        for item in d["unknown"]:
            lines.append(f"- {item}")
    timeline = summary.get("timeline") or []
    if timeline:
        lines.extend(["", "## 最近事件", ""])
        for event in timeline[-6:]:
            lines.append(
                f"- {event.get('at', '')[:16].replace('T', ' ')} · {event.get('summary', '')}"
            )
    lines.extend(["", "## 下一步", ""])
    actions = summary.get("next_actions") or []
    if not actions:
        lines.append("查看 `next` 获取动态建议。")
    else:
        for action in actions[:10]:
            lines.append(f"- **{action['priority']}** {action['action']}")
    return "\n".join(lines)


def cmd_status(args: argparse.Namespace) -> int:
    store = _load(args.path)
    if args.set:
        event = store.set_status(
            args.set,
            reason=args.reason,
            actor="user",
            force=args.force,
        )
        summary = store.status()
        if args.json:
            _print_json({"event": event, "status": summary})
        else:
            prefix = "状态已更新" if event.get("changed") else "状态未变化"
            print(f"{prefix}：{event.get('summary', args.set)}")
            print(f"当前状态：{status_label(summary['status'])}（{summary['status']}）")
        return 0
    summary = store.status()
    summary["next_actions"] = store.next_actions()[:10]
    if args.json:
        _print_json(summary)
    else:
        print(_render_status(summary))
    return 0


def cmd_timeline(args: argparse.Namespace) -> int:
    store = _load(args.path)
    events = store.timeline()
    if args.limit:
        events = events[-args.limit:]
    if args.json:
        _print_json({"case_id": store.data.get("case_id", ""), "events": events})
        return 0
    print(f"# 案件时间线：{store.data.get('project', {}).get('name', store.data.get('case_id'))}")
    print()
    if not events:
        print("暂无事件。")
        return 0
    print("| 时间 | 类型 | 事件 | 操作人 |")
    print("|---|---|---|---|")
    for event in events:
        print(
            f"| {event.get('at', '')[:16].replace('T', ' ')} | {event.get('type', '')} | "
            f"{event.get('summary', '')} | {event.get('actor', '')} |"
        )
    return 0


def cmd_next(args: argparse.Namespace) -> int:
    store = _load(args.path)
    actions = store.next_actions()
    if args.json:
        _print_json({"actions": actions})
        return 0
    print(f"# 下一步：{store.data.get('project', {}).get('name', store.data.get('case_id'))}")
    print()
    if not actions:
        print("没有待办。")
    for action in actions:
        print(f"- [ ] **{action['priority']}** {action['action']}")
        if action.get("reason"):
            print(f"      {action['reason']}")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    store = _load(args.path)
    if args.json:
        _print_json(store.data)
    else:
        _print_json(_case_summary(store))
    return 0


def cmd_intake(args: argparse.Namespace) -> int:
    store = _load(args.path)
    rows = []
    for question in QUESTIONS:
        try:
            value = store.get(question["key"])
        except AnxiaobeiError:
            value = ""
        if isinstance(value, list):
            value = ", ".join(value)
        rows.append(
            {
                "key": question["key"],
                "label": question["label"],
                "value": value or "",
                "choices": question.get("choices", []),
                "priority": question.get("priority", "P1"),
                "why": question.get("why", ""),
                "filled": value not in ("", None, "unknown", []),
            }
        )
    if args.json:
        _print_json(rows)
        return 0
    print(f"# Intake：{store.data.get('project', {}).get('name', store.data.get('case_id'))}")
    print()
    print("| 优先级 | 字段 | 问题 | 当前值 | 可选值 |")
    print("|---|---|---|---|---|")
    for row in rows:
        mark = "✓" if row["filled"] else "待填"
        choices = ", ".join(row["choices"])
        print(f"| {row['priority']} | `{row['key']}` | {row['label']} | {row['value'] or mark} | {choices} |")
    print()
    print("填写示例：")
    print("  python3 -m anxiaobei set <案件> intake.serves_prc_public yes")
    print("  python3 -m anxiaobei set <案件> intake.public_opinion yes")
    print("  python3 -m anxiaobei set <案件> model.origin api")
    return 0


def cmd_diagnose(args: argparse.Namespace) -> int:
    store = _load(args.path)
    if args.dry_run:
        from .diagnosis import diagnose

        result = diagnose(store.data)
    else:
        result = apply_diagnosis(store)
    if args.json:
        _print_json(result)
    else:
        print(render_diagnosis(result, store.data))
        if not args.dry_run:
            print(f"\n已写入：{store.base / 'diagnosis.md'}")
            print(f"已写入：{store.base / 'diagnosis.json'}")
    return 0


def cmd_evidence_init(args: argparse.Namespace) -> int:
    store = _load(args.path)
    tracks = ensure_list(args.tracks) if args.tracks else None
    result = init_evidence(store, tracks=tracks, force=args.force)
    if args.json:
        _print_json(result)
    else:
        print(f"已初始化证据台账：{result['evidence']} 项")
        print(f"已初始化主张台账：{result['claims']} 项")
        print(f"证据轨道：{', '.join(result['tracks'])}")
        print(f"下一步：python3 -m anxiaobei evidence check {store.base}")
    return 0


def cmd_evidence_attach(args: argparse.Namespace) -> int:
    store = _load(args.path)
    result = attach_file(
        store,
        args.evidence_id,
        Path(args.file),
        version=args.version,
        date=args.date,
        reviewer=args.reviewer,
        status=args.status or "",
        force=args.force,
    )
    if args.json:
        _print_json(result)
    else:
        print(f"已附加证据：{result['evidence_id']} -> {result['path']}")
        print(f"  状态：{result['status']}；SHA-256：{result['sha256'][:16]}…")
        if not result["version"] or not result["date"]:
            print("  提示：补全版本和日期后再标记通过。")
        print(f"下一步：python3 -m anxiaobei evidence check {store.base}")
    return 0


def cmd_evidence_list(args: argparse.Namespace) -> int:
    store = _load(args.path)
    _, rows = load_evidence(store.base / EVIDENCE_CSV)
    if args.status:
        rows = [r for r in rows if (r.get("status") or "").strip() == args.status]
    if args.required:
        rows = [r for r in rows if (r.get("required") or "").strip() == args.required]
    if args.json:
        _print_json(rows)
        return 0
    print("| ID | 材料 | 必交性 | 状态 | 版本 | 日期 | 文件 |")
    print("|---|---|---|---|---|---|---|")
    for row in rows:
        print(
            f"| {row.get('evidence_id', '')} | {row.get('material', '')} | {row.get('required', '')} | "
            f"{row.get('status', '')} | {row.get('version', '') or '—'} | {row.get('date', '') or '—'} | {row.get('file_name', '') or '—'} |"
        )
    return 0


def cmd_evidence_set(args: argparse.Namespace) -> int:
    store = _load(args.path)
    row = set_evidence(store, args.evidence_id, args.field, args.value)
    if args.json:
        _print_json(row)
    else:
        print(f"{row.get('evidence_id')}.{args.field} = {row.get(args.field)}")
    return 0


def cmd_evidence_check(args: argparse.Namespace) -> int:
    store = _load(args.path)
    result = check_evidence(store)
    if args.json:
        _print_json(result)
    else:
        print(render_evidence_check(result))
    return 1 if result["summary"]["blockers"] else 0


def cmd_claim_add(args: argparse.Namespace) -> int:
    store = _load(args.path)
    row = add_claim(
        store,
        claim=args.claim,
        section=args.section,
        track=args.track,
        claim_type=args.type,
        evidence_ids=args.evidence,
        owner=args.owner,
        claim_id=args.id,
    )
    if args.json:
        _print_json(row)
    else:
        print(f"已添加主张：{row['claim_id']}")
    return 0


def cmd_claim_list(args: argparse.Namespace) -> int:
    store = _load(args.path)
    _, rows = load_claims(store.base / "claims.csv")
    if args.status:
        rows = [r for r in rows if (r.get("status") or "").strip() == args.status]
    if args.json:
        _print_json(rows)
        return 0
    print("| ID | 轨道 | 章节 | 主张 | 类型 | 证据 | 状态 |")
    print("|---|---|---|---|---|---|---|")
    for row in rows:
        print(
            f"| {row.get('claim_id', '')} | {row.get('track', '')} | {row.get('section', '')} | "
            f"{row.get('claim', '')} | {row.get('claim_type', '')} | {row.get('evidence_ids', '') or '—'} | {row.get('status', '')} |"
        )
    return 0


def cmd_claim_set(args: argparse.Namespace) -> int:
    store = _load(args.path)
    row = set_claim(store, args.claim_id, args.field, args.value)
    if args.json:
        _print_json(row)
    else:
        print(f"{row.get('claim_id')}.{args.field} = {row.get(args.field)}")
    return 0


def cmd_claim_prove(args: argparse.Namespace) -> int:
    store = _load(args.path)
    row = prove_claim(store, args.claim_id, args.evidence)
    if args.json:
        _print_json(row)
    else:
        print(f"已标记已证：{row.get('claim_id')} -> {row.get('evidence_ids')}")
    return 0


def cmd_claim_check(args: argparse.Namespace) -> int:
    store = _load(args.path)
    from .evidence import check_claims

    result = check_claims(store)
    if args.json:
        _print_json(result)
    else:
        _, evidence_rows = load_evidence(store.base / EVIDENCE_CSV)
        print(render_evidence_check({
            "generated_at": "",
            "evidence_count": len(evidence_rows),
            "claim_count": result["claim_count"],
            "summary": result["summary"],
            "issues": result["issues"],
        }))
    return 1 if result["summary"]["blockers"] else 0


def cmd_graph(args: argparse.Namespace) -> int:
    store = _load(args.path)
    path = Path(args.output) if args.output else None
    target = write_graph(store, path)
    if args.json:
        _print_json({"path": str(target)})
    else:
        print(render_graph(store))
        print(f"\n已写入：{target}")
    return 0


def _record_review(store: CaseStore, result: dict[str, Any]) -> None:
    summary = result["summary"]
    label = f"材料审查完成：阻断 {summary['blockers']}，警告 {summary['warnings']}"
    store.log_event("review", label, actor="system")
    target = "preparing" if summary["blockers"] else "review"
    store.set_status(target, reason=label, actor="system", automatic=True)


def _record_preflight(store: CaseStore, result: dict[str, Any]) -> None:
    summary = result["summary"]
    label = PREFLIGHT_RESULT_LABELS.get(result["result"], result["result"])
    store.log_event(
        "preflight",
        f"提交预检：{label}（阻断 {summary['blockers']}，警告 {summary['warnings']}）",
        actor="system",
    )
    target = "preparing" if result["result"] == "blocked" else "ready"
    store.set_status(target, reason=f"提交预检：{label}", actor="system", automatic=True)


def cmd_review(args: argparse.Namespace) -> int:
    store = _load(args.path)
    result = review_materials(store, Path(args.materials))
    if not args.no_write:
        write_review(store, result)
        _record_review(store, result)
    if args.json:
        _print_json(result)
    else:
        print(render_review(result))
        if not args.no_write:
            print(f"\n已写入：{store.base / 'review/latest.md'}")
    return 1 if result["summary"]["blockers"] else 0


def cmd_preflight(args: argparse.Namespace) -> int:
    store = _load(args.path)
    packet = Path(args.packet) if args.packet else None
    materials = Path(args.materials) if args.materials else None
    result = preflight(store, packet=packet, materials=materials)
    if not args.no_write:
        write_preflight(store, result)
        _record_preflight(store, result)
    if args.json:
        _print_json(result)
    else:
        print(render_preflight(result))
        if not args.no_write:
            print(f"\n已写入：{store.base / 'preflight/latest.md'}")
    return 1 if result["summary"]["blockers"] else 0


def cmd_packet(args: argparse.Namespace) -> int:
    store = _load(args.path)
    if args.action != "build":
        raise AnxiaobeiError(f"未知组包操作：{args.action}")
    source_dir = Path(args.source_dir) if args.source_dir else default_source_dir(store)
    output = Path(args.output) if args.output else default_output(store)
    include_status = ensure_list(args.include_status) or ["通过"]
    result = build_packet(
        case_evidence_path(store),
        source_dir,
        output,
        case_base=store.base,
        attachments=load_attachments(store),
        include_status=include_status,
        strict=args.strict,
        force=args.force,
        dry_run=args.dry_run,
    )
    preflight_result = None
    if not result["errors"] and not args.dry_run:
        store.log_event(
            "packet",
            f"组包完成：{result['files']} 个文件 -> {output.name}",
            actor="user",
        )
        if not args.no_preflight:
            materials = Path(args.materials) if args.materials else None
            preflight_result = preflight(store, packet=output, materials=materials)
            write_preflight(store, preflight_result)
            _record_preflight(store, preflight_result)

    if args.json:
        _print_json({"packet": result, "preflight": preflight_result})
    else:
        for warning in result["warnings"]:
            print(f"警告：{warning}")
        if result["errors"]:
            print("组包失败：")
            for error in result["errors"]:
                print(f"  ✗ {error}")
        else:
            if args.dry_run:
                print(f"组包计划：{result['files']} 个文件 -> {output}")
            else:
                print(f"已组包：{result['files']} 个文件 -> {output}")
                print(f"manifest：{result['manifest']}")
            for item in result["planned"]:
                print(f"  {Path(item['source']).name} -> {item['packet_path']}")
            if preflight_result:
                print()
                print(render_preflight(preflight_result))
    if result["errors"]:
        return 1
    if preflight_result and preflight_result["summary"]["blockers"]:
        return 1
    return 0


def cmd_fact(args: argparse.Namespace) -> int:
    store = _load(args.path)
    if args.action == "list":
        if args.json:
            _print_json(store.facts())
            return 0
        print("| Key | 名称 | 值 | 来源 | 类型 |")
        print("|---|---|---|---|---|")
        for fact in store.facts():
            print(
                f"| {fact.get('key', '')} | {fact.get('label', '')} | {fact.get('value', '') or '待填'} | "
                f"{fact.get('source', '')} | {fact.get('type', '')} |"
            )
        return 0
    if args.action == "set":
        if not args.key or args.value is None:
            raise AnxiaobeiError("fact set 需要 KEY 和 VALUE")
        fact = store.fact_set(
            args.key,
            args.value,
            source=args.source,
            confirmed=not args.unconfirmed,
            sync_case=not args.no_sync,
        )
        if args.json:
            _print_json(fact)
        else:
            print(f"{fact.get('key')} = {fact.get('value')}")
        return 0
    if args.action == "delete":
        if not args.key:
            raise AnxiaobeiError("fact delete 需要 KEY")
        store.fact_delete(args.key)
        print(f"已删除事实：{args.key}")
        return 0
    raise AnxiaobeiError(f"未知 fact action：{args.action}")


def cmd_task(args: argparse.Namespace) -> int:
    store = _load(args.path)
    if args.action == "list":
        tasks = list(store.tasks())
        if args.status:
            tasks = [task for task in tasks if task.get("status") == args.status]
        status_order = {"doing": 0, "blocked": 1, "open": 2, "done": 3}
        tasks.sort(key=lambda task: (status_order.get(task.get("status", "open"), 9), task.get("priority", "P9"), task.get("id", "")))
        if args.json:
            _print_json({"tasks": tasks})
            return 0
        print(f"# 任务：{store.data.get('project', {}).get('name', store.data.get('case_id'))}")
        print()
        if not tasks:
            print("没有符合条件的任务。")
            return 0
        print("| ID | 优先级 | 状态 | 负责人 | 任务 | 来源 |")
        print("|---|---|---|---|---|---|")
        for task in tasks:
            print(
                f"| {task.get('id', '')} | {task.get('priority', '')} | {task.get('status', '')} | "
                f"{task.get('owner', '') or '—'} | {task.get('title', '')} | {task.get('source', '')} |"
            )
        return 0
    if args.action == "add":
        task = store.add_task(
            title=args.title,
            priority=args.priority,
            owner=args.owner,
            action=args.task_action,
            reason=args.reason,
        )
        if args.json:
            _print_json(task)
        else:
            print(f"已新增任务：{task['id']} {task['title']}")
        return 0
    if args.action == "set":
        task = store.task_done(args.task_id, args.status)
        if args.json:
            _print_json(task)
        else:
            print(f"任务已更新：{task.get('id')} -> {task.get('status')}")
        return 0
    raise AnxiaobeiError(f"未知任务操作：{args.action}")


def cmd_cases(args: argparse.Namespace) -> int:
    rows = collect_cases(Path(args.root))
    if args.json:
        _print_json({"root": str(Path(args.root)), "count": len(rows), "cases": rows})
    else:
        print(render_cases(rows, Path(args.root)))
    return 0


def cmd_dashboard(args: argparse.Namespace) -> int:
    store = _load(args.path)
    output = Path(args.output) if args.output else None
    path = write_dashboard(store, output)
    if args.json:
        _print_json({"path": str(path), "case_id": store.data.get("case_id", "")})
    else:
        print(f"已生成案件看板：{path}")
        print("用浏览器打开即可查看；文件自包含，不依赖网络。")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    result = run_doctor(Path(args.case) if args.case else None)
    if args.json:
        _print_json(result)
    else:
        print(render_doctor(result))
    return 0 if result["ok"] else 1


def cmd_tracks(args: argparse.Namespace) -> int:
    rows = []
    for track_id, meta in TRACKS.items():
        rows.append(
            {
                "id": track_id,
                "name": meta["name"],
                "short": meta["short"],
                "evidence_track": meta["evidence"],
                "authority": meta["authority"],
            }
        )
    if args.json:
        _print_json(rows)
        return 0
    print("| ID | 事项 | 证据轨道 | 受理方 |")
    print("|---|---|---|---|")
    for row in rows:
        print(f"| {row['id']} | {row['name']} | {row['evidence_track']} | {row['authority']} |")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="anxiaobei",
        description="案小备：面向企业自助申报的中国 AI 合规 agent。",
    )
    parser.add_argument("--version", action="version", version=f"anxiaobei {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="创建案件工作台")
    p.add_argument("path")
    p.add_argument("--name", default="", help="项目名称")
    p.add_argument("--company", default="", help="主体全称")
    p.add_argument("--region", default="", help="属地省/市")
    p.add_argument("--product", default="", help="产品名称")
    p.add_argument("--answers", help="预填答案 JSON")
    p.add_argument("--force", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("set", help="设置案件字段")
    p.add_argument("path")
    p.add_argument("pairs", nargs="+", metavar="KEY VALUE")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_set)

    p = sub.add_parser("status", help="查看或变更案件状态")
    p.add_argument("path")
    p.add_argument("--set", choices=CASE_STATUSES, help="切换状态；ready/submitted 需要最近预检")
    p.add_argument("--reason", default="", help="状态变更原因；force 时必填")
    p.add_argument("--force", action="store_true", help="越级变更状态；必须同时提供 --reason")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("timeline", help="查看案件时间线")
    p.add_argument("path")
    p.add_argument("--limit", type=int, default=20, help="最近 N 条，默认 20")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_timeline)

    p = sub.add_parser("next", help="查看下一步动作")
    p.add_argument("path")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_next)

    p = sub.add_parser("show", help="显示案件 JSON 或摘要")
    p.add_argument("path")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("intake", help="显示判型问题清单")
    p.add_argument("path")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_intake)

    p = sub.add_parser("diagnose", help="运行确定性判型")
    p.add_argument("path")
    p.add_argument("--json", action="store_true")
    p.add_argument("--dry-run", action="store_true", help="只输出，不写入案件")
    p.set_defaults(func=cmd_diagnose)

    p = sub.add_parser("fact", help="查看/设置单一事实表")
    p.add_argument("action", choices=["list", "set", "delete"])
    p.add_argument("path")
    p.add_argument("key", nargs="?")
    p.add_argument("value", nargs="?")
    p.add_argument("--source", default="")
    p.add_argument("--unconfirmed", action="store_true")
    p.add_argument("--no-sync", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_fact)

    p = sub.add_parser("tracks", help="列出判型事项与证据轨道")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_tracks)

    p = sub.add_parser("task", help="查看和推进任务")
    task_sub = p.add_subparsers(dest="action", required=True)
    q = task_sub.add_parser("list", help="列出任务")
    q.add_argument("path")
    q.add_argument("--status", choices=TASK_STATUSES)
    q.add_argument("--json", action="store_true")
    q.set_defaults(func=cmd_task)
    q = task_sub.add_parser("add", help="新增自定义任务")
    q.add_argument("path")
    q.add_argument("--title", required=True)
    q.add_argument("--priority", choices=TASK_PRIORITIES, default="P2")
    q.add_argument("--owner", default="")
    q.add_argument("--action", dest="task_action", default="")
    q.add_argument("--reason", default="")
    q.add_argument("--json", action="store_true")
    q.set_defaults(func=cmd_task)
    q = task_sub.add_parser("set", help="更新任务状态")
    q.add_argument("path")
    q.add_argument("task_id")
    q.add_argument("status", choices=TASK_STATUSES)
    q.add_argument("--json", action="store_true")
    q.set_defaults(func=cmd_task)

    p = sub.add_parser("cases", help="总览一个目录下的多个案件")
    p.add_argument("root")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_cases)

    p = sub.add_parser("dashboard", help="生成自包含的案件 HTML 看板")
    p.add_argument("path")
    p.add_argument("--output", help="输出路径，默认 <案件>/dashboard.html")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_dashboard)

    p = sub.add_parser("doctor", help="检查运行环境与案件完整性")
    p.add_argument("--case", help="同时检查一个案件目录")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("evidence", help="证据台账")
    ev_sub = p.add_subparsers(dest="action", required=True)
    q = ev_sub.add_parser("init", help="按判型初始化证据台账")
    q.add_argument("path")
    q.add_argument("--tracks", help="逗号分隔，如 COMMON,ALGO,GENAI-FILING")
    q.add_argument("--force", action="store_true")
    q.add_argument("--json", action="store_true")
    q.set_defaults(func=cmd_evidence_init)
    q = ev_sub.add_parser("list", help="列出证据")
    q.add_argument("path")
    q.add_argument("--status", choices=EVIDENCE_STATUS)
    q.add_argument("--required", choices=["必交", "条件", "建议"])
    q.add_argument("--json", action="store_true")
    q.set_defaults(func=cmd_evidence_list)
    q = ev_sub.add_parser("set", help="更新证据字段")
    q.add_argument("path")
    q.add_argument("evidence_id")
    q.add_argument("field")
    q.add_argument("value")
    q.add_argument("--json", action="store_true")
    q.set_defaults(func=cmd_evidence_set)
    q = ev_sub.add_parser("check", help="检查证据与主张")
    q.add_argument("path")
    q.add_argument("--json", action="store_true")
    q.set_defaults(func=cmd_evidence_check)
    q = ev_sub.add_parser("attach", help="把证据原件复制进案件并登记 SHA-256")
    q.add_argument("path")
    q.add_argument("evidence_id")
    q.add_argument("file", help="源文件路径")
    q.add_argument("--version", default="", help="版本，如 V1.0")
    q.add_argument("--date", default="", help="材料日期，如 2026-12-01")
    q.add_argument("--reviewer", default="", help="复核人")
    q.add_argument("--status", choices=EVIDENCE_STATUS, help="同时设置证据状态")
    q.add_argument("--force", action="store_true", help="同名附件内容不同时覆盖")
    q.add_argument("--json", action="store_true")
    q.set_defaults(func=cmd_evidence_attach)

    p = sub.add_parser("packet", help="按证据台账组装提交包")
    pk_sub = p.add_subparsers(dest="action", required=True)
    q = pk_sub.add_parser("build", help="组包并默认运行提交预检")
    q.add_argument("path")
    q.add_argument("--source-dir", help="未登记附件的材料搜索目录；默认案件 materials/")
    q.add_argument("--output", help="输出目录；默认案件 packet/")
    q.add_argument("--include-status", default="通过", help="收录状态，逗号分隔，默认“通过”")
    q.add_argument("--materials", help="组包后预检时重新审查的材料目录")
    q.add_argument("--strict", action="store_true", help="必交项未通过时失败")
    q.add_argument("--force", action="store_true", help="输出目录非空时仍继续")
    q.add_argument("--dry-run", action="store_true", help="只打印计划，不复制")
    q.add_argument("--no-preflight", action="store_true", help="组包后不自动预检")
    q.add_argument("--json", action="store_true")
    q.set_defaults(func=cmd_packet)

    p = sub.add_parser("claim", help="主张—证据图谱")
    cl_sub = p.add_subparsers(dest="action", required=True)
    q = cl_sub.add_parser("add", help="新增主张")
    q.add_argument("path")
    q.add_argument("--claim", required=True)
    q.add_argument("--section", default="")
    q.add_argument("--track", default="COMMON")
    q.add_argument("--type", default="事实", choices=["事实", "依据", "措施", "测试", "结果"])
    q.add_argument("--evidence", default="")
    q.add_argument("--owner", default="")
    q.add_argument("--id", default="")
    q.add_argument("--json", action="store_true")
    q.set_defaults(func=cmd_claim_add)
    q = cl_sub.add_parser("list", help="列出主张")
    q.add_argument("path")
    q.add_argument("--status", choices=CLAIM_STATUS)
    q.add_argument("--json", action="store_true")
    q.set_defaults(func=cmd_claim_list)
    q = cl_sub.add_parser("set", help="更新主张字段")
    q.add_argument("path")
    q.add_argument("claim_id")
    q.add_argument("field")
    q.add_argument("value")
    q.add_argument("--json", action="store_true")
    q.set_defaults(func=cmd_claim_set)
    q = cl_sub.add_parser("prove", help="把主张标记为已证")
    q.add_argument("path")
    q.add_argument("claim_id")
    q.add_argument("evidence")
    q.add_argument("--json", action="store_true")
    q.set_defaults(func=cmd_claim_prove)
    q = cl_sub.add_parser("check", help="检查主张与证据")
    q.add_argument("path")
    q.add_argument("--json", action="store_true")
    q.set_defaults(func=cmd_claim_check)

    p = sub.add_parser("graph", help="生成 Mermaid 证据图谱")
    p.add_argument("path")
    p.add_argument("--output")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_graph)

    p = sub.add_parser("review", help="审查材料一致性")
    p.add_argument("path")
    p.add_argument("--materials", required=True, help="材料目录")
    p.add_argument("--json", action="store_true")
    p.add_argument("--no-write", action="store_true")
    p.set_defaults(func=cmd_review)

    p = sub.add_parser("preflight", help="提交前预检")
    p.add_argument("path")
    p.add_argument("--packet", help="提交包目录")
    p.add_argument("--materials", help="材料目录；提供则本次重新审查")
    p.add_argument("--json", action="store_true")
    p.add_argument("--no-write", action="store_true")
    p.set_defaults(func=cmd_preflight)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except AnxiaobeiError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("已取消。", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
