from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


EDITABLE_KEYS = [
    ("text_admin_panel", "📝 Текст панели БЖ"),
    ("text_member_menu", "📝 Текст меню әйдаман"),
    ("btn_idea_label", "🔘 Кнопка: Идея"),
    ("btn_meetings_label", "🔘 Кнопка: Собрания"),
    ("remind_primary_minutes", "⏱ Напоминание: первичное"),
    ("remind_discuss_minutes", "⏱ Напоминание: обсуждение"),
    ("remind_final_minutes", "⏱ Напоминание: финал"),
    ("remind_meeting_minutes", "⏱ Напоминание: собрание"),
    ("remind_homework_minutes", "⏱ Напоминание: домашка"),
]


def mario_settings_kb() -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=label, callback_data=f"mario_edit:{key}")] for key, label in EDITABLE_KEYS]
    rows.append([InlineKeyboardButton(text="🎭 Управление ролями", callback_data="mario_roles")])
    rows.append([InlineKeyboardButton(text="👥 Подключенные участники", callback_data="mario_members")])
    rows.append([InlineKeyboardButton(text="🕒 Недавние действия", callback_data="mario_recent_actions")])
    rows.append([InlineKeyboardButton(text="🔄 Обновить список", callback_data="mario_settings")])
    rows.append([InlineKeyboardButton(text="⬅ В панель", callback_data="back_admin_panel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def mario_roles_users_kb(items) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=label, callback_data=f"mario_role_user:{user_id}")] for user_id, label in items]
    rows.append([InlineKeyboardButton(text="⬅ К настройкам", callback_data="mario_settings")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def mario_role_set_kb(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="👑 Башжитәк", callback_data=f"mario_set_role:{user_id}:admin"),
                InlineKeyboardButton(text="👤 Әйдаман", callback_data=f"mario_set_role:{user_id}:member"),
            ],
            [InlineKeyboardButton(text="🧩 Mario", callback_data=f"mario_set_role:{user_id}:mario")],
            [InlineKeyboardButton(text="⬅ К списку пользователей", callback_data="mario_roles")],
        ]
    )
