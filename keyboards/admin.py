from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def admin_panel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📚 Разделы", callback_data="admin_sections"),
                InlineKeyboardButton(text="🗳 Голосования", callback_data="admin_votes"),
            ],
            [
                InlineKeyboardButton(text="📅 Собрания", callback_data="admin_meetings"),
                InlineKeyboardButton(text="📘 Домашка", callback_data="admin_homework"),
            ],
            [
                InlineKeyboardButton(text="🏕 Смена", callback_data="admin_season"),
                InlineKeyboardButton(text="📥 Скачать отчёт (Excel)", callback_data="admin_export"),
            ],
        ]
    )


def mario_panel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📚 Разделы", callback_data="admin_sections"),
                InlineKeyboardButton(text="🗳 Голосования", callback_data="admin_votes"),
            ],
            [
                InlineKeyboardButton(text="📅 Собрания", callback_data="admin_meetings"),
                InlineKeyboardButton(text="📘 Домашка", callback_data="admin_homework"),
            ],
            [
                InlineKeyboardButton(text="🏕 Смена", callback_data="admin_season"),
                InlineKeyboardButton(text="📥 Скачать отчёт (Excel)", callback_data="admin_export"),
            ],
            [
                InlineKeyboardButton(text="🧩 Mario Настройки", callback_data="mario_settings"),
                InlineKeyboardButton(text="👥 Подключенные участники", callback_data="mario_members"),
            ],
        ]
    )


def admin_back_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⬅ В панель", callback_data="back_admin_panel")]]
    )
