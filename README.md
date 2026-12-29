# 🧶🔦 Senter Deadline

**A personal agent that lives on a Fly.io Sprite, built for Hack-mas 2026**
(Dec 26, 2026 – Jan 1, 2027). *Senter* is Indonesian for flashlight: it
shines on the one deadline that matters today and picks a single next move
for its human in Trenggalek, Indonesia (Asia/Jakarta).

## What it does

1. **Persistent deadlines on the Sprite disk** — tasks survive sleep and
   restart, which is exactly what a Sprite is for. Add tasks via
   `POST /api/tasks`, read the brief at `GET /api/brief`.
2. **Urgency scoring** — every task is scored by value × deadline pressure
   (OVERDUE / today / soon / later); the brief leads with one next move,
   not a wall of dashboards.
3. **GitHub pulse through a Sprites connector** — `GET /user` and
   `GET /user/repos` through the connector gateway. The credential stays
   in the Fly organization and **never enters the Sprite**; this code
   sends **no `Authorization` header** and reads no token from the
   environment (a unit test enforces both).
4. **Honest offline mode** — before the connector is connected it runs on
   local data and the UI says `connector: unavailable/available/restricted`
   with the exact next step, instead of pretending to be live.
5. **Secret audit** — `python3 app.py audit` (also `GET /api/audit`) scans
   the codebase for secret-like strings.

The interface wears a gloriously ugly sweater (repeating red/green/gold
stripes, dashed gold border) — Grand Prize ambition, Ugliest Sweater heart.

## Hack-mas requirements

| Requirement (https://fly.io/hackmas/) | How this project meets it |
|---|---|
| Personal agent on a Sprite | `app.py` runs as the Sprite `http` service on port 8080, state on disk |
| ≥1 Sprites connector | GitHub connector via `connector.py` (discovery + gateway, no key on box) |
| Built during Hack-mas | Built Dec 29, 2026 |
| Code link + demo + description before midnight PST, Fri Jan 1, 2027 | See `SUBMISSION.md` |
| Share on X/Bluesky/LinkedIn/Reddit, tag @flydotio | Draft post in `SUBMISSION.md` |

Prizes: Grand $2,500 · Second $1,500 · Ugliest Sweater $1,000 ·
partner prizes (Box $1,500, Pinecone AirPods Pro 3, WorkOS, Deepgram) ·
stickers for top 100. Announced Jan 4–7, 2027 by email.
Indonesia is **not** on the excluded-jurisdictions list on the official page.

## Connector architecture

Per https://docs.fly.io/sprites/sprites-2/connectors :

```
agent (Sprite) ── sprite-env connectors find github --json ──► match?
  connected ─► GET {gateway_base_url}/user        (no Authorization header)
               gateway identifies Sprite, checks policy, attaches credential
  restricted/available ─► UI shows next_step verbatim, agent keeps working locally
```

Sprites 2 gateway: `http://sprite.internal/v1/gateway/github/<connection_id>/…`
Sprites 1 gateway: `https://api.sprites.dev/v1/gateway/github/<connection_id>/…`
The base URL is **discovered at runtime**, never hardcoded.

## Run locally

```bash
python3 app.py seed     # fictional demo tasks
python3 app.py serve    # http://localhost:8080
python3 app.py brief    # terminal brief
python3 app.py audit    # secret scan
python3 -m unittest discover -s tests
```

Python 3 standard library only — no pip installs, no LLM API key, $0
beyond Fly compute.

## Run on a Sprite

Prerequisite: Fly.io account (see `REGISTRASI-PARENT.md` — **stop if a
card is requested**; the $1 welcome credit needs no card, the Free plan's
$5/month starts only after adding one: https://fly.io/pricing).

1. Dashboard → your organization → **Connectors → Add connection → GitHub**,
   approve OAuth.
2. Connector detail → **Access Configuration**: grant this Sprite
   (name prefix `senter-deadline` or a label) and Save. Deny-by-default:
   skipping this leaves the agent locked out.
3. `scripts/deploy-sprite.sh <org-slug> senter-deadline`
4. Inside the Sprite: `sprite-env connectors find github --json`
   (expect `match: connected`), then register the service (script prints
   the exact commands).
5. Make the demo public, open the Sprite URL, confirm the badge reads
   LIVE with `GET /user → 200` and `GET /user/repos → 200`.

## Configuration

| Env | Default | Meaning |
|---|---|---|
| `PORT` | `8080` | HTTP port (Sprite URL serves 8080) |
| `SENTER_DATA` | `data/tasks.json` | Persistent task file |
| `GITHUB_GATEWAY_BASE_URL` | — | Local-dev gateway override (URL only, no key) |

MIT. Made for Hack-mas 2026.
