# Polymarket Football Bot (free mode)

Uses only **free public Polymarket APIs** and **your Telegram bot**.

No paid football data API. No bookmaker API. No web dashboard required.

```
Polymarket (free)
  → soccer matches + goal markets
  → one prediction per match
  → Telegram channel
  → after Polymarket resolves the market, the same message is edited WON/LOST
```

This does **not** promise accuracy. Confidence is computed from Polymarket
prices, liquidity, spread, and a Poisson consistency check. It is not an
independent xG/injury model.

## What you need

1. A Telegram bot token from [@BotFather](https://t.me/BotFather)
2. A chat id (your user id, group id, or channel id)
3. The bot added to that chat, with permission to post (and edit) messages

That is the only secret.

## Setup

```powershell
cd "D:\Poly market"
.\.venv\Scripts\Activate.ps1
copy .env.example .env
```

Edit `.env`:

```
TELEGRAM_BOT_TOKEN=123456:ABC-your-token
TELEGRAM_CHAT_ID=-1001234567890
```

How to get `TELEGRAM_CHAT_ID`:

- DM `@userinfobot` for your personal id, or
- Add the bot to the channel, post once, then open
  `https://api.telegram.org/bot<TOKEN>/getUpdates` and read `chat.id`

## Run

Discover matches, pick **one** market per match, send Telegram:

```powershell
python -m app.workers.pipeline --publish
```

Later, settle resolved Polymarket markets and edit the original messages:

```powershell
python -m app.workers.pipeline --settle
```

Both in one pass:

```powershell
python -m app.workers.pipeline --once
```

SQLite is the default database (`data/polymarket_football.db`). Postgres and
Redis are optional.

## Public Telegram format

```
⚽ Manchester City vs Arsenal

 Over 2.5 Goals
 Confidence: 8.9/10
```

After Polymarket resolves that market:

```
⚽ Manchester City vs Arsenal

 Over 2.5 Goals
 Confidence: 8.9/10
✅ WON
```

If the final score is not available from a free source, the bot does **not**
invent `3–1`. It only adds WON/LOST.

## Tests

```powershell
pytest
ruff check app tests
mypy
```
