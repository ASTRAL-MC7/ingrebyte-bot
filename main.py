import asyncio
import logging
import os
import time

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatMemberStatus, ParseMode
from aiogram.filters import CommandStart, Command, CommandObject
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    WebAppInfo,
)
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from aiohttp import web

import db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Config (all from environment variables — set these in Render's dashboard)
# ---------------------------------------------------------------------------
BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "5523761749"))
CHANNEL_USERNAME = os.getenv("CHANNEL_USERNAME", "@ingrebyte")  # used for API calls
CHANNEL_LINK = os.getenv("CHANNEL_LINK", "https://t.me/Ingrebyte")  # used for the button
GAME_URL = os.getenv("GAME_URL", "https://example.com")  # placeholder until game is built

# Render sets this automatically to your service's public URL, e.g. https://your-app.onrender.com
RENDER_EXTERNAL_URL = os.getenv("RENDER_EXTERNAL_URL")
WEBHOOK_PATH = f"/webhook/{BOT_TOKEN}"
WEBHOOK_URL = f"{RENDER_EXTERNAL_URL}{WEBHOOK_PATH}" if RENDER_EXTERNAL_URL else None

PORT = int(os.getenv("PORT", "10000"))

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable is not set.")

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()


# ---------------------------------------------------------------------------
# Keyboards
# ---------------------------------------------------------------------------
def subscribe_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Qo'shilish", url=CHANNEL_LINK)],
            [InlineKeyboardButton(text="Tekshirish", callback_data="check_sub")],
        ]
    )


def play_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="O'ynash", web_app=WebAppInfo(url=GAME_URL))]
        ]
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
# Short-lived in-memory cache for subscription checks.
# Avoids hitting the Telegram API on every /start and every "Tekshirish" tap
# for the same user within the TTL window — cuts real, noticeable latency.
_SUB_CACHE_TTL = 60  # seconds
_sub_cache: dict[int, tuple[bool, float]] = {}


async def is_subscribed(user_id: int) -> bool:
    now = time.monotonic()
    cached = _sub_cache.get(user_id)
    if cached is not None:
        result, cached_at = cached
        if now - cached_at < _SUB_CACHE_TTL:
            return result

    try:
        member = await bot.get_chat_member(chat_id=CHANNEL_USERNAME, user_id=user_id)
        result = member.status in (
            ChatMemberStatus.MEMBER,
            ChatMemberStatus.ADMINISTRATOR,
            ChatMemberStatus.CREATOR,
        )
    except Exception as e:
        logger.warning(f"Could not check membership for {user_id}: {e}")
        result = False

    _sub_cache[user_id] = (result, now)
    return result


# ---------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------
@dp.message(CommandStart())
async def cmd_start(message: Message):
    await db.add_user(message.from_user.id, message.from_user.username)

    if await is_subscribed(message.from_user.id):
        await message.answer(
            "INGREBYTEga Xush kelibsiz! Boshlash uchun tugmani bosing 👇",
            reply_markup=play_keyboard(),
        )
    else:
        await message.answer(
            "Salom! Iltimos, pastdagi kanalga obuna bo'ling.",
            reply_markup=subscribe_keyboard(),
        )


@dp.callback_query(F.data == "check_sub")
async def cb_check_sub(callback: CallbackQuery):
    if await is_subscribed(callback.from_user.id):
        await callback.message.edit_text(
            "Rahmat! Endi Boshlashingiz mumkin 👇",
            reply_markup=play_keyboard(),
        )
        await callback.answer()
    else:
        await callback.answer(
            "Siz hali kanalga obuna bo'lmagansiz. Iltimos, avval obuna bo'ling.",
            show_alert=True,
        )


@dp.message(Command("users"))
async def cmd_users(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    count = await db.get_user_count()
    await message.answer(f"Jami foydalanuvchilar: <b>{count}</b>")


@dp.message(Command("message"))
async def cmd_broadcast(message: Message, command: CommandObject):
    if message.from_user.id != ADMIN_ID:
        return

    text = command.args
    if not text:
        await message.answer("Foydalanish: /message <matn>")
        return

    user_ids = await db.get_all_user_ids()
    sent, failed = 0, 0

    status_msg = await message.answer(f"Yuborilmoqda... 0/{len(user_ids)}")

    for i, uid in enumerate(user_ids, start=1):
        try:
            await bot.send_message(chat_id=uid, text=text)
            sent += 1
        except Exception as e:
            failed += 1
            logger.info(f"Failed to send to {uid}: {e}")

        # Telegram rate limit safety: pause briefly every 25 messages
        if i % 25 == 0:
            await asyncio.sleep(1)

    await status_msg.edit_text(
        f"Yuborish tugadi.\nMuvaffaqiyatli: {sent}\nXato: {failed}"
    )


# ---------------------------------------------------------------------------
# Webhook / app lifecycle
# ---------------------------------------------------------------------------
async def on_startup(app: web.Application):
    await db.init_db()
    if WEBHOOK_URL:
        await bot.set_webhook(WEBHOOK_URL)
        logger.info(f"Webhook set to {WEBHOOK_URL}")
    else:
        logger.warning(
            "RENDER_EXTERNAL_URL not found — webhook not set. "
            "This is expected only for local testing."
        )


async def on_shutdown(app: web.Application):
    await bot.delete_webhook()
    await db.close_db()


def create_app() -> web.Application:
    app = web.Application()
    SimpleRequestHandler(dispatcher=dp, bot=bot).register(app, path=WEBHOOK_PATH)
    setup_application(app, dp, bot=bot)
    app.on_startup.append(on_startup)
    app.on_shutdown.append(on_shutdown)

    # Simple health check endpoint so Render knows the service is alive
    async def health(request):
        return web.Response(text="OK")

    app.router.add_get("/", health)
    return app


if __name__ == "__main__":
    web.run_app(create_app(), host="0.0.0.0", port=PORT)
