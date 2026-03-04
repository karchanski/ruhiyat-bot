from datetime import date, datetime, timedelta

from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import and_, func, select

from app.bot import bot
from app.config import ADMIN_IDS
from app.scheduler import scheduler
from database.db import async_session
from database.models import Idea, IdeaAnswer, IdeaChange, IdeaVote, Section, SectionField, User
from keyboards.users import sections_choose_kb, suggest_changes_kb, user_main_kb
from keyboards.voting import open_vote_kb, vote_kb
from states.idea_states import CreateIdea
from utils.season import get_active_season
from utils.settings import get_int_setting, get_setting
from utils.vote_cards import build_vote_card, refresh_vote_cards, upsert_vote_card_message

router = Router()

ACTIVE_STATUSES = ["pending", "approved"]


@router.callback_query(lambda c: c.data == "choose_section")
async def choose_section(callback: CallbackQuery, user):
    if not user or user.role != "member":
        await callback.answer("⛔ Доступно только для әйдаман.", show_alert=True)
        return

    async with async_session() as session:
        result = await session.execute(select(Section).where(Section.is_active.is_(True)).order_by(Section.id.desc()))
        sections = result.scalars().all()

    if not sections:
        idea_label = await get_setting("btn_idea_label")
        meetings_label = await get_setting("btn_meetings_label")
        await callback.message.edit_text(
            "📭 Разделы для идей пока не настроены.\n"
            "Обратитесь к башжитәк, чтобы они добавили разделы и вопросы.",
            reply_markup=user_main_kb(idea_label=idea_label, meetings_label=meetings_label),
        )
        await callback.answer()
        return

    items = [(section.id, section.name) for section in sections]
    await callback.message.edit_text(
        "💡 Предложение идеи\n\n"
        "Выберите раздел, в который хотите отправить идею.\n"
        "После выбора бот задаст вопросы по форме.",
        reply_markup=sections_choose_kb(items),
    )
    await callback.answer()


@router.callback_query(lambda c: c.data == "back_user_main")
async def back_user_main(callback: CallbackQuery, user):
    if not user or user.role != "member":
        await callback.answer("⛔ Доступно только для әйдаман.", show_alert=True)
        return

    member_text = await get_setting("text_member_menu")
    idea_label = await get_setting("btn_idea_label")
    meetings_label = await get_setting("btn_meetings_label")
    await callback.message.edit_text(
        member_text,
        reply_markup=user_main_kb(idea_label=idea_label, meetings_label=meetings_label),
    )
    await callback.answer()


@router.callback_query(lambda c: c.data.startswith("start_idea:"))
async def start_idea(callback: CallbackQuery, state: FSMContext, user):
    if not user or user.role != "member":
        return

    section_id = int(callback.data.split(":")[1])
    season = await get_active_season()
    if not season:
        await callback.answer("⚠ Нет активной смены. Сейчас отправка идей недоступна.", show_alert=True)
        return

    async with async_session() as session:
        active_count_result = await session.execute(
            select(func.count()).select_from(Idea).where(
                and_(
                    Idea.section_id == section_id,
                    Idea.season_id == season.id,
                    Idea.status.in_(ACTIVE_STATUSES),
                )
            )
        )
        active_count = active_count_result.scalar() or 0

        if active_count >= 5:
            await callback.answer("⚠ В этом разделе уже 5 активных идей. Попробуйте позже.", show_alert=True)
            return

        day_start = datetime.combine(date.today(), datetime.min.time())
        day_end = day_start + timedelta(days=1)

        user_count_result = await session.execute(
            select(func.count()).select_from(Idea).where(
                and_(
                    Idea.author_id == user.id,
                    Idea.section_id == section_id,
                    Idea.season_id == season.id,
                    Idea.created_at >= day_start,
                    Idea.created_at < day_end,
                )
            )
        )
        if (user_count_result.scalar() or 0) >= 5:
            await callback.answer("⚠ Лимит достигнут: не более 5 идей в день в одном разделе.", show_alert=True)
            return

        fields_result = await session.execute(
            select(SectionField)
            .where(SectionField.section_id == section_id)
            .order_by(SectionField.order_index)
        )
        fields = fields_result.scalars().all()

    if not fields:
        await callback.answer("⚠ Для этого раздела пока не настроены вопросы. Обратитесь к башжитәк.", show_alert=True)
        return

    await state.update_data(
        section_id=section_id,
        season_id=season.id,
        fields=[(f.id, f.field_name) for f in fields],
        answers=[],
        form_chat_id=callback.message.chat.id,
        form_message_id=callback.message.message_id,
    )
    await state.set_state(CreateIdea.answering)
    await callback.message.edit_text(
        "📝 Заполнение формы идеи\n\n"
        f"Вопрос 1:\n{fields[0].field_name}"
    )
    await callback.answer()


@router.message(CreateIdea.answering)
async def process_answer(message: Message, state: FSMContext, user):
    if not user or user.role != "member":
        return

    data = await state.get_data()
    fields = data["fields"]
    answers = data["answers"]

    current_index = len(answers)
    if current_index >= len(fields):
        await state.clear()
        await message.answer("⚠ Сессия формы сброшена. Начните заново.")
        return

    answer_text = (message.text or "").strip()
    if not answer_text:
        await message.answer("⚠ Ответ не может быть пустым.")
        return

    field_id, _ = fields[current_index]
    answers.append((field_id, answer_text))

    if current_index + 1 < len(fields):
        await state.update_data(answers=answers)
        form_chat_id = data.get("form_chat_id", message.chat.id)
        form_message_id = data.get("form_message_id")
        if form_message_id:
            await bot.edit_message_text(
                f"📝 Заполнение формы идеи\n\n"
                f"Вопрос {current_index + 2}:\n{fields[current_index + 1][1]}",
                chat_id=form_chat_id,
                message_id=form_message_id,
            )
        else:
            await message.answer(f"Следующий вопрос:\n{fields[current_index + 1][1]}")
        return

    async with async_session() as session:
        idea = Idea(section_id=data["section_id"], season_id=data["season_id"], author_id=user.id, status="pending")
        session.add(idea)
        await session.flush()

        for fid, value in answers:
            session.add(IdeaAnswer(idea_id=idea.id, field_id=fid, value=value))

        admins_result = await session.execute(select(User).where(User.id.in_(ADMIN_IDS)))
        admins = admins_result.scalars().all()

        section_result = await session.execute(select(Section).where(Section.id == data["section_id"]))
        section = section_result.scalar_one_or_none()

        await session.commit()
        idea_id = idea.id

    for admin in admins:
        text, markup = await build_vote_card(idea_id, admin.id)
        if not text:
            continue
        try:
            sent = await bot.send_message(
                admin.id,
                text,
                reply_markup=markup,
                parse_mode="HTML",
            )
            await upsert_vote_card_message(idea_id, admin.id, sent.chat.id, sent.message_id)
        except Exception:
            pass

    remind_minutes = await get_int_setting("remind_primary_minutes", 60)
    scheduler.add_job(
        remind_admins_primary_vote,
        trigger="date",
        run_date=datetime.now() + timedelta(minutes=remind_minutes),
        args=[idea_id],
        id=f"idea_primary_{idea_id}",
        replace_existing=True,
    )

    await refresh_vote_cards(idea_id)

    form_chat_id = data.get("form_chat_id", message.chat.id)
    form_message_id = data.get("form_message_id")
    if form_message_id:
        await bot.edit_message_text(
            "✅ Идея отправлена на голосование башжитәк.\n"
            "Если нужно, вы можете отправить уточнения через кнопку ниже.",
            chat_id=form_chat_id,
            message_id=form_message_id,
            reply_markup=suggest_changes_kb(idea_id),
        )
    else:
        await message.answer(
            "✅ Идея отправлена на голосование башжитәк.\n"
            "Если нужно, вы можете отправить уточнения через кнопку ниже.",
            reply_markup=suggest_changes_kb(idea_id),
        )
    await state.clear()


@router.callback_query(lambda c: c.data.startswith("suggest_change:"))
async def suggest_change_start(callback: CallbackQuery, state: FSMContext, user):
    if not user or user.role != "member":
        await callback.answer("⛔ Доступно только для әйдаман.", show_alert=True)
        return

    idea_id = int(callback.data.split(":")[1])

    async with async_session() as session:
        result = await session.execute(select(Idea).where(Idea.id == idea_id, Idea.author_id == user.id, Idea.status == "pending"))
        idea = result.scalar_one_or_none()

    if not idea:
        await callback.answer("⚠ Можно изменять только свою идею со статусом pending.", show_alert=True)
        return

    await state.update_data(change_idea_id=idea_id)
    await state.set_state(CreateIdea.waiting_change_text)
    await callback.message.answer(
        "✍️ Опишите, какие изменения вы хотите внести в идею.\n"
        "Ваш текст будет отправлен башжитәк."
    )
    await callback.answer()


@router.message(CreateIdea.waiting_change_text)
async def suggest_change_finish(message: Message, state: FSMContext, user):
    if not user or user.role != "member":
        return

    data = await state.get_data()
    idea_id = data.get("change_idea_id")
    text = (message.text or "").strip()
    if not text:
        await message.answer("⚠ Текст изменений не может быть пустым.")
        return

    async with async_session() as session:
        idea_result = await session.execute(select(Idea).where(Idea.id == idea_id, Idea.author_id == user.id))
        idea = idea_result.scalar_one_or_none()
        if not idea:
            await state.clear()
            await message.answer("⚠ Идея не найдена.")
            return

        session.add(IdeaChange(idea_id=idea.id, author_id=user.id, text=text))

        admins_result = await session.execute(select(User).where(User.id.in_(ADMIN_IDS)))
        admins = admins_result.scalars().all()
        await session.commit()

    for admin in admins:
        try:
            await bot.send_message(
                admin.id,
                f"✏️ Запрос на изменения по идее #{idea_id}\nОт: @{user.username or user.id}\n\n{text}",
            )
        except Exception:
            pass

    await state.clear()
    await message.answer("✅ Изменения отправлены башжитәк.")


async def remind_admins_primary_vote(idea_id: int):
    async with async_session() as session:
        idea_result = await session.execute(select(Idea).where(Idea.id == idea_id))
        idea = idea_result.scalar_one_or_none()
        if not idea or idea.status != "pending":
            return

        votes_count = await session.execute(
            select(func.count()).select_from(IdeaVote).where(IdeaVote.idea_id == idea_id, IdeaVote.vote_stage == "primary")
        )
        count = votes_count.scalar() or 0
        if count >= 3:
            return

        admins_result = await session.execute(select(User).where(User.id.in_(ADMIN_IDS)))
        admins = admins_result.scalars().all()

    for admin in admins:
        try:
            await bot.send_message(
                admin.id,
                f"⏰ Напоминание: голосование по идее #{idea_id} не завершено.",
                reply_markup=open_vote_kb(idea_id),
            )
        except Exception:
            pass
