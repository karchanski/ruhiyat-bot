from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def meetings_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ Новое собрание", callback_data="create_meeting")],
            [InlineKeyboardButton(text="📋 Список собраний", callback_data="list_meetings")],
            [InlineKeyboardButton(text="⬅ В панель", callback_data="back_admin_panel")],
        ]
    )


def format_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🏫 Офлайн", callback_data="format:offline"),
                InlineKeyboardButton(text="💻 Онлайн", callback_data="format:online"),
            ],
            [InlineKeyboardButton(text="🔀 Гибрид", callback_data="format:hybrid")],
            [InlineKeyboardButton(text="⬅ Назад", callback_data="admin_meetings")],
        ]
    )


def meeting_create_back_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⬅ Назад", callback_data="admin_meetings")]]
    )
