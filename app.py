#!/usr/bin/env python3
"""Senter Deadline — a personal agent that lives on a Fly.io Sprite.

Built for Fly.io Hack-mas 2026 (Dec 26, 2026 – Jan 1, 2027).
Grand Prize target, Ugliest Sweater interface as a bonus.

What it does for its one human ("bos", Asia/Jakarta):
  - Keeps a persistent task/deadline list on the Sprite disk (survives
    sleep/restart — that persistence is the point of a Sprite).
  - Scores every deadline by urgency and picks ONE next move, so the
    morning brief is a decision, not a dashboard.
  - Reads GitHub (user + recently pushed repos) through a Sprites
    connector: the credential stays in the Fly organization and never
    enters the Sprite; this code sends no Authorization header.
  - Works fully offline/locally with seeded demo tasks when no connector
    is connected yet, and says so honestly in the UI.

Python 3 standard library only. No pip installs, no API keys on the box.
Run:  python3 app.py serve        # http://localhost:8080
      python3 app.py brief        # morning brief in the terminal
      python3 app.py seed         # fictional demo tasks
      python3 app.py audit        # scan this folder for secret-like strings
"""
from __future__ import annotations

import html
import json
import os
import re
import sys
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import connector

BASE = Path(__file__).resolve().parent
DATA_FILE = Path(os.environ.get("SENTER_DATA", BASE / "data" / "tasks.json"))
PORT = int(os.environ.get("PORT", "8080"))
WIB = timezone(timedelta(hours=7))  # Asia/Jakarta, no DST


# ---------------------------------------------------------------- tasks
def load_tasks() -> list[dict]:
    if DATA_FILE.exists():
        try:
            return json.loads(DATA_FILE.read_text())
        except Exception:
            return []
    return []


def save_tasks(tasks: list[dict]) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(json.dumps(tasks, indent=2, ensure_ascii=False))


def seed() -> list[dict]:
    now = datetime.now(WIB)
    demo = [
        {"title": "Submit Hack-mas entry (code + demo + description)",
         "deadline": "2027-01-01T12:00:00+07:00", "value": 2500, "done": False},
        {"title": "Post demo on X and tag @flydotio",
         "deadline": (now + timedelta(days=1)).isoformat(), "value": 100, "done": False},
        {"title": "Review GitHub repos pushed this week",
         "deadline": (now + timedelta(days=3)).isoformat(), "value": 50, "done": False},
        {"title": "Water the plants (agent cannot do this one)",
         "deadline": (now + timedelta(hours=6)).isoformat(), "value": 1, "done": False},
    ]
    save_tasks(demo)
    return demo


def urgency(task: dict, now: datetime) -> dict:
    """Score = value weighted by how close (or past) the deadline is."""
    try:
        dl = datetime.fromisoformat(task["deadline"])
    except Exception:
        dl = now + timedelta(days=365)
    hours = (dl - now).total_seconds() / 3600
    value = float(task.get("value", 1))
    if task.get("done"):
        return {"hours_left": round(hours, 1), "score": 0, "band": "done"}
    if hours < 0:
        band, weight = "OVERDUE", 10
    elif hours <= 24:
        band, weight = "today", 5
    elif hours <= 72:
        band, weight = "soon", 2
    else:
        band, weight = "later", 1
    return {"hours_left": round(hours, 1),
            "score": round(value * weight / max(hours, 1) ** 0.5, 2),
            "band": band}


def brief(now: datetime | None = None) -> dict:
    now = now or datetime.now(WIB)
    tasks = load_tasks() or seed()
    scored = [{**t, **urgency(t, now)} for t in tasks]
    scored.sort(key=lambda t: t["score"], reverse=True)
    open_tasks = [t for t in scored if not t.get("done")]
    nxt = open_tasks[0] if open_tasks else None
    return {
        "generated_at_wib": now.isoformat(),
        "open_count": len(open_tasks),
        "overdue_count": sum(1 for t in open_tasks if t["band"] == "OVERDUE"),
        "next_move": (f"{nxt['title']} — {nxt['hours_left']}h left, "
                      f"band={nxt['band']}, score={nxt['score']}") if nxt else "All clear.",
        "tasks": scored,
        "github": connector.github_pulse(),
    }


# ---------------------------------------------------------------- audit
SECRET_RE = re.compile(
    r"(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,}|"
    r"AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----)")


def audit() -> dict:
    hits = []
    for p in BASE.rglob("*"):
        if p.is_file() and p.suffix in {".py", ".md", ".sh", ".json", ".txt"} \
                and "data" not in p.parts:
            if SECRET_RE.search(p.read_text(errors="ignore")):
                hits.append(str(p.relative_to(BASE)))
    env_hits = [k for k in os.environ
                if re.search(r"(TOKEN|SECRET|API_KEY|PASSWORD)", k)]
    return {"secret_like_strings_in_code": hits,
            "secret_like_env_names": env_hits,
            "clean": not hits}


# ---------------------------------------------------------------- web UI
def render(b: dict) -> str:
    gh = b["github"]
    gh_html = (
        f"<p class=live>LIVE via Sprites connector — GitHub "
        f"@{html.escape(str(gh['login']))}, GET /user → {gh['user_status']}, "
        f"GET /user/repos → {gh['repos_status']}</p><ul>"
        + "".join(f"<li>{html.escape(str(r['name']))} · pushed "
                  f"{html.escape(str(r['pushed_at']))} · "
                  f"{r['open_issues']} open issues</li>" for r in gh["repos"])
        + "</ul>"
    ) if gh["connected"] else (
        f"<p class=off>GitHub connector: {html.escape(gh['connector']['match'])}"
        f" — {html.escape(gh['connector']['next_step'])}</p>")
    rows = "".join(
        f"<tr><td>{html.escape(t['band'])}</td><td>{html.escape(t['title'])}</td>"
        f"<td>{t['hours_left']}h</td><td>{t['score']}</td></tr>"
        for t in b["tasks"])
    return f"""<!doctype html><html lang=en><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>Senter Deadline — Hack-mas 2026</title><style>
body{{font-family:ui-monospace,monospace;margin:0;padding:24px;color:#fff;
background:repeating-linear-gradient(45deg,#7a1020 0 28px,#0d5c2e 28px 56px,#f4d35e 56px 64px)}}
.card{{max-width:820px;margin:auto;background:#111d;border:6px dashed #f4d35e;
border-radius:24px;padding:28px}}h1{{margin:0 0 4px}}.live{{color:#7CFC98}}
.off{{color:#ffd166}}table{{width:100%;border-collapse:collapse}}
td,th{{border-bottom:1px solid #fff3;padding:8px;text-align:left}}
.next{{font-size:1.25rem;background:#f4d35e;color:#111;padding:14px;border-radius:12px}}
</style></head><body><div class=card>
<h1>🧶🔦 Senter Deadline</h1>
<p>Personal agent on a Fly.io Sprite · Hack-mas 2026 · key never enters the Sprite</p>
<p class=next>Next move: {html.escape(b['next_move'])}</p>
<p>{b['open_count']} open · {b['overdue_count']} overdue · {html.escape(b['generated_at_wib'])}</p>
<table><tr><th>Band</th><th>Task</th><th>Left</th><th>Score</th></tr>{rows}</table>
<h2>GitHub pulse (Sprites connector)</h2>{gh_html}
<p>API: <a href=/api/brief style=color:#7CFC98>/api/brief</a> ·
<a href=/api/connectors style=color:#7CFC98>/api/connectors</a> ·
<a href=/health style=color:#7CFC98>/health</a></p>
</div></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        raw = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            self._send(200, render(brief()), "text/html; charset=utf-8")
        elif path == "/api/brief":
            self._send(200, json.dumps(brief(), indent=2))
        elif path == "/api/tasks":
            self._send(200, json.dumps(load_tasks(), indent=2))
        elif path == "/api/connectors":
            info = connector.discover()
            self._send(200, json.dumps(connector._public(info), indent=2))
        elif path == "/api/github":
            self._send(200, json.dumps(connector.github_pulse(), indent=2))
        elif path == "/api/audit":
            self._send(200, json.dumps(audit(), indent=2))
        elif path == "/health":
            self._send(200, json.dumps({"ok": True, "agent": "senter-deadline"}))
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def do_POST(self):
        if urlparse(self.path).path != "/api/tasks":
            return self._send(404, json.dumps({"error": "not found"}))
        try:
            length = int(self.headers.get("Content-Length", 0))
            item = json.loads(self.rfile.read(length) or b"{}")
            title, deadline = str(item["title"])[:200], str(item["deadline"])
            datetime.fromisoformat(deadline)  # validate
        except Exception as exc:
            return self._send(400, json.dumps({"error": f"bad task: {exc}"}))
        tasks = load_tasks()
        tasks.append({"title": title, "deadline": deadline,
                      "value": float(item.get("value", 1)), "done": False})
        save_tasks(tasks)
        self._send(201, json.dumps({"added": title, "count": len(tasks)}))

    def log_message(self, *args):  # quiet
        pass


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "serve"
    if cmd == "seed":
        print(json.dumps(seed(), indent=2))
    elif cmd == "brief":
        b = brief()
        print(f"Next move: {b['next_move']}")
        print(f"Open {b['open_count']} · overdue {b['overdue_count']} · "
              f"GitHub connector: {b['github']['connector']['match']}")
    elif cmd == "audit":
        print(json.dumps(audit(), indent=2))
    elif cmd == "serve":
        if not load_tasks():
            seed()
        print(f"Senter Deadline on http://0.0.0.0:{PORT}")
        ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
