from datetime import datetime, timedelta

from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select

from app.bot import bot
from app.config import ADMIN_IDS
from app.scheduler import scheduler
from database.db import async_session
from database.models import Homework, HomeworkCompletion, Meeting, User
from keyboards.homework import done_kb, homework_create_back_kb, homework_menu_kb
from states.homework_states import CreateHomework
from utils.season import get_active_season
from utils.settings import get_int_setting

router = Router()


@router.callback_query(lambda c: c.data == "admin_homework")
async def open_homework(callback: CallbackQuery, user):
    if not user:
        await callback.answer("⚠ Профиль не найден. Сначала отправьте /start.", show_alert=True)
        return
    if user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ только для башжитәк.", show_alert=True)
        return

    await callback.message.edit_text(
        "📘 Управление домашкой\n\n"
        "В этом разделе вы можете:\n"
        "• назначить домашку к конкретному собранию;\n"
        "• отправить задание всем әйдаман в личные сообщения;\n"
        "• получить отчет по выполнению.",
        reply_markup=homework_menu_kb(),
    )
    await callback.answer()


@router.callback_query(lambda c: c.data == "create_homework")
async def start_homework(callback: CallbackQuery, state: FSMContext, user):
    if not user or user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ только для башжитәк.", show_alert=True)
        return

    await state.set_state(CreateHomework.waiting_for_meeting_id)
    await callback.message.edit_text(
        "➕ Создание домашки\n\n"
        "Шаг 1: введите ID собрания, к которому относится домашка.",
        reply_markup=homework_create_back_kb(),
    )
    await callback.answer()


@router.callback_query(lambda c: c.data.startswith("create_homework_for_meeting:"))
async def start_homework_for_meeting(callback: CallbackQuery, state: FSMContext, user):
    if not user or user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ только для башжитәк.", show_alert=True)
        return

    meeting_id = int(callback.data.split(":")[1])
    await state.update_data(meeting_id=meeting_id)
    await state.set_state(CreateHomework.waiting_for_text)
    await callback.message.edit_text(
        f"➕ Создание домашки\n\n"
        f"Собрание ID: {meeting_id}\n"
        "Введите текст домашнего задания.",
        reply_markup=homework_create_back_kb(),
    )
    await callback.answer()


@router.message(CreateHomework.waiting_for_meeting_id)
async def get_meeting(message: Message, state: FSMContext, user):
    if not user or user.role not in {"admin", "mario"}:
        return

    try:
        meeting_id = int((message.text or "").strip())
    except ValueError:
        await message.answer("⚠ ID должен быть числом.")
        return

    await state.update_data(meeting_id=meeting_id)
    await state.set_state(CreateHomework.waiting_for_text)
    await message.answer(
        "Шаг 2: введите текст домашнего задания.",
        reply_markup=homework_create_back_kb(),
    )


@router.message(CreateHomework.waiting_for_text)
async def finish_homework(message: Message, state: FSMContext, user):
    if not user or user.role not in {"admin", "mario"}:
        return

    data = await state.get_data()
    meeting_id = data.get("meeting_id")
    season = await get_active_season()
    if not season:
        await message.answer("⚠ Нет активной смены. Сначала запустите новую смену.")
        await state.clear()
        return

    async with async_session() as session:
        result = await session.execute(
            select(Meeting).where(Meeting.id == meeting_id, Meeting.season_id == season.id)
        )
        meeting = result.scalar_one_or_none()

        if not meeting:
            await state.clear()
            await message.answer("⚠ Собрание не найдено в активной смене.")
            return

        text = (message.text or "").strip()
        if not text:
            await message.answer("⚠ Текст домашки не может быть пустым.")
            return

        deadline = f"{meeting.date} {meeting.time}"
        homework = Homework(
            season_id=season.id,
            meeting_id=meeting.id,
            text=text,
            deadline=deadline,
            created_by=user.id,
        )
        session.add(homework)
        await session.flush()

        members_result = await session.execute(select(User).where(User.role == "member"))
        members = members_result.scalars().all()

        await session.commit()
        await session.refresh(homework)

    for member in members:
        try:
            await bot.send_message(
                member.id,
                f"📚 Новая домашка\n\n{homework.text}\n\nДедлайн: {deadline}",
                reply_markup=done_kb(homework.id),
            )
        except Exception:
            pass

    try:
        meeting_dt = datetime.strptime(deadline, "%d.%m.%Y %H:%M")
        remind_minutes = await get_int_setting("remind_homework_minutes", 120)
        member_remind = meeting_dt - timedelta(minutes=remind_minutes)

        if member_remind > datetime.now():
            scheduler.add_job(
                remind_homework_members,
                trigger="date",
                run_date=member_remind,
                args=[homework.id],
                id=f"hw_member_{homework.id}",
                replace_existing=True,
            )

    except ValueError:
        await message.answer("⚠ Не удалось поставить напоминания: неверные дата или время собрания.")

    await state.clear()
    await message.answer(
        "✅ Домашка создана и отправлена всем әйдаман.\n"
        "Напоминание перед собранием добавлено в расписание."
    )


@router.callback_query(lambda c: c.data.startswith("hw_done:"))
async def mark_done(callback: CallbackQuery, user):
    if not user or user.role != "member":
        await callback.answer("⛔ Доступно только для әйдаман.", show_alert=True)
        return

    hw_id = int(callback.data.split(":")[1])

    async with async_session() as session:
        exists = await session.execute(
            select(HomeworkCompletion).where(
                HomeworkCompletion.homework_id == hw_id,
                HomeworkCompletion.user_id == user.id,
            )
        )

        if exists.scalar_one_or_none():
            await callback.answer("⚠ Выполнение уже отмечено.", show_alert=True)
            return

        session.add(HomeworkCompletion(homework_id=hw_id, user_id=user.id))
        await session.commit()

    await callback.answer("✅ Готово. Выполнение домашки зафиксировано.")


async def remind_homework_members(hw_id: int):
    async with async_session() as session:
        hw_result = await session.execute(select(Homework).where(Homework.id == hw_id))
        homework = hw_result.scalar_one_or_none()
        if not homework:
            return

        members_result = await session.execute(select(User).where(User.role == "member"))
        members = members_result.scalars().all()

    for member in members:
        try:
            await bot.send_message(member.id, f"⏰ Напоминание о домашке:\n\n{homework.text}")
        except Exception:
            pass


async def send_homework_report_to_admins(hw_id: int):
    async with async_session() as session:
        hw_result = await session.execute(select(Homework).where(Homework.id == hw_id))
        homework = hw_result.scalar_one_or_none()
        if not homework:
            return

        members_result = await session.execute(select(User).where(User.role == "member"))
        members = members_result.scalars().all()

        completed_result = await session.execute(
            select(HomeworkCompletion.user_id).where(HomeworkCompletion.homework_id == hw_id)
        )
        completed_ids = {row[0] for row in completed_result.all()}

        admins_result = await session.execute(select(User).where(User.id.in_(ADMIN_IDS)))
        admins = admins_result.scalars().all()

    done_count = sum(1 for member in members if member.id in completed_ids)
    not_done = [member.username or member.full_name for member in members if member.id not in completed_ids]

    report = (
        "📊 Отчёт по домашке перед собранием\n\n"
        f"Сделали: {done_count}\n"
        f"Не сделали: {len(not_done)}\n\n"
        "❌ Не сделали:\n"
    )
    report += "\n".join(f"• {name}" for name in not_done) if not_done else "Все сделали ✅"

    for admin in admins:
        try:
            await bot.send_message(admin.id, report)
        except Exception:
            pass


@router.callback_query(lambda c: c.data == "hw_stats")
async def homework_stats(callback: CallbackQuery, user):
    if not user or user.role not in {"admin", "mario"}:
        return

    season = await get_active_season()
    if not season:
        await callback.answer("⚠ Нет активной смены. Отчет по домашке недоступен.", show_alert=True)
        return

    async with async_session() as session:
        hw_result = await session.execute(
            select(Homework).where(Homework.season_id == season.id).order_by(Homework.id.desc())
        )
        homework = hw_result.scalars().first()

        if not homework:
            await callback.answer("📭 В активной смене нет домашек.", show_alert=True)
            return

    await send_homework_report_to_admins(homework.id)
    await callback.answer("✅ Отчет отправлен в ЛС башжитәк.")
