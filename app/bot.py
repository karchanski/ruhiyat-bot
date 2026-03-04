from aiogram import Bot

from app.config import BOT_TOKEN

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is not set. Define it in .env")

bot = Bot(token=BOT_TOKEN)
