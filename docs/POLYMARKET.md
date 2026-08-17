# Polymarket integration notes

Sources:

- https://docs.polymarket.com/developers/gamma-markets-api/overview
- https://docs.polymarket.com/market-data/discover-markets
- https://docs.polymarket.com/market-data/prices-order-books
- https://docs.polymarket.com/api-reference/rate-limits
- Live probes of Gamma + CLOB on 2026-08-17

## Soccer discovery flow

1. Resolve soccer tag: `GET /tags/slug/soccer`
2. List soccer leagues: `GET /sports` filtered by tag `100350`
3. Page events: `GET /events?tag_id=100350&active=true&closed=false&limit=100&offset=N`
4. Keep events that have `gameId`
5. For each `gameId`, collect companions: `GET /events?game_id={id}`
6. Parse markets from official `sportsMarketType` when present
7. Optionally fetch `GET https://clob.polymarket.com/book?token_id=`

## Market types observed on soccer matches

| sportsMarketType | Meaning | Typical outcomes |
| --- | --- | --- |
| `moneyline` | home / draw / away | Yes/No per market |
| `totals` | match goals O/U | Over / Under + `line` |
| `both_teams_to_score` | BTTS | Yes / No |
| `spreads` | handicap | team names + `line` |
| `first_half_totals` | 1H O/U | Over / Under (when present) |
| `soccer_team_totals` | team goals | Over / Under (when present) |

Not every match exposes every type. The collector stores whatever Gamma returns.

## Rate limits (Cloudflare, official)

- Gamma general: 4000 / 10s
- Gamma `/events`: 500 / 10s
- CLOB `/book`: 1500 / 10s

The client defaults to 8 requests/second with retry, exponential backoff, and a
circuit breaker. 404s are not retried.

## Auth

Gamma catalogue and CLOB read endpoints do not require `POLYMARKET_API_KEY`.
The variable is reserved for a later authenticated integration and must stay in
`.env`.
