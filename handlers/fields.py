from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import delete, func, select

from database.db import async_session
from database.models import IdeaAnswer, SectionField
from keyboards.fields import delete_field_kb, field_create_back_kb, field_type_kb, section_fields_kb
from states.field_states import CreateField

router = Router()


@router.callback_query(lambda c: c.data.startswith("manage_fields:"))
async def manage_fields(callback: CallbackQuery, user):
    if not user or user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ запрещен. Управление вопросами доступно только для башжитәк.", show_alert=True)
        return

    section_id = int(callback.data.split(":")[1])
    await callback.message.edit_text(
        "⚙ Управление вопросами раздела\n\n"
        "Здесь вы можете:\n"
        "• добавить новый вопрос;\n"
        "• посмотреть текущий список вопросов;\n"
        "• удалить вопрос, если по нему нет ответов.",
        reply_markup=section_fields_kb(section_id),
    )
    await callback.answer()


@router.callback_query(lambda c: c.data.startswith("list_fields:"))
async def list_fields(callback: CallbackQuery, user):
    if not user or user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ запрещен. Просмотр вопросов доступен только для башжитәк.", show_alert=True)
        return

    section_id = int(callback.data.split(":")[1])
    async with async_session() as session:
        result = await session.execute(
            select(SectionField)
            .where(SectionField.section_id == section_id)
            .order_by(SectionField.order_index)
        )
        fields = result.scalars().all()

    if not fields:
        await callback.message.edit_text(
            "📭 В этом разделе пока нет вопросов.\n\n"
            "Добавьте вопросы, чтобы әйдаман могли отправлять идеи по форме.",
            reply_markup=section_fields_kb(section_id),
        )
        await callback.answer()
        return

    lines = ["📋 Вопросы раздела:", ""]
    for field in fields:
        lines.append(f"{field.order_index}. {field.field_name} ({field.field_type})")

    await callback.message.edit_text("\n".join(lines), reply_markup=section_fields_kb(section_id))
    for field in fields:
        await callback.message.answer(
            f"{field.order_index}. {field.field_name}",
            reply_markup=delete_field_kb(field.id, section_id),
        )
    await callback.answer()


@router.callback_query(lambda c: c.data.startswith("delete_field:"))
async def delete_field(callback: CallbackQuery, user):
    if not user or user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ запрещен. Удалять вопросы может только башжитәк.", show_alert=True)
        return

    field_id = int(callback.data.split(":")[1])

    async with async_session() as session:
        field_result = await session.execute(select(SectionField).where(SectionField.id == field_id))
        field = field_result.scalar_one_or_none()
        if not field:
            await callback.answer("⚠ Поле не найдено.", show_alert=True)
            return

        dependencies = await session.execute(
            select(func.count()).select_from(IdeaAnswer).where(IdeaAnswer.field_id == field_id)
        )
        if (dependencies.scalar() or 0) > 0:
            await callback.answer("⚠ Нельзя удалить вопрос: по нему уже есть ответы в идеях.", show_alert=True)
            return

        section_id = field.section_id
        await session.execute(delete(SectionField).where(SectionField.id == field_id))

        remaining_result = await session.execute(
            select(SectionField)
            .where(SectionField.section_id == section_id)
            .order_by(SectionField.order_index, SectionField.id)
        )
        remaining = remaining_result.scalars().all()

        for idx, item in enumerate(remaining, start=1):
            item.order_index = idx

        await session.commit()

    await callback.message.edit_text(
        "✅ Вопрос удален.\n"
        "Порядок вопросов автоматически пересчитан.",
    )
    await callback.message.answer(
        "⚙ Возврат в управление вопросами:",
        reply_markup=section_fields_kb(section_id),
    )
    await callback.answer()


@router.callback_query(lambda c: c.data.startswith("add_field:"))
async def add_field_start(callback: CallbackQuery, state: FSMContext, user):
    if not user or user.role not in {"admin", "mario"}:
        return

    section_id = int(callback.data.split(":")[1])
    await state.update_data(section_id=section_id)
    await state.set_state(CreateField.waiting_for_name)
    await callback.message.edit_text(
        "➕ Добавление вопроса\n\n"
        "Введите текст вопроса для формы идеи.",
        reply_markup=field_create_back_kb(section_id),
    )
    await callback.answer()


@router.message(CreateField.waiting_for_name)
async def get_field_name(message: Message, state: FSMContext, user):
    if not user or user.role not in {"admin", "mario"}:
        return

    field_name = (message.text or "").strip()
    if not field_name:
        await message.answer("⚠ Название не может быть пустым.")
        return

    await state.update_data(field_name=field_name)
    await state.set_state(CreateField.waiting_for_type)
    data = await state.get_data()
    section_id = data["section_id"]
    await message.answer(
        "Выберите тип ответа для этого вопроса:",
        reply_markup=field_type_kb(section_id),
    )


@router.callback_query(lambda c: c.data.startswith("field_type:"))
async def get_field_type(callback: CallbackQuery, state: FSMContext, user):
    if not user or user.role not in {"admin", "mario"}:
        return

    field_type = callback.data.split(":")[1]
    data = await state.get_data()

    async with async_session() as session:
        count_result = await session.execute(
            select(func.count()).select_from(SectionField).where(SectionField.section_id == data["section_id"])
        )
        count = count_result.scalar() or 0

        session.add(
            SectionField(
                section_id=data["section_id"],
                field_name=data["field_name"],
                field_type=field_type,
                order_index=count + 1,
            )
        )
        await session.commit()

    section_id = data["section_id"]
    await state.clear()
    await callback.message.edit_text(
        "✅ Вопрос успешно добавлен в форму раздела.",
        reply_markup=section_fields_kb(section_id),
    )
    await callback.answer()
