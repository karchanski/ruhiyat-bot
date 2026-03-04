from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select

from app.config import MARIO_ID
from app.bot import bot
from keyboards.mario import EDITABLE_KEYS, mario_role_set_kb, mario_roles_users_kb, mario_settings_kb
from database.db import async_session
from database.models import User, UserActionLog
from states.mario_states import MarioSettingsState
from utils.settings import get_setting, list_settings, set_setting

router = Router()

KEYS_MAP = {key: label for key, label in EDITABLE_KEYS}


def _is_mario_user(user) -> bool:
    return bool(user and user.role == "mario")


async def _settings_text() -> str:
    rows = await list_settings()
    lines = ["🧩 Mario Настройки", "", "Текущие значения:"]
    for key, value in rows:
        display = value if len(value) <= 80 else value[:77] + "..."
        lines.append(f"• {key}: {display}")
    lines.append("")
    lines.append("Выберите параметр для изменения:")
    return "\n".join(lines)


def _role_title(role: str) -> str:
    if role == "admin":
        return "башжитәк"
    if role == "mario":
        return "mario"
    return "әйдаман"


@router.message(Command("mario"))
async def open_mario_settings_cmd(message: Message, user):
    if not _is_mario_user(user) and message.from_user.id != MARIO_ID:
        await message.answer("⛔ Доступ только для роли mario.")
        return
    await message.answer(await _settings_text(), reply_markup=mario_settings_kb())


@router.callback_query(lambda c: c.data == "mario_settings")
async def open_mario_settings(callback: CallbackQuery, user):
    if not _is_mario_user(user):
        await callback.answer("⛔ Доступ только для роли mario.", show_alert=True)
        return
    await callback.message.edit_text(await _settings_text(), reply_markup=mario_settings_kb())
    await callback.answer()


@router.callback_query(lambda c: c.data.startswith("mario_edit:"))
async def mario_edit_start(callback: CallbackQuery, state: FSMContext, user):
    if not _is_mario_user(user):
        await callback.answer("⛔ Доступ только для роли mario.", show_alert=True)
        return

    key = callback.data.split(":", 1)[1]
    if key not in KEYS_MAP:
        await callback.answer("⚠ Неизвестный параметр.", show_alert=True)
        return

    current = await get_setting(key)
    await state.set_state(MarioSettingsState.waiting_for_value)
    await state.update_data(setting_key=key)
    await callback.message.edit_text(
        f"🧩 Изменение параметра\n\n"
        f"Ключ: {key}\n"
        f"Описание: {KEYS_MAP[key]}\n\n"
        f"Текущее значение:\n{current}\n\n"
        "Отправьте новое значение одним сообщением.",
    )
    await callback.answer()


@router.message(MarioSettingsState.waiting_for_value)
async def mario_edit_save(message: Message, state: FSMContext, user):
    if not _is_mario_user(user):
        return

    data = await state.get_data()
    key = data.get("setting_key")
    if not key:
        await state.clear()
        await message.answer("⚠ Сессия настройки сброшена. Откройте /mario снова.")
        return

    value = (message.text or "").strip()
    if not value:
        await message.answer("⚠ Значение не может быть пустым. Введите новое значение.")
        return

    await set_setting(key, value)
    await state.clear()
    await message.answer(
        f"✅ Параметр `{key}` обновлен.",
        parse_mode="Markdown",
        reply_markup=mario_settings_kb(),
    )


@router.callback_query(lambda c: c.data == "mario_members")
async def mario_members(callback: CallbackQuery, user):
    if not _is_mario_user(user):
        await callback.answer("⛔ Доступ только для роли mario.", show_alert=True)
        return

    async with async_session() as session:
        rows = (
            await session.execute(select(User).where(User.is_active.is_(True)).order_by(User.created_at.asc()))
        ).scalars().all()

    if not rows:
        await callback.message.edit_text(
            "👥 Подключенные участники\n\nПока никто не зарегистрирован через /start.",
            reply_markup=mario_settings_kb(),
        )
        await callback.answer()
        return

    lines = ["👥 Подключенные участники", "", "Пользователи, которые нажали /start:"]
    for idx, member in enumerate(rows, start=1):
        username = f"@{member.username}" if member.username else "без username"
        lines.append(f"{idx}. {member.full_name} ({username}) — {_role_title(member.role)}")

    await callback.message.edit_text("\n".join(lines), reply_markup=mario_settings_kb())
    await callback.answer()


@router.callback_query(lambda c: c.data == "mario_recent_actions")
async def mario_recent_actions(callback: CallbackQuery, user):
    if not _is_mario_user(user):
        await callback.answer("⛔ Доступ только для роли mario.", show_alert=True)
        return

    async with async_session() as session:
        logs = (
            await session.execute(
                select(UserActionLog).order_by(UserActionLog.id.desc()).limit(30)
            )
        ).scalars().all()

    if not logs:
        await callback.message.edit_text(
            "🕒 Недавние действия\n\nПока действий не зафиксировано.",
            reply_markup=mario_settings_kb(),
        )
        await callback.answer()
        return

    lines = ["🕒 Недавние действия пользователей", ""]
    for log in logs:
        when = log.created_at.strftime("%d.%m %H:%M") if log.created_at else "?"
        uname = f"@{log.username}" if log.username else (log.full_name or str(log.tg_user_id))
        role = _role_title(log.role_snapshot or "member")
        action_prefix = "💬" if log.action_type == "message" else "🔘"
        lines.append(f"{when} | {uname} ({role})")
        lines.append(f"{action_prefix} {log.action_data}")
        lines.append("")

    text = "\n".join(lines)
    if len(text) > 3900:
        text = text[:3900] + "\n\n…показаны последние записи (обрезано по длине)"
    await callback.message.edit_text(text, reply_markup=mario_settings_kb())
    await callback.answer()


@router.callback_query(lambda c: c.data == "mario_roles")
async def mario_roles(callback: CallbackQuery, user):
    if not _is_mario_user(user):
        await callback.answer("⛔ Доступ только для роли mario.", show_alert=True)
        return

    async with async_session() as session:
        rows = (
            await session.execute(select(User).where(User.is_active.is_(True)).order_by(User.created_at.asc()))
        ).scalars().all()

    if not rows:
        await callback.message.edit_text(
            "🎭 Управление ролями\n\nНет подключенных участников.",
            reply_markup=mario_settings_kb(),
        )
        await callback.answer()
        return

    items = []
    for member in rows[:80]:
        username = f"@{member.username}" if member.username else "без username"
        label = f"{member.full_name} ({username}) — {_role_title(member.role)}"
        items.append((member.id, label[:60]))

    await callback.message.edit_text(
        "🎭 Управление ролями\n\nВыберите участника:",
        reply_markup=mario_roles_users_kb(items),
    )
    await callback.answer()


@router.callback_query(lambda c: c.data.startswith("mario_role_user:"))
async def mario_role_user(callback: CallbackQuery, user):
    if not _is_mario_user(user):
        await callback.answer("⛔ Доступ только для роли mario.", show_alert=True)
        return

    user_id = int(callback.data.split(":")[1])
    async with async_session() as session:
        member_result = await session.execute(select(User).where(User.id == user_id))
        member = member_result.scalar_one_or_none()
    if not member:
        await callback.answer("⚠ Пользователь не найден.", show_alert=True)
        return

    username = f"@{member.username}" if member.username else "без username"
    await callback.message.edit_text(
        f"🎭 Назначение роли\n\n"
        f"Пользователь: {member.full_name}\n"
        f"Username: {username}\n"
        f"Текущая роль: {_role_title(member.role)}\n\n"
        "Выберите новую роль:",
        reply_markup=mario_role_set_kb(member.id),
    )
    await callback.answer()


@router.callback_query(lambda c: c.data.startswith("mario_set_role:"))
async def mario_set_role(callback: CallbackQuery, user):
    if not _is_mario_user(user):
        await callback.answer("⛔ Доступ только для роли mario.", show_alert=True)
        return

    _, user_id_raw, new_role = callback.data.split(":")
    user_id = int(user_id_raw)
    if new_role not in {"admin", "member", "mario"}:
        await callback.answer("⚠ Недопустимая роль.", show_alert=True)
        return

    # mario ID always stays mario
    if user_id == MARIO_ID:
        new_role = "mario"

    async with async_session() as session:
        member_result = await session.execute(select(User).where(User.id == user_id))
        member = member_result.scalar_one_or_none()
        if not member:
            await callback.answer("⚠ Пользователь не найден.", show_alert=True)
            return
        member.role = new_role
        await session.commit()

    try:
        await bot.send_message(
            user_id,
            f"✅ Ваша роль обновлена.\n"
            f"Теперь вы: {_role_title(new_role)}.\n"
            "Отправьте /start, чтобы обновить меню.",
        )
    except Exception:
        pass

    await callback.answer("✅ Роль обновлена.")
    await mario_role_user(callback, user)
