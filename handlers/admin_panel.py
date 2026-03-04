from aiogram import Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from keyboards.admin import admin_panel_kb, mario_panel_kb
from utils.roles import is_admin_role, is_mario
from utils.settings import get_setting

router = Router()


@router.message(Command("panel"))
async def open_admin_panel(message: Message, user):
    if not is_admin_role(user):
        await message.answer("⛔ Доступ только для башжитәк.")
        return

    if is_mario(user):
        await message.answer(
            "🧩 Панель mario\n\n"
            "Здесь вы управляете системой: роли, тексты, кнопки, тайминги и служебные разделы.",
            reply_markup=mario_panel_kb(),
        )
        return

    admin_text = await get_setting("text_admin_panel")
    await message.answer("👑 Панель башжитәк\n\n" + admin_text, reply_markup=admin_panel_kb())


@router.callback_query(lambda c: c.data == "back_admin_panel")
async def back_admin_panel(callback: CallbackQuery, user):
    if not is_admin_role(user):
        await callback.answer("⛔ Доступ запрещен. Этот раздел доступен только для башжитәк.", show_alert=True)
        return

    if is_mario(user):
        await callback.message.edit_text(
            "🧩 Панель mario\n\n"
            "Здесь вы управляете системой: роли, тексты, кнопки, тайминги и служебные разделы.",
            reply_markup=mario_panel_kb(),
        )
        await callback.answer()
        return

    admin_text = await get_setting("text_admin_panel")
    await callback.message.edit_text(
        "👑 Панель башжитәк\n\n" + admin_text,
        reply_markup=admin_panel_kb(),
    )
    await callback.answer()
