"""生成自包含、可打印的案件看板。

产物是一个不依赖外部资源的 HTML 文件，适合企业内部分享、打印或归档。
它只读取案件目录中的确定性产物，不调用网络，也不改变案件状态。
"""

from __future__ import annotations

import html
from pathlib import Path
from typing import Any

from . import __version__
from .constants import PREFLIGHT_DIR, PREFLIGHT_RESULT_LABELS, REVIEW_DIR
from .util import AnxiaobeiError, atomic_write, load_json, now_iso, truncate

DECISION_LABELS = {
    "required": ("需要办理", "danger"),
    "conditional": ("视情况", "warn"),
    "not_required": ("不触发", "muted"),
    "not_applicable": ("不适用", "muted"),
    "unknown": ("待确认", "warn"),
    "blocked": ("受阻", "danger"),
    "satisfied": ("已完成", "ok"),
}
STATUS_LABELS = {
    "intake": ("信息收集", "muted"),
    "diagnosed": ("已判型", "ok"),
    "preparing": ("材料准备", "warn"),
    "review": ("内审中", "warn"),
    "ready": ("可提交", "ok"),
    "submitted": ("已提交", "ok"),
    "archived": ("已归档", "muted"),
    "error": ("异常", "danger"),
}
TASK_LABELS = {
    "open": ("待办", "muted"),
    "doing": ("进行中", "warn"),
    "blocked": ("阻塞", "danger"),
    "done": ("完成", "ok"),
}
SEVERITY_LABELS = {
    "blocker": ("阻断", "danger"),
    "warning": ("警告", "warn"),
    "info": ("提示", "muted"),
}


def _e(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _pct(part: int, total: int) -> int:
    if total <= 0:
        return 0
    return max(0, min(100, round(part * 100 / total)))


def _safe_url(value: Any) -> str:
    text = str(value or "").strip()
    if text.startswith("https://") or text.startswith("http://"):
        return _e(text)
    return ""


def _load_latest(store: Any, directory: str) -> dict[str, Any] | None:
    path = store.base / directory / "latest.json"
    if not path.exists():
        return None
    try:
        return load_json(path)
    except AnxiaobeiError:
        return None


def _decision_badge(value: str) -> str:
    label, tone = DECISION_LABELS.get(value, (value or "—", "muted"))
    return f'<span class="badge {tone}">{_e(label)}</span>'


def _severity_badge(value: str) -> str:
    label, tone = SEVERITY_LABELS.get(value, (value or "—", "muted"))
    return f'<span class="badge {tone}">{_e(label)}</span>'


def _status_badge(value: str) -> str:
    label, tone = STATUS_LABELS.get(value, (value or "—", "muted"))
    return f'<span class="badge {tone}">{_e(label)}</span>'


def _task_badge(value: str) -> str:
    label, tone = TASK_LABELS.get(value, (value or "—", "muted"))
    return f'<span class="badge {tone}">{_e(label)}</span>'


def _progress(part: int, total: int) -> str:
    percentage = _pct(part, total)
    return (
        '<div class="progress" role="progressbar" '
        f'aria-valuenow="{percentage}" aria-valuemin="0" aria-valuemax="100">'
        f'<span style="width:{percentage}%"></span></div>'
    )


def _card(label: str, value: str, note: str, percentage: int | None = None) -> str:
    bar = _progress(percentage, 100) if percentage is not None else ""
    return f"""
      <article class="card">
        <div class="card-label">{_e(label)}</div>
        <div class="card-value">{_e(value)}</div>
        {bar}
        <div class="card-note">{_e(note)}</div>
      </article>"""


def _diagnosis_rows(diagnosis: dict[str, Any]) -> str:
    tracks = diagnosis.get("tracks") or []
    if not tracks:
        return '<tr><td colspan="5" class="empty">尚未生成判型报告。</td></tr>'
    rows = []
    for track in tracks:
        basis = track.get("basis") or []
        basis_text = ""
        if basis:
            first = basis[0]
            label = f"{first.get('law', '')}{first.get('article', '')}".strip()
            url = _safe_url(first.get("url"))
            if url:
                basis_text = f'<a href="{url}" target="_blank" rel="noreferrer">{_e(label)}</a>'
            else:
                basis_text = _e(label)
        reason = (track.get("reasons") or [""])[0]
        rows.append(
            "<tr>"
            f"<td><strong>{_e(track.get('short') or track.get('name', ''))}</strong>"
            f"<div class=\"muted small\">{_e(track.get('name', ''))}</div>"
            f"<div class=\"reason small\">{_e(truncate(reason, 100))}</div></td>"
            f"<td>{_decision_badge(track.get('decision', ''))}</td>"
            f"<td>{_e(track.get('confidence_label') or track.get('confidence', '—'))}</td>"
            f"<td>{_e(track.get('authority', '—'))}<div class=\"muted small\">{basis_text}</div></td>"
            "</tr>"
        )
    return "\n".join(rows)


def _issue_rows(issues: list[dict[str, Any]], limit: int = 12) -> tuple[str, int]:
    if not issues:
        return '<tr><td colspan="4" class="empty">未发现阻断或警告。</td></tr>', 0
    rows = []
    for issue in issues[:limit]:
        location = issue.get("file") or issue.get("area") or ""
        if issue.get("line"):
            location = f"{location}:{issue['line']}"
        rows.append(
            "<tr>"
            f"<td>{_severity_badge(issue.get('severity', 'warning'))}</td>"
            f"<td class=\"mono small\">{_e(location or '—')}</td>"
            f"<td>{_e(issue.get('message', ''))}</td>"
            f"<td class=\"reason\">{_e(issue.get('suggestion', ''))}</td>"
            "</tr>"
        )
    return "\n".join(rows), max(0, len(issues) - limit)


def _timeline_rows(events: list[dict[str, Any]], limit: int = 10) -> str:
    if not events:
        return '<tr><td colspan="3" class="empty">暂无事件。</td></tr>'
    rows = []
    for event in events[-limit:]:
        at = (event.get("at") or "")[:16].replace("T", " ")
        rows.append(
            "<tr>"
            f"<td class=\"mono small\">{_e(at)}</td>"
            f"<td>{_e(event.get('type', ''))}</td>"
            f"<td>{_e(event.get('summary', ''))}"
            f"<div class=\"muted small\">{_e(event.get('actor', ''))}</div></td>"
            "</tr>"
        )
    return "\n".join(rows)


def _task_rows(tasks: list[dict[str, Any]]) -> str:
    active = [task for task in tasks if task.get("status") != "done"]
    if not active:
        return '<tr><td colspan="5" class="empty">没有未完成任务。</td></tr>'
    active.sort(key=lambda task: (task.get("priority", "P9"), task.get("id", "")))
    rows = []
    for task in active:
        rows.append(
            "<tr>"
            f"<td class=\"mono\">{_e(task.get('id', ''))}</td>"
            f"<td>{_e(task.get('priority', ''))}</td>"
            f"<td>{_task_badge(task.get('status', 'open'))}</td>"
            f"<td>{_e(task.get('owner') or '—')}</td>"
            f"<td><strong>{_e(task.get('title', ''))}</strong>"
            f"<div class=\"muted small\">{_e(truncate(task.get('reason', ''), 110))}</div></td>"
            "</tr>"
        )
    return "\n".join(rows)


def _action_items(actions: list[dict[str, str]]) -> str:
    if not actions:
        return '<li class="empty">没有待办动作。</li>'
    items = []
    for action in actions[:8]:
        items.append(
            f'<li><span class="priority">{_e(action.get("priority", ""))}</span>'
            f'<div><strong>{_e(action.get("action", ""))}</strong>'
            f'<p>{_e(action.get("reason", ""))}</p></div></li>'
        )
    return "\n".join(items)


def _counts(store: Any) -> dict[str, Any]:
    return {
        "status": store.status(),
        "actions": store.next_actions()[:8],
        "tasks": store.tasks(),
        "diagnosis": store.data.get("diagnosis") or {},
    }


def render_dashboard(store: Any) -> str:
    data = _counts(store)
    status = data["status"]
    diagnosis = data["diagnosis"]
    review = _load_latest(store, REVIEW_DIR)
    preflight = _load_latest(store, PREFLIGHT_DIR)
    project = status.get("project") or status.get("case_id") or "未命名案件"
    company = status.get("company") or "—"
    product = store.data.get("product", {}).get("name") or "—"
    status_value = status.get("status", "intake")
    status_label, status_tone = STATUS_LABELS.get(status_value, (status_value or "—", "muted"))

    d = status["diagnosis"]
    facts = status["facts"]
    evidence = status["evidence"]
    claims = status["claims"]
    tasks = status["tasks"]
    review_summary = status["review"]
    preflight_summary = status["preflight"]

    cards = "".join(
        [
            _card(
                "判型",
                "已生成" if d.get("has_diagnosis") else "未生成",
                f"{d.get('required_count', 0)} 项需要办理"
                + ("；已过期" if d.get("stale") else ""),
            ),
            _card(
                "事实表",
                f"{facts.get('filled', 0)}/{facts.get('total', 0)}",
                "核心缺失：" + ("、".join(facts.get("missing_core") or []) or "无"),
            ),
            _card(
                "必交证据",
                f"{evidence.get('required_passed', 0)}/{evidence.get('required', 0)}",
                f"共 {evidence.get('total', 0)} 项；已附加 {evidence.get('attached', 0)} 项",
                _pct(evidence.get("required_passed", 0), evidence.get("required", 0)),
            ),
            _card(
                "主张",
                f"{claims.get('proved', 0)}/{claims.get('total', 0)}",
                f"待证 {claims.get('pending', 0)} 项",
                _pct(claims.get("proved", 0), claims.get("total", 0)),
            ),
            _card(
                "材料审查",
                "已运行" if review_summary.get("ran") else "未运行",
                f"阻断 {review_summary.get('blockers', 0)}；警告 {review_summary.get('warnings', 0)}",
            ),
            _card(
                "提交预检",
                PREFLIGHT_RESULT_LABELS.get(
                    preflight_summary.get("result", ""),
                    preflight_summary.get("result") or ("已运行" if preflight_summary.get("ran") else "未运行"),
                ),
                f"阻断 {preflight_summary.get('blockers', 0)}；警告 {preflight_summary.get('warnings', 0)}",
            ),
        ]
    )

    issues_source = (preflight or {}).get("issues") or (review or {}).get("issues") or []
    issue_rows, more_issues = _issue_rows(issues_source)
    total_issues = len(issues_source)
    if more_issues:
        issue_footer = f'<p class="muted small">另有 {more_issues} 条问题未展开；完整清单见 review/latest.md 或 preflight/latest.md。</p>'
    else:
        issue_footer = ""

    diagnosis_rows = _diagnosis_rows(diagnosis)
    task_rows = _task_rows(data["tasks"])
    timeline_rows = _timeline_rows(status.get("timeline") or [])
    action_items = _action_items(data["actions"])
    active_tasks = sum(1 for task in data["tasks"] if task.get("status") != "done")
    done_tasks = sum(1 for task in data["tasks"] if task.get("status") == "done")
    generated_at = now_iso()
    review_time = review_summary.get("generated_at") or "—"
    preflight_time = preflight_summary.get("generated_at") or "—"

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light">
  <title>{_e(project)} · 案小备案件看板</title>
  <style>
    :root {{
      --ink: #16343c;
      --muted: #6f8588;
      --paper: #f6f9f8;
      --card: #ffffff;
      --line: #dce7e4;
      --gold: #d9a24a;
      --red: #b34a4a;
      --green: #2f7d68;
      --amber: #a66a1f;
      --shadow: 0 18px 40px rgba(22, 52, 60, .08);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--paper);
      color: var(--ink);
      font-family: "PingFang SC", "Noto Sans SC", "Source Han Sans SC", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      line-height: 1.6;
    }}
    a {{ color: var(--green); }}
    .page {{ max-width: 1180px; margin: 0 auto; padding: 32px 24px 56px; }}
    .top {{ display: flex; align-items: center; justify-content: space-between; gap: 18px; }}
    .brand {{ display: flex; align-items: center; gap: 12px; }}
    .mark {{
      width: 42px; height: 42px; border-radius: 12px; display: grid; place-items: center;
      background: var(--ink); color: var(--gold); font-weight: 800; font-size: 20px;
    }}
    .brand strong {{ display: block; font-size: 18px; letter-spacing: .08em; }}
    .brand small {{ color: var(--muted); display: block; font-size: 11px; letter-spacing: .12em; }}
    .meta {{ display: flex; align-items: center; flex-wrap: wrap; gap: 10px; color: var(--muted); font-size: 13px; }}
    .badge {{
      display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 12px;
      font-weight: 650; border: 1px solid transparent; white-space: nowrap;
    }}
    .badge.ok {{ background: #e7f4ef; color: #226552; border-color: #c6e3d9; }}
    .badge.warn {{ background: #fbf0dc; color: #8a5716; border-color: #eed7ae; }}
    .badge.danger {{ background: #fbe9e9; color: #923b3b; border-color: #efcaca; }}
    .badge.muted {{ background: #eef3f2; color: #657a7c; border-color: #dce7e4; }}
    .hero {{
      margin-top: 26px; padding: 34px; border-radius: 24px; color: #fff;
      background:
        radial-gradient(circle at 92% 10%, rgba(217, 162, 74, .32), transparent 28%),
        linear-gradient(135deg, #16343c, #244f56);
      box-shadow: var(--shadow);
    }}
    .eyebrow {{ margin: 0 0 8px; font-size: 11px; letter-spacing: .2em; color: #c9dad7; }}
    h1 {{ margin: 0; font-size: clamp(30px, 4vw, 48px); line-height: 1.15; letter-spacing: -.02em; }}
    .sub {{ margin: 10px 0 0; color: #d5e3e0; }}
    .case-id {{
      display: inline-block; margin-top: 10px; color: #b9cdc9; font-size: 12px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace; letter-spacing: .02em;
      overflow-wrap: anywhere;
    }}
    .hero-stats {{ display: flex; flex-wrap: wrap; gap: 28px; margin-top: 28px; }}
    .hero-stat strong {{ display: block; font-size: 25px; line-height: 1.2; }}
    .hero-stat span {{ color: #c9dad7; font-size: 12px; }}
    .cards {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin-top: 22px; }}
    .card {{ background: var(--card); border: 1px solid var(--line); border-radius: 18px; padding: 18px; box-shadow: 0 8px 22px rgba(22, 52, 60, .04); }}
    .card-label {{ color: var(--muted); font-size: 12px; letter-spacing: .06em; }}
    .card-value {{ margin: 6px 0 10px; font-size: 25px; font-weight: 750; letter-spacing: -.02em; }}
    .card-note {{ margin-top: 10px; color: var(--muted); font-size: 12px; min-height: 1.4em; }}
    .progress {{ height: 7px; border-radius: 99px; background: #e8f0ee; overflow: hidden; }}
    .progress span {{ display: block; height: 100%; border-radius: inherit; background: var(--gold); }}
    .grid {{ display: grid; grid-template-columns: minmax(0, 1.55fr) minmax(280px, .85fr); gap: 16px; margin-top: 16px; }}
    .panel {{ background: var(--card); border: 1px solid var(--line); border-radius: 18px; padding: 22px; box-shadow: 0 8px 22px rgba(22, 52, 60, .04); }}
    .panel h2 {{ margin: 0 0 6px; font-size: 19px; }}
    .panel .hint {{ margin: 0 0 16px; color: var(--muted); font-size: 12px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th {{ text-align: left; color: var(--muted); font-size: 11px; letter-spacing: .06em; font-weight: 600; padding: 0 8px 8px; border-bottom: 1px solid var(--line); white-space: nowrap; }}
    td {{ padding: 10px 8px; border-bottom: 1px solid #edf3f1; vertical-align: top; }}
    tr:last-child td {{ border-bottom: 0; }}
    .muted {{ color: var(--muted); }}
    .small {{ font-size: 12px; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; }}
    .reason {{ color: #40585c; }}
    .empty {{ color: var(--muted); text-align: center; padding: 22px 10px; }}
    .actions {{ list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; }}
    .actions li {{ display: flex; gap: 10px; align-items: flex-start; }}
    .priority {{ flex: 0 0 auto; margin-top: 1px; padding: 2px 7px; border-radius: 6px; background: var(--ink); color: #fff; font-size: 11px; font-weight: 700; }}
    .actions p {{ margin: 2px 0 0; color: var(--muted); font-size: 12px; }}
    .wide {{ margin-top: 16px; }}
    .footer {{ margin-top: 26px; color: var(--muted); font-size: 11px; border-top: 1px solid var(--line); padding-top: 14px; }}
    .footer p {{ margin: 4px 0; }}
    @media (max-width: 860px) {{
      .cards {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .grid {{ grid-template-columns: 1fr; }}
      .hero {{ padding: 26px; }}
    }}
    @media (max-width: 560px) {{
      .page {{ padding: 18px 12px 36px; }}
      .cards {{ grid-template-columns: 1fr; }}
      .top {{ align-items: flex-start; flex-direction: column; }}
      .hero-stats {{ gap: 18px; }}
      table {{ font-size: 12px; }}
    }}
    @media print {{
      body {{ background: #fff; }}
      .page {{ max-width: none; padding: 0; }}
      .hero, .card, .panel {{ box-shadow: none; }}
      .panel, .card {{ break-inside: avoid; }}
    }}
  </style>
</head>
<body>
  <main class="page">
    <header class="top">
      <div class="brand">
        <div class="mark">备</div>
        <div><strong>案小备</strong><small>自助申报 · 本地案件</small></div>
      </div>
      <div class="meta">
        <span class="badge {status_tone}">{_e(status_label)}</span>
        <span>更新于 {_e((status.get("updated_at") or "—")[:16].replace("T", " "))}</span>
      </div>
    </header>

    <section class="hero">
      <p class="eyebrow">CASE DASHBOARD / 申报案件看板</p>
      <h1>{_e(project)}</h1>
      <p class="sub">{_e(company)} · 产品：{_e(product)}</p>
      <span class="case-id">案件编号 {_e(status.get("case_id") or "—")}</span>
      <div class="hero-stats">
        <div class="hero-stat"><strong>{d.get("required_count", 0)}</strong><span>需要办理事项</span></div>
        <div class="hero-stat"><strong>{evidence.get("required_passed", 0)}/{evidence.get("required", 0)}</strong><span>必交证据通过</span></div>
        <div class="hero-stat"><strong>{total_issues}</strong><span>待处理问题</span></div>
      </div>
    </section>

    <section class="cards">
      {cards}
    </section>

    <section class="grid">
      <div class="panel">
        <h2>判型路径</h2>
        <p class="hint">确定性规则输出；置信度和依据随报告保存。</p>
        <table>
          <thead><tr><th>事项与理由</th><th>结论</th><th>置信度</th><th>受理方 / 依据</th></tr></thead>
          <tbody>{diagnosis_rows}</tbody>
        </table>
      </div>
      <div class="panel">
        <h2>下一步</h2>
        <p class="hint">按优先级排序，来自案件状态和未完成任务。</p>
        <ul class="actions">{action_items}</ul>
      </div>
    </section>

    <section class="panel wide">
      <h2>阻断与警告</h2>
      <p class="hint">优先展示提交预检结果；未预检时展示最近一次材料审查。共 {total_issues} 条。</p>
      <table>
        <thead><tr><th>级别</th><th>位置</th><th>问题</th><th>建议</th></tr></thead>
        <tbody>{issue_rows}</tbody>
      </table>
      {issue_footer}
    </section>

    <section class="panel wide">
      <h2>任务</h2>
      <p class="hint">未完成 {active_tasks} 项；已完成 {done_tasks} 项。用 <span class="mono">anxiaobei task set</span> 推进。</p>
      <table>
        <thead><tr><th>ID</th><th>优先级</th><th>状态</th><th>负责人</th><th>任务</th></tr></thead>
        <tbody>{task_rows}</tbody>
      </table>
    </section>

    <section class="panel wide">
      <h2>最近事件</h2>
      <p class="hint">状态变更、判型、证据附加、审查和预检都会写入时间线；完整记录见 <span class="mono">anxiaobei timeline</span>。</p>
      <table>
        <thead><tr><th>时间</th><th>类型</th><th>事件</th></tr></thead></thead>
        <tbody>{timeline_rows}</tbody>
      </table>
    </section>

    <footer class="footer">
      <p>本页由案小备 v{_e(__version__)} 在本地生成；数据来自 case.json、diagnosis.json、evidence.csv、claims.csv、review/latest.json、preflight/latest.json。</p>
      <p>材料审查时间：{_e(review_time)} · 提交预检时间：{_e(preflight_time)} · 看板生成时间：{_e(generated_at)}</p>
      <p>预检通过只表示结构、证据、事实和文件完整性未发现阻断，不保证审核通过；工具不自动提交、不自动盖章。</p>
    </footer>
  </main>
</body>
</html>
"""


def write_dashboard(store: Any, output: Path | None = None) -> Path:
    path = output or (store.base / "dashboard.html")
    atomic_write(path, render_dashboard(store))
    return path
