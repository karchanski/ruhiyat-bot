from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def export_menu_kb(has_seasons: bool) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="1️⃣ Скачать всё", callback_data="export_all")],
        [InlineKeyboardButton(text="2️⃣ Скачать по разделу", callback_data="export_by_section")],
    ]
    if has_seasons:
        rows.append([InlineKeyboardButton(text="3️⃣ Скачать за смену", callback_data="export_by_season")])
    rows.append([InlineKeyboardButton(text="⬅ В панель", callback_data="back_admin_panel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def export_sections_kb(items) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=f"📚 {name}", callback_data=f"export_section:{section_id}")]
        for section_id, name in items
    ]
    rows.append([InlineKeyboardButton(text="⬅ К форматам выгрузки", callback_data="admin_export")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
