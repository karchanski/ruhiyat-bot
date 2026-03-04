from datetime import datetime, timedelta

from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select

from app.bot import bot
from app.config import ADMIN_IDS, CHAT_ID
from app.scheduler import scheduler
from database.db import async_session
from database.models import Homework, HomeworkCompletion, Meeting, User
from keyboards.homework import add_homework_for_meeting_kb
from keyboards.meetings import format_kb, meeting_create_back_kb, meetings_menu_kb
from keyboards.users import member_meetings_kb
from states.meeting_states import CreateMeeting
from utils.season import get_active_season
from utils.settings import get_int_setting

router = Router()


@router.callback_query(lambda c: c.data == "admin_meetings")
async def open_meetings(callback: CallbackQuery, user):
    if not user:
        await callback.answer("⚠ Профиль не найден. Сначала отправьте /start.", show_alert=True)
        return
    if user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ только для башжитәк.", show_alert=True)
        return

    await callback.message.edit_text(
        "📅 Управление собраниями\n\n"
        "Здесь вы можете:\n"
        "• создать новое собрание;\n"
        "• посмотреть список собраний активной смены;\n"
        "• автоматически отправлять напоминания команде.",
        reply_markup=meetings_menu_kb(),
    )
    await callback.answer()


@router.callback_query(lambda c: c.data == "member_meetings")
async def member_meetings(callback: CallbackQuery, user):
    if not user:
        await callback.answer("⚠ Профиль не найден. Сначала отправьте /start.", show_alert=True)
        return
    if user.role != "member":
        await callback.answer("⛔ Доступно только для әйдаман.", show_alert=True)
        return

    season = await get_active_season()
    if not season:
        await callback.message.edit_text(
            "⚠ Сейчас нет активной смены.\n"
            "Список собраний станет доступен после запуска смены.",
            reply_markup=member_meetings_kb(),
        )
        await callback.answer()
        return

    async with async_session() as session:
        meetings_result = await session.execute(
            select(Meeting)
            .where(Meeting.season_id == season.id)
            .order_by(Meeting.id.desc())
            .limit(10)
        )
        meetings = meetings_result.scalars().all()

        if not meetings:
            await callback.message.edit_text(
                "📭 В активной смене пока нет собраний.\n"
                "Ожидайте, когда башжитәк добавят расписание.",
                reply_markup=member_meetings_kb(),
            )
            await callback.answer()
            return

        meeting_ids = [m.id for m in meetings]
        homeworks_result = await session.execute(
            select(Homework).where(Homework.meeting_id.in_(meeting_ids)).order_by(Homework.id.desc())
        )
        homeworks = homeworks_result.scalars().all()

        latest_by_meeting = {}
        for hw in homeworks:
            if hw.meeting_id not in latest_by_meeting:
                latest_by_meeting[hw.meeting_id] = hw

        hw_ids = [hw.id for hw in latest_by_meeting.values()]
        done_ids = set()
        if hw_ids:
            done_result = await session.execute(
                select(HomeworkCompletion.homework_id).where(
                    HomeworkCompletion.homework_id.in_(hw_ids),
                    HomeworkCompletion.user_id == user.id,
                )
            )
            done_ids = {row[0] for row in done_result.all()}

    lines = ["📅 Ваши собрания и домашки", ""]
    for meeting in meetings:
        place = f", {meeting.location}" if meeting.location else ""
        lines.append(f"• {meeting.date} {meeting.time} ({meeting.format}{place})")
        hw = latest_by_meeting.get(meeting.id)
        if not hw:
            lines.append("  Домашка: пока нет")
            lines.append("")
            continue

        status = "✅ сделано" if hw.id in done_ids else "⏳ не сделано"
        lines.append(f"  Домашка: {status}")
        lines.append(f"  {hw.text}")
        lines.append("")

    await callback.message.edit_text("\n".join(lines), reply_markup=member_meetings_kb())
    await callback.answer()


@router.callback_query(lambda c: c.data == "create_meeting")
async def start_create_meeting(callback: CallbackQuery, state: FSMContext, user):
    if not user:
        await callback.answer("⚠ Профиль не найден. Сначала отправьте /start.", show_alert=True)
        return
    if user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ только для башжитәк.", show_alert=True)
        return

    await state.set_state(CreateMeeting.waiting_for_date)
    await callback.message.edit_text(
        "➕ Создание собрания\n\n"
        "Шаг 1: введите дату в формате ДД.ММ.ГГГГ.",
        reply_markup=meeting_create_back_kb(),
    )
    await callback.answer()


@router.callback_query(lambda c: c.data == "list_meetings")
async def list_meetings(callback: CallbackQuery, user):
    if not user or user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ только для башжитәк.", show_alert=True)
        return

    season = await get_active_season()
    if not season:
        await callback.answer("⚠ Нет активной смены. Список собраний недоступен.", show_alert=True)
        return

    async with async_session() as session:
        result = await session.execute(
            select(Meeting)
            .where(Meeting.season_id == season.id)
            .order_by(Meeting.id.desc())
        )
        meetings = result.scalars().all()

    if not meetings:
        await callback.message.edit_text(
            "📭 В активной смене пока нет собраний.",
            reply_markup=meetings_menu_kb(),
        )
        await callback.answer()
        return

    lines = ["📋 Собрания активной смены", ""]
    for meeting in meetings:
        place = f", {meeting.location}" if meeting.location else ""
        lines.append(f"• ID {meeting.id}: {meeting.date} {meeting.time} ({meeting.format}{place})")

    await callback.message.edit_text("\n".join(lines), reply_markup=meetings_menu_kb())
    await callback.answer()


@router.message(CreateMeeting.waiting_for_date)
async def get_date(message: Message, state: FSMContext, user):
    if not user or user.role not in {"admin", "mario"}:
        return

    date_text = (message.text or "").strip()
    try:
        datetime.strptime(date_text, "%d.%m.%Y")
    except ValueError:
        await message.answer("⚠ Неверный формат даты. Используйте ДД.ММ.ГГГГ.")
        return

    await state.update_data(date=date_text)
    await state.set_state(CreateMeeting.waiting_for_time)
    await message.answer(
        "Шаг 2: введите время в формате ЧЧ:ММ.",
        reply_markup=meeting_create_back_kb(),
    )


@router.message(CreateMeeting.waiting_for_time)
async def get_time(message: Message, state: FSMContext, user):
    if not user or user.role not in {"admin", "mario"}:
        return

    time_text = (message.text or "").strip()
    try:
        datetime.strptime(time_text, "%H:%M")
    except ValueError:
        await message.answer("⚠ Неверный формат времени. Используйте ЧЧ:ММ.")
        return

    await state.update_data(time=time_text)
    await state.set_state(CreateMeeting.waiting_for_format)
    await message.answer("Шаг 3: выберите формат собрания.", reply_markup=format_kb())


@router.callback_query(lambda c: c.data.startswith("format:"))
async def get_format(callback: CallbackQuery, state: FSMContext, user):
    if not user or user.role not in {"admin", "mario"}:
        return

    await state.update_data(format=callback.data.split(":")[1])
    await state.set_state(CreateMeeting.waiting_for_location)
    await callback.message.edit_text(
        "Шаг 4: укажите место собрания или отправьте «нет».",
        reply_markup=meeting_create_back_kb(),
    )
    await callback.answer()


@router.message(CreateMeeting.waiting_for_location)
async def get_location(message: Message, state: FSMContext, user):
    if not user or user.role not in {"admin", "mario"}:
        return

    location = None if (message.text or "").strip().lower() == "нет" else (message.text or "").strip()
    await state.update_data(location=location)
    await state.set_state(CreateMeeting.waiting_for_description)
    await message.answer(
        "Шаг 5: добавьте описание собрания или отправьте «нет».",
        reply_markup=meeting_create_back_kb(),
    )


@router.message(CreateMeeting.waiting_for_description)
async def finish_meeting(message: Message, state: FSMContext, user):
    if not user or user.role not in {"admin", "mario"}:
        return

    data = await state.get_data()
    description = None if (message.text or "").strip().lower() == "нет" else (message.text or "").strip()
    try:
        meeting_dt = datetime.strptime(f"{data['date']} {data['time']}", "%d.%m.%Y %H:%M")
    except ValueError:
        await message.answer("⚠ Неверные дата или время собрания. Запустите создание заново.")
        await state.clear()
        return

    if meeting_dt <= datetime.now():
        await message.answer("⚠ Дата и время собрания уже в прошлом. Создайте собрание заново с корректным временем.")
        await state.clear()
        return

    season = await get_active_season()
    if not season:
        await message.answer("⚠ Нет активной смены. Сначала запустите новую смену.")
        await state.clear()
        return

    async with async_session() as session:
        meeting = Meeting(
            season_id=season.id,
            date=data["date"],
            time=data["time"],
            format=data["format"],
            location=data["location"],
            description=description,
            created_by=user.id,
        )
        session.add(meeting)
        await session.commit()
        await session.refresh(meeting)

    text = (
        "📅 Собрание команды\n\n"
        f"Дата: {data['date']}\n"
        f"Время: {data['time']}\n"
        f"Формат: {data['format']}\n"
    )
    if data["location"]:
        text += f"Место: {data['location']}\n"
    if description:
        text += f"\nОписание:\n{description}"

    chat_posted = False
    if CHAT_ID:
        try:
            await bot.send_message(CHAT_ID, text)
            chat_posted = True
        except Exception:
            chat_posted = False

    try:
        remind_minutes = await get_int_setting("remind_meeting_minutes", 60)
        remind_at = meeting_dt - timedelta(minutes=remind_minutes)
        if remind_at > datetime.now() and CHAT_ID:
            scheduler.add_job(
                send_meeting_reminder,
                trigger="date",
                run_date=remind_at,
                args=[meeting.id],
                id=f"meeting_chat_{meeting.id}",
                replace_existing=True,
            )
    except ValueError:
        await message.answer("⚠ Не удалось поставить напоминание: неверные дата или время.")

    await state.clear()
    if chat_posted:
        await message.answer(
            "✅ Собрание успешно создано.\n"
            "Информация опубликована, напоминание поставлено в расписание.",
            reply_markup=add_homework_for_meeting_kb(meeting.id),
        )
    else:
        await message.answer(
            "✅ Собрание успешно создано.\n"
            "Не удалось опубликовать сообщение в общий чат (проверьте CHAT_ID и права бота).\n"
            "Напоминание поставлено в расписание.",
            reply_markup=add_homework_for_meeting_kb(meeting.id),
        )


async def send_meeting_reminder(meeting_id: int):
    async with async_session() as session:
        result = await session.execute(select(Meeting).where(Meeting.id == meeting_id))
        meeting = result.scalar_one_or_none()

    if not meeting:
        return

    if CHAT_ID:
        await bot.send_message(CHAT_ID, f"⏰ Через 1 час собрание ({meeting.date} {meeting.time})")

    async with async_session() as session:
        hw_result = await session.execute(
            select(Homework).where(Homework.meeting_id == meeting.id).order_by(Homework.id.desc())
        )
        homework = hw_result.scalars().first()
        if not homework:
            return

        members_result = await session.execute(select(User).where(User.role == "member"))
        members = members_result.scalars().all()

        completed_result = await session.execute(
            select(HomeworkCompletion.user_id).where(HomeworkCompletion.homework_id == homework.id)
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
