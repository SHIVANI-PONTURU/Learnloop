"""Observability views over a session trace: terminal and standalone HTML.

Both render the same turn-by-turn record and surface the causal links, so a reader
can follow what caused what. The HTML export is self-contained (inline CSS, no
external dependencies) — convenient for reading and for dissertation screenshots.
"""
from __future__ import annotations

import html as _html

from .event import TraceEvent
from .replay import summarize_event

_ACTOR_COLOR = {
    "learner": "#2563eb",
    "tutor": "#16a34a",
    "runner": "#b45309",
    "system": "#6b7280",
}


def render_terminal(events: list[TraceEvent]) -> str:
    if not events:
        return "(no events)"
    sid = events[0].session_id
    lines = [f"Session {sid} - {len(events)} events", "=" * 72]
    for ev in events:
        link = f"  (<- {ev.caused_by})" if ev.caused_by else ""
        lines.append(
            f"{ev.id}  {ev.actor:<8} {ev.type:<16} {summarize_event(ev)}{link}"
        )
    return "\n".join(lines)


def _detail_html(ev: TraceEvent) -> str:
    """Full payload text for message/code/output events, as <pre> blocks."""
    out = ""
    for key in ("text", "code", "stdout", "stderr"):
        val = ev.payload.get(key)
        if val:
            out += f"<pre>{_html.escape(str(val))}</pre>"
    return out


def render_html(events: list[TraceEvent], session_id: str | None = None) -> str:
    sid = session_id or (events[0].session_id if events else "unknown")
    rows = []
    for ev in events:
        color = _ACTOR_COLOR.get(ev.actor, "#6b7280")
        link = (
            f'<a href="#{_html.escape(ev.caused_by)}">{_html.escape(ev.caused_by)}</a>'
            if ev.caused_by
            else "—"
        )
        rows.append(
            f'<tr id="{_html.escape(ev.id)}">'
            f'<td class="id">{_html.escape(ev.id)}</td>'
            f'<td class="ts">{_html.escape(ev.ts)}</td>'
            f'<td><span class="actor" style="color:{color}">{_html.escape(ev.actor)}</span></td>'
            f'<td class="type">{_html.escape(ev.type)}</td>'
            f"<td>{_html.escape(summarize_event(ev))}{_detail_html(ev)}</td>"
            f'<td class="link">{link}</td>'
            f"</tr>"
        )
    body = "\n".join(rows)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>LearnLoop trace {_html.escape(sid)}</title>
<style>
 body{{font-family:system-ui,'Segoe UI',Arial,sans-serif;margin:2rem;color:#111;background:#fff}}
 h1{{font-size:1.15rem}}
 table{{border-collapse:collapse;width:100%;font-size:0.9rem}}
 th,td{{border-bottom:1px solid #eee;padding:6px 10px;vertical-align:top;text-align:left}}
 .id{{font-family:monospace;color:#999}} .ts{{color:#999;white-space:nowrap}}
 .type{{font-family:monospace}} .actor{{font-weight:600}}
 .link a{{font-family:monospace;color:#999}}
 pre{{background:#f6f8fa;padding:8px;border-radius:6px;white-space:pre-wrap;margin:6px 0 0;font-size:0.85rem}}
</style></head>
<body>
<h1>LearnLoop trace &mdash; {_html.escape(sid)} ({len(events)} events)</h1>
<table>
<tr><th>id</th><th>time</th><th>actor</th><th>type</th><th>event</th><th>caused by</th></tr>
{body}
</table>
</body></html>"""
