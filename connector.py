"""Sprites connector client — GitHub through the Fly.io gateway.

Hack-mas requirement: at least one Sprites connector, key stays off the Sprite.

How it works (per https://docs.fly.io/sprites/sprites-2/connectors and
https://docs.fly.io/sprites/concepts/connectors):
  1. Discover at runtime:  sprite-env connectors find github --json
     - match == "connected"  -> connector.gateway_base_url is usable
     - match == "restricted" -> policy denies this Sprite; surface next_step
     - match == "available"  -> org has not set it up; surface next_step/setup link
  2. Call gateway_base_url + path with NO Authorization header.
     The gateway identifies the calling Sprite, checks the access policy,
     and attaches the stored credential itself.
     Sprites 2 gateway: http://sprite.internal/v1/gateway/github/<connection_id>/...
     Sprites 1 gateway: https://api.sprites.dev/v1/gateway/github/<connection_id>/...
     (The exact base URL is discovered, never hardcoded with a connection id.)

Local development: set GITHUB_GATEWAY_BASE_URL to a gateway-shaped endpoint
(URL only, still no key). Without it and without sprite-env, status is
"unavailable" and the agent runs on local data only — it never asks for,
reads, or stores a GitHub token.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import urllib.error
import urllib.request

PROVIDER = "github"
TIMEOUT = 10


def discover(provider: str = PROVIDER) -> dict:
    """Return {match, gateway_base_url, next_step, source}. Never raises."""
    override = os.environ.get("GITHUB_GATEWAY_BASE_URL", "").strip()
    if override:
        return {
            "match": "connected",
            "gateway_base_url": override.rstrip("/"),
            "next_step": "Using GITHUB_GATEWAY_BASE_URL override (local dev).",
            "source": "env-override",
        }
    exe = shutil.which("sprite-env")
    if not exe:
        return {
            "match": "unavailable",
            "gateway_base_url": None,
            "next_step": (
                "sprite-env not found (not running on a Sprite). "
                "On the Sprite: add GitHub in Fly dashboard > organization > "
                "Connectors > Add connection > GitHub, grant this Sprite access "
                "(name prefix or label), then re-check."
            ),
            "source": "local",
        }
    try:
        proc = subprocess.run(
            [exe, "connectors", "find", provider, "--json"],
            capture_output=True, text=True, timeout=TIMEOUT,
        )
        data = json.loads(proc.stdout or "{}")
    except Exception as exc:  # discovery must never crash the agent
        return {
            "match": "unavailable",
            "gateway_base_url": None,
            "next_step": f"connector discovery failed: {exc}",
            "source": "sprite-env",
        }
    connector = data.get("connector") or {}
    return {
        "match": data.get("match", "none"),
        "gateway_base_url": connector.get("gateway_base_url"),
        "next_step": data.get("next_step", ""),
        "source": "sprite-env",
        # connection ids / manage URLs are deliberately not exposed to the UI
    }


def gateway_get(path: str) -> dict:
    """GET a GitHub API path through the connector gateway. No auth header."""
    info = discover()
    if info["match"] != "connected" or not info["gateway_base_url"]:
        return {"ok": False, "status": None, "connector": _public(info), "data": None}
    url = info["gateway_base_url"] + "/" + path.lstrip("/")
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/vnd.github+json",
                 "User-Agent": "senter-deadline-hackmas"},
        # NOTE: deliberately no Authorization header — gateway adds credential.
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return {"ok": True, "status": resp.status,
                    "connector": _public(info),
                    "data": json.loads(resp.read().decode("utf-8", "replace"))}
    except urllib.error.HTTPError as exc:
        return {"ok": False, "status": exc.code,
                "connector": _public(info), "data": None}
    except Exception as exc:
        return {"ok": False, "status": None, "connector": _public(info),
                "data": None, "error": str(exc)}


def _public(info: dict) -> dict:
    """UI-safe connector status (no gateway URL / connection id leaked)."""
    return {"provider": PROVIDER, "match": info["match"],
            "source": info["source"], "next_step": info["next_step"]}


def github_pulse() -> dict:
    """Live evidence for the demo: GET /user and GET /user/repos via connector."""
    user = gateway_get("/user")
    if not user["ok"]:
        return {"connected": False, "connector": user["connector"],
                "user_status": user["status"], "repos_status": None,
                "login": None, "repos": []}
    repos = gateway_get("/user/repos?sort=updated&per_page=10")
    repo_list = []
    if repos["ok"] and isinstance(repos["data"], list):
        for r in repos["data"]:
            repo_list.append({
                "name": r.get("full_name"),
                "pushed_at": r.get("pushed_at"),
                "open_issues": r.get("open_issues_count"),
                "stars": r.get("stargazers_count"),
            })
    return {
        "connected": True,
        "connector": user["connector"],
        "user_status": user["status"],
        "repos_status": repos["status"],
        "login": (user["data"] or {}).get("login"),
        "public_repos": (user["data"] or {}).get("public_repos"),
        "repos": repo_list,
    }
