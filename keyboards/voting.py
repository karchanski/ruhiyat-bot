from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def vote_kb(idea_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🟢 Одобрить", callback_data=f"vote:{idea_id}:approve"),
                InlineKeyboardButton(text="🔴 Отклонить", callback_data=f"vote:{idea_id}:reject"),
            ],
            [InlineKeyboardButton(text="🗑 Удалить идею", callback_data=f"delete_idea:{idea_id}")],
            [InlineKeyboardButton(text="⬅ Назад", callback_data="admin_votes")],
        ]
    )


def discuss_kb(idea_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🤝 Обсудили", callback_data=f"discussed:{idea_id}")],
            [InlineKeyboardButton(text="🗑 Удалить идею", callback_data=f"delete_idea:{idea_id}")],
            [InlineKeyboardButton(text="⬅ Назад", callback_data="admin_votes")],
        ]
    )


def final_vote_kb(idea_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Итог: Одобрить", callback_data=f"final:{idea_id}:approve"),
                InlineKeyboardButton(text="⛔ Итог: Отклонить", callback_data=f"final:{idea_id}:reject"),
            ],
            [InlineKeyboardButton(text="🗑 Удалить идею", callback_data=f"delete_idea:{idea_id}")],
            [InlineKeyboardButton(text="⬅ Назад", callback_data="admin_votes")],
        ]
    )


def votes_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⬅ В панель", callback_data="back_admin_panel")]]
    )


def open_vote_kb(idea_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🔍 Перейти к голосованию", callback_data=f"open_vote:{idea_id}")]]
    )


def vote_info_kb(idea_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Обновить", callback_data=f"open_vote:{idea_id}")],
            [InlineKeyboardButton(text="🗑 Удалить идею", callback_data=f"delete_idea:{idea_id}")],
            [InlineKeyboardButton(text="⬅ Назад", callback_data="admin_votes")],
        ]
    )
