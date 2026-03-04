from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select

from app.config import ADMIN_IDS, MARIO_ID
from database.db import async_session
from database.models import User
from keyboards.admin import admin_panel_kb, mario_panel_kb
from keyboards.users import user_main_kb, welcome_join_kb
from utils.settings import get_setting

router = Router()


async def _render_role_menu_text_and_kb(role: str):
    admin_text = await get_setting("text_admin_panel")
    member_text = await get_setting("text_member_menu")
    idea_label = await get_setting("btn_idea_label")
    meetings_label = await get_setting("btn_meetings_label")

    if role == "mario":
        return (
            "🧩 Роль: mario\n\n"
            "Добро пожаловать в панель управления Mario.\n"
            "Вы можете менять роли, тексты, кнопки и тайминги напоминаний прямо из бота.",
            mario_panel_kb(),
        )

    if role == "admin":
        return ("👑 Роль: башжитәк\n\n" + admin_text, admin_panel_kb())

    return ("👤 Роль: әйдаман\n\n" + member_text, user_main_kb(idea_label=idea_label, meetings_label=meetings_label))


@router.message(CommandStart())
async def start_handler(message: Message, user):
    role = "mario" if message.from_user.id == MARIO_ID else ("admin" if message.from_user.id in ADMIN_IDS else "member")

    async with async_session() as session:
        if not user:
            user = User(
                id=message.from_user.id,
                username=message.from_user.username,
                full_name=message.from_user.full_name,
                role=role,
                is_active=True,
            )
            session.add(user)
        else:
            if message.from_user.id == MARIO_ID:
                user.role = "mario"
            elif message.from_user.id in ADMIN_IDS:
                user.role = "admin"
            elif not user.role:
                user.role = role
            user.username = message.from_user.username
            user.full_name = message.from_user.full_name

        await session.commit()
    welcome_text = (
        "<b>Рухият системасы</b>\n\n"
        "Бу бот — команда эшен тәртипле һәм уңайлы алып бару өчен булдырылды.\n\n"
        "Монда сез:\n"
        "• Идея тәкъдим итә аласыз\n"
        "• Җыелышларны күрә аласыз\n"
        "• Биремнәрне күзәтә аласыз\n\n"
        "Рухият — бергә көчле.\n\n"
        "Этот бот создан для удобной и организованной работы команды.\n\n"
        "Здесь вы можете:\n"
        "• Предлагать идеи\n"
        "• Видеть собрания\n"
        "• Следить за задачами\n\n"
        "Рухият создаётся вместе."
    )
    await message.answer(welcome_text, parse_mode="HTML", reply_markup=welcome_join_kb())


@router.callback_query(lambda c: c.data == "welcome_join")
async def welcome_join(callback: CallbackQuery, user):
    if not user:
        await callback.answer("Сначала отправьте /start", show_alert=True)
        return

    text, kb = await _render_role_menu_text_and_kb(user.role)
    await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer()
