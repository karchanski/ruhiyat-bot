from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def welcome_join_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="Кушыл безгә тизрәк!", callback_data="welcome_join")]]
    )


def user_main_kb(idea_label: str = "💡 Предложить идею", meetings_label: str = "📅 Собрания") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=idea_label, callback_data="choose_section")],
            [InlineKeyboardButton(text=meetings_label, callback_data="member_meetings")],
        ]
    )


def sections_choose_kb(items) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=f"📚 {name}", callback_data=f"start_idea:{section_id}")]
        for section_id, name in items
    ]
    rows.append([InlineKeyboardButton(text="⬅ Назад", callback_data="back_user_main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def suggest_changes_kb(idea_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="✏️ Предложить изменения", callback_data=f"suggest_change:{idea_id}")]]
    )


def member_meetings_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⬅ Назад", callback_data="back_user_main")]]
    )
