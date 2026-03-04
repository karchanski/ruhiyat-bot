from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def section_fields_kb(section_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ Добавить вопрос", callback_data=f"add_field:{section_id}")],
            [InlineKeyboardButton(text="🧾 Список вопросов", callback_data=f"list_fields:{section_id}")],
            [InlineKeyboardButton(text="⬅ К разделу", callback_data=f"section_manage:{section_id}")],
        ]
    )


def field_type_kb(section_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✏️ Короткий ответ", callback_data="field_type:text")],
            [InlineKeyboardButton(text="📝 Развёрнутый ответ", callback_data="field_type:long_text")],
            [InlineKeyboardButton(text="⬅ Назад", callback_data=f"manage_fields:{section_id}")],
        ]
    )


def delete_field_kb(field_id: int, section_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🗑 Удалить вопрос", callback_data=f"delete_field:{field_id}")],
            [InlineKeyboardButton(text="⬅ К вопросам", callback_data=f"manage_fields:{section_id}")],
        ]
    )


def field_create_back_kb(section_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="⬅ Назад", callback_data=f"manage_fields:{section_id}")]]
    )
