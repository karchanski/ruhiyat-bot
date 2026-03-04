from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def homework_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ Новая домашка", callback_data="create_homework")],
            [InlineKeyboardButton(text="📊 Отчёт по выполнению", callback_data="hw_stats")],
            [InlineKeyboardButton(text="⬅ В панель", callback_data="back_admin_panel")],
        ]
    )


def done_kb(hw_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="✅ Сделано", callback_data=f"hw_done:{hw_id}")]]
    )


def homework_create_back_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⬅ Назад", callback_data="admin_homework")]]
    )


def add_homework_for_meeting_kb(meeting_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📘 Добавить домашку", callback_data=f"create_homework_for_meeting:{meeting_id}")],
            [InlineKeyboardButton(text="⬅ К собраниям", callback_data="admin_meetings")],
        ]
    )
