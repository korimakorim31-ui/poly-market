# Architecture

This repository is a phased football research system. The running free stack
uses Polymarket public APIs plus the Telegram Bot API only. Paid football web
APIs are disabled and not faked.

## What already existed

The workspace was `C:\Users\DELL` (home directory). There was no existing
Polymarket football project, no git repo for this work, and Docker was not on
`PATH`. A new project was created at `C:\Users\DELL\polymarket-football-bot`.

## Official APIs used (not invented)

| Service | Base URL | Auth for reads | Used for |
| --- | --- | --- | --- |
| Gamma | `https://gamma-api.polymarket.com` | none | sports, tags, events, markets |
| CLOB | `https://clob.polymarket.com` | none | `/ok`, `/book`, `/prices-history` |
| Telegram | `https://api.telegram.org/bot<token>` | bot token | `getMe`, `sendMessage`, `editMessageText` |

Documented endpoints actually implemented:

- `GET /sports`
- `GET /tags/slug/{slug}`
- `GET /events` (offset pagination, `tag_id`, `game_id`)
- `GET /events/{id}`
- `GET /events/slug/{slug}`
- `GET /book?token_id=`
- `GET /ok`
- `GET /markets/{id}`
- Telegram `getMe`, `sendMessage`, `editMessageText`

Soccer is **not** American football. Official tag:

- `GET /tags/slug/soccer` → `{ "id": "100350", "label": "Soccer" }`

A league is soccer when its `/sports` `tags` field contains `100350`. NFL/CFL/UFL
do not have that tag and are ignored.

A Polymarket **match** is an event with `gameId`. Award/futures events (Ballon
d'Or, Golden Boot) stay soccer-tagged but are skipped as matches.

Companion events for one game share `gameId` and use slug suffixes documented by
Polymarket (`-more-markets`, `-halftime-result`, `-exact-score`, …).

## Runtime layers

```
FastAPI (health, matches, markets)
        │
        ▼
workers/polymarket_worker
        │
        ├─ GammaClient  → official catalogue
        ├─ ClobClient   → official order books
        ├─ discovery    → domain objects
        └─ persist      → PostgreSQL
                 Redis  → cache + discovery lock only
```

The rest of the app never depends on raw Gamma/CLOB JSON. Parsers emit
`DiscoveredMatch`, `FootballMarket`, and `OrderBookSnapshot`.

## Data rules

- Missing prices, books, teams, or lines stay `null` and are flagged.
- Price rows are append-only snapshots. Market metadata may be upserted.
- `endDate` is stored as `scheduled_end_at`. It is **not** claimed to be kickoff.
  A date parsed from the slug is stored separately as `slug_date`.
- Secrets live in `.env` only and are redacted from structured logs.

## Later phases (not built)

- Phase 3: Telegram publish + edit
- Phase 4: football data provider interface implementations
- Phase 5+: models, ensemble, settlement, dashboard
