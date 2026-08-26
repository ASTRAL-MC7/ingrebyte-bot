# VLLPrem Telegram Bot

Channel-gate bot with an admin panel. Built with **aiogram 3** (Python), deployed on **Render** as a web service, using **Neon Postgres** for storage.

## Files

- `main.py` — bot logic, handlers, webhook server
- `db.py` — Postgres connection + queries
- `requirements.txt` — pinned dependencies
- `.env.example` — list of required environment variables

## 1. Create the bot

1. Talk to [@BotFather](https://t.me/BotFather), create a bot, copy the token.
2. Add your bot as an **admin** of `@VLLPrem` (needed so it can check membership).

## 2. Set up Neon

1. Create a project at [neon.tech](https://neon.tech).
2. Copy the connection string (looks like `postgresql://user:pass@host/dbname?sslmode=require`).
3. No manual table setup needed — `db.py` creates the `users` table automatically on startup.

## 3. Deploy to Render

1. Push this folder to a GitHub repo.
2. In Render: **New → Web Service** → connect the repo.
3. Settings:
   - **Build command:** `pip install -r requirements.txt`
   - **Start command:** `python main.py`
   - **Instance type:** Free or Starter is fine to begin with.
4. Add environment variables (Render dashboard → Environment):

   | Key | Value |
   |---|---|
   | `BOT_TOKEN` | token from BotFather |
   | `DATABASE_URL` | your Neon connection string |
   | `ADMIN_ID` | `5523761749` |
   | `CHANNEL_USERNAME` | `@VLLPrem` |
   | `CHANNEL_LINK` | `https://t.me/VLLPrem` |
   | `GAME_URL` | placeholder for now, update once the game is built |

   Render sets `RENDER_EXTERNAL_URL` and `PORT` automatically — don't set these yourself.

5. Deploy. On startup the bot automatically registers its webhook at
   `https://<your-render-url>/webhook/<BOT_TOKEN>`.

## 4. Test it

- Send `/start` to the bot in Telegram.
- You should see the "Qo'shilish" / "Tekshirish" flow.
- After confirming subscription, you should see "O'ynash" (opens `GAME_URL` as a Telegram Web App — currently a placeholder).
- As the admin (`5523761749`), try `/users` and `/message hello everyone`.

## Notes / things to swap in later

- **`GAME_URL`** is a placeholder (`https://example.com`) until the 2048 game is built. Once it's hosted (e.g. as a static site), just update the env var — no code change needed.
- Web App buttons require the URL to be served over **HTTPS**.
- Broadcasts (`/message`) pause briefly every 25 messages to stay well under Telegram's rate limits; for very large user bases this can be tuned in `main.py`.
