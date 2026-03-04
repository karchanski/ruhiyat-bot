from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from keyboards.admin import admin_back_kb
from states.season_states import SeasonStates
from utils.season import get_active_season, start_new_season

router = Router()


@router.callback_query(lambda c: c.data == "admin_season")
async def season_menu(callback: CallbackQuery, state: FSMContext, user):
    if not user or user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ только для башжитәк.", show_alert=True)
        return

    season = await get_active_season()
    current = season.name if season else "нет"
    await state.set_state(SeasonStates.waiting_for_name)
    await callback.message.edit_text(
        f"🏕 Управление сменой\n\n"
        f"Текущая активная смена: {current}\n\n"
        "Введите название новой смены.\n"
        "После запуска старая смена будет автоматически переведена в архив.",
        reply_markup=admin_back_kb(),
    )
    await callback.answer()


@router.message(SeasonStates.waiting_for_name)
async def create_new_season(message: Message, state: FSMContext, user):
    if not user or user.role not in {"admin", "mario"}:
        return

    name = (message.text or "").strip()
    if not name:
        await message.answer("⚠ Название не может быть пустым.")
        return

    season = await start_new_season(name)
    await state.clear()
    await message.answer(
        f"✅ Новая смена «{season.name}» запущена.\n"
        "Теперь все новые идеи, собрания и домашки будут относиться к этой смене."
    )
