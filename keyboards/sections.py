from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def sections_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ Новый раздел", callback_data="create_section")],
            [InlineKeyboardButton(text="📋 Список разделов", callback_data="list_sections")],
            [InlineKeyboardButton(text="⬅ В панель", callback_data="back_admin_panel")],
        ]
    )


def sections_list_kb(items) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=f"📚 {name}", callback_data=f"section_manage:{section_id}")]
        for section_id, name in items
    ]
    rows.append([InlineKeyboardButton(text="⬅ В панель", callback_data="back_admin_panel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def section_manage_kb(section_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⚙ Настроить вопросы", callback_data=f"manage_fields:{section_id}")],
            [InlineKeyboardButton(text="🗑 Удалить раздел", callback_data=f"delete_section:{section_id}")],
            [InlineKeyboardButton(text="⬅ К разделам", callback_data="list_sections")],
        ]
    )


def section_create_back_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⬅ Назад", callback_data="admin_sections")]]
    )
