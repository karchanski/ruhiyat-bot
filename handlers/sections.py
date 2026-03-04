from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import func, select

from database.db import async_session
from database.models import Idea, Section
from keyboards.sections import section_create_back_kb, section_manage_kb, sections_list_kb, sections_menu_kb
from states.section_states import CreateSection

router = Router()


@router.callback_query(lambda c: c.data == "admin_sections")
async def open_sections(callback: CallbackQuery, user):
    if not user or user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ запрещен. Раздел доступен только для башжитәк.", show_alert=True)
        return

    await callback.message.edit_text(
        "📚 Управление разделами\n\n"
        "В этом разделе вы можете:\n"
        "• создать новый раздел для идей;\n"
        "• открыть список существующих разделов;\n"
        "• настроить вопросы формы для каждого раздела.",
        reply_markup=sections_menu_kb(),
    )
    await callback.answer()


@router.callback_query(lambda c: c.data == "create_section")
async def create_section_start(callback: CallbackQuery, state: FSMContext, user):
    if not user or user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ запрещен. Создавать разделы может только башжитәк.", show_alert=True)
        return

    await state.set_state(CreateSection.waiting_for_name)
    await callback.message.edit_text(
        "➕ Создание раздела\n\n"
        "Шаг 1 из 2: введите название раздела.",
        reply_markup=section_create_back_kb(),
    )
    await callback.answer()


@router.message(CreateSection.waiting_for_name)
async def get_section_name(message: Message, state: FSMContext, user):
    if not user or user.role not in {"admin", "mario"}:
        return

    name = (message.text or "").strip()
    if not name:
        await message.answer("⚠ Название не может быть пустым.")
        return

    async with async_session() as session:
        exists = await session.execute(select(Section).where(Section.name == name))
        if exists.scalar_one_or_none():
            await message.answer("⚠ Раздел с таким названием уже существует.")
            return

    await state.update_data(name=name)
    await state.set_state(CreateSection.waiting_for_description)
    await message.answer(
        "Шаг 2 из 2: введите описание раздела.\n"
        "Описание увидят башжитәк в карточке раздела.",
        reply_markup=section_create_back_kb(),
    )


@router.message(CreateSection.waiting_for_description)
async def get_section_description(message: Message, state: FSMContext, user):
    if not user or user.role not in {"admin", "mario"}:
        return

    data = await state.get_data()
    description = (message.text or "").strip()
    if not description:
        await message.answer("⚠ Описание не может быть пустым.")
        return

    async with async_session() as session:
        section = Section(name=data["name"], description=description, created_by=user.id, is_active=True)
        session.add(section)
        await session.commit()

    await state.clear()
    await message.answer(
        f"✅ Раздел «{data['name']}» успешно создан.\n"
        "Теперь можно перейти к настройке вопросов для этого раздела.",
        reply_markup=sections_menu_kb(),
    )


@router.callback_query(lambda c: c.data == "list_sections")
async def list_sections(callback: CallbackQuery, user):
    if not user or user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ запрещен. Раздел доступен только для башжитәк.", show_alert=True)
        return

    async with async_session() as session:
        result = await session.execute(select(Section).order_by(Section.id.desc()))
        sections = result.scalars().all()

    if not sections:
        await callback.message.edit_text(
            "📭 Разделы пока не созданы.\n\n"
            "Сначала создайте первый раздел, чтобы әйдаман могли отправлять идеи.",
            reply_markup=sections_menu_kb(),
        )
        await callback.answer()
        return

    items = [(section.id, section.name) for section in sections[:30]]
    await callback.message.edit_text(
        "📋 Список разделов\n\n"
        "Выберите раздел, чтобы открыть его настройки.",
        reply_markup=sections_list_kb(items),
    )
    await callback.answer()


@router.callback_query(lambda c: c.data.startswith("section_manage:"))
async def section_manage(callback: CallbackQuery, user):
    if not user or user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ запрещен. Настройка разделов доступна только для башжитәк.", show_alert=True)
        return

    section_id = int(callback.data.split(":")[1])
    async with async_session() as session:
        result = await session.execute(select(Section).where(Section.id == section_id))
        section = result.scalar_one_or_none()

    if not section:
        await callback.answer("⚠ Раздел не найден.", show_alert=True)
        return

    await callback.message.edit_text(
        f"📚 Раздел: {section.name}\n\n"
        f"Описание:\n{section.description}\n\n"
        "Выберите действие:",
        reply_markup=section_manage_kb(section.id),
    )
    await callback.answer()


@router.callback_query(lambda c: c.data.startswith("delete_section:"))
async def delete_section_handler(callback: CallbackQuery, user):
    if not user or user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ запрещен. Удалять разделы может только башжитәк.", show_alert=True)
        return

    section_id = int(callback.data.split(":")[1])

    async with async_session() as session:
        result = await session.execute(select(Section).where(Section.id == section_id))
        section = result.scalar_one_or_none()
        if not section:
            await callback.answer("⚠ Раздел не найден.", show_alert=True)
            return

        ideas_count = await session.execute(
            select(func.count()).select_from(Idea).where(Idea.section_id == section_id)
        )
        if (ideas_count.scalar() or 0) > 0:
            await callback.answer("⚠ Нельзя удалить раздел: в нем уже есть идеи.", show_alert=True)
            return

        await session.delete(section)
        await session.commit()

    await callback.message.edit_text(
        "✅ Раздел удален.\n"
        "Вы можете создать новый раздел или открыть список оставшихся.",
        reply_markup=sections_menu_kb(),
    )
    await callback.answer()
