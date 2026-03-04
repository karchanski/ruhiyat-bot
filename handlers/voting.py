from datetime import datetime, timedelta

from aiogram import Router
from aiogram.types import CallbackQuery
from sqlalchemy import delete, func, select

from app.bot import bot
from app.config import ADMIN_IDS, CHAT_ID
from app.scheduler import scheduler
from database.db import async_session
from database.models import Idea, IdeaAnswer, IdeaChange, IdeaDiscussAck, IdeaVote, IdeaVoteMessage, Section, SectionField, User
from keyboards.voting import discuss_kb, final_vote_kb, open_vote_kb, vote_info_kb, vote_kb, votes_menu_kb
from utils.settings import get_int_setting
from utils.vote_cards import build_vote_card, refresh_vote_cards

router = Router()


def _remove_job_silent(job_id: str) -> None:
    try:
        scheduler.remove_job(job_id)
    except Exception:
        pass


@router.callback_query(lambda c: c.data.startswith("delete_idea:"))
async def delete_idea(callback: CallbackQuery, user):
    if not user or user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ только для башжитәк.", show_alert=True)
        return

    idea_id = int(callback.data.split(":")[1])

    async with async_session() as session:
        idea_result = await session.execute(select(Idea).where(Idea.id == idea_id))
        idea = idea_result.scalar_one_or_none()
        if not idea:
            await callback.answer("⚠ Идея уже удалена.", show_alert=True)
            return

        await session.execute(delete(IdeaAnswer).where(IdeaAnswer.idea_id == idea_id))
        await session.execute(delete(IdeaVote).where(IdeaVote.idea_id == idea_id))
        await session.execute(delete(IdeaDiscussAck).where(IdeaDiscussAck.idea_id == idea_id))
        await session.execute(delete(IdeaChange).where(IdeaChange.idea_id == idea_id))
        await session.execute(delete(IdeaVoteMessage).where(IdeaVoteMessage.idea_id == idea_id))
        await session.delete(idea)
        await session.commit()

    _remove_job_silent(f"idea_primary_{idea_id}")
    _remove_job_silent(f"idea_discuss_{idea_id}")
    _remove_job_silent(f"idea_final_{idea_id}")

    await callback.message.edit_text(
        f"🗑 Идея #{idea_id} удалена.\n"
        "Все связанные голоса и данные по этой идее очищены.",
        reply_markup=votes_menu_kb(),
    )
    await callback.answer("✅ Идея удалена.")


@router.callback_query(lambda c: c.data.startswith("open_vote:"))
async def open_vote_card(callback: CallbackQuery, user):
    if not user or user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ только для башжитәк.", show_alert=True)
        return

    idea_id = int(callback.data.split(":")[1])
    text, reply_markup = await build_vote_card(idea_id, user.id)
    if not text:
        await callback.answer("⚠ Идея не найдена.", show_alert=True)
        return

    await callback.message.edit_text(text, reply_markup=reply_markup, parse_mode="HTML")
    await callback.answer()


@router.callback_query(lambda c: c.data == "admin_votes")
async def open_votes(callback: CallbackQuery, user):
    if not user or user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ только для башжитәк.", show_alert=True)
        return

    async with async_session() as session:
        pending_result = await session.execute(
            select(func.count()).select_from(Idea).where(Idea.status.in_(["pending", "conflict_wait", "final_voting"]))
        )
        count = pending_result.scalar() or 0
        ideas_result = await session.execute(
            select(Idea).where(Idea.status.in_(["pending", "conflict_wait", "final_voting"])).order_by(Idea.id.desc())
        )
        ideas = ideas_result.scalars().all()

    if not ideas:
        await callback.message.edit_text(
            "🗳 Голосования по идеям\n\n"
            "Сейчас активных голосований нет.",
            reply_markup=votes_menu_kb(),
        )
        await callback.answer()
        return

    lines = [f"🗳 Голосования по идеям", f"Активных кейсов: {count}", ""]
    for idea in ideas[:20]:
        lines.append(f"• Идея #{idea.id} — {idea.status}")

    await callback.message.edit_text("\n".join(lines), reply_markup=votes_menu_kb())
    await callback.answer()


@router.callback_query(lambda c: c.data.startswith("vote:"))
async def handle_vote(callback: CallbackQuery, user):
    if not user or user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ только для башжитәк.", show_alert=True)
        return

    _, idea_id_raw, vote_value = callback.data.split(":")
    idea_id = int(idea_id_raw)

    async with async_session() as session:
        idea_result = await session.execute(select(Idea).where(Idea.id == idea_id))
        idea = idea_result.scalar_one_or_none()
        if not idea or idea.status not in {"pending", "conflict_wait"}:
            await callback.answer("⚠ Голосование уже закрыто или идея неактуальна.", show_alert=True)
            return

        exists_result = await session.execute(
            select(IdeaVote).where(
                IdeaVote.idea_id == idea_id,
                IdeaVote.admin_id == user.id,
                IdeaVote.vote_stage == "primary",
            )
        )
        if exists_result.scalar_one_or_none():
            await callback.answer("⚠ Ваш голос уже учтен. Повторное голосование недоступно.", show_alert=True)
            return

        session.add(IdeaVote(idea_id=idea_id, admin_id=user.id, vote_stage="primary", vote_value=vote_value))
        await session.commit()

        votes_result = await session.execute(
            select(IdeaVote.vote_value, func.count())
            .where(IdeaVote.idea_id == idea_id, IdeaVote.vote_stage == "primary")
            .group_by(IdeaVote.vote_value)
        )
        votes = dict(votes_result.all())

    approve_count = votes.get("approve", 0)
    reject_count = votes.get("reject", 0)

    if approve_count == 3:
        await finalize_idea(idea_id, approved=True)
        await refresh_vote_cards(idea_id)
        await callback.answer("✅ Решение принято: идея одобрена.")
        return

    if reject_count >= 2:
        await finalize_idea(idea_id, approved=False)
        await refresh_vote_cards(idea_id)
        await callback.answer("✅ Решение принято: идея отклонена.")
        return

    if approve_count == 2 and reject_count == 1:
        await switch_to_conflict(idea_id)
        await refresh_vote_cards(idea_id)
        await callback.answer("⚠ Конфликт голосов. Дождитесь этапа обсуждения.", show_alert=True)
        return

    await refresh_vote_cards(idea_id)
    await callback.answer("✅ Голос учтен.")


async def switch_to_conflict(idea_id: int):
    async with async_session() as session:
        idea_result = await session.execute(select(Idea).where(Idea.id == idea_id))
        idea = idea_result.scalar_one_or_none()
        if not idea:
            return

        idea.status = "conflict_wait"
        await session.execute(delete(IdeaDiscussAck).where(IdeaDiscussAck.idea_id == idea_id))
        await session.execute(delete(IdeaVote).where(IdeaVote.idea_id == idea_id, IdeaVote.vote_stage == "final"))

        admins_result = await session.execute(select(User).where(User.id.in_(ADMIN_IDS)))
        admins = admins_result.scalars().all()
        await session.commit()

    for admin in admins:
        try:
            await bot.send_message(
                admin.id,
                f"⚖ Конфликт по идее #{idea_id}. Обсудите вне бота и нажмите кнопку.",
                reply_markup=discuss_kb(idea_id),
            )
        except Exception:
            pass

    remind_minutes = await get_int_setting("remind_discuss_minutes", 60)
    scheduler.add_job(
        remind_discuss_pending,
        trigger="date",
        run_date=datetime.now() + timedelta(minutes=remind_minutes),
        args=[idea_id],
        id=f"idea_discuss_{idea_id}",
        replace_existing=True,
    )


@router.callback_query(lambda c: c.data.startswith("discussed:"))
async def discussed(callback: CallbackQuery, user):
    if not user or user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ только для башжитәк.", show_alert=True)
        return

    idea_id = int(callback.data.split(":")[1])

    async with async_session() as session:
        idea_result = await session.execute(select(Idea).where(Idea.id == idea_id))
        idea = idea_result.scalar_one_or_none()
        if not idea or idea.status != "conflict_wait":
            await callback.answer("⚠ Этап обсуждения уже завершен.", show_alert=True)
            return

        exists = await session.execute(
            select(IdeaDiscussAck).where(IdeaDiscussAck.idea_id == idea_id, IdeaDiscussAck.admin_id == user.id)
        )
        if not exists.scalar_one_or_none():
            session.add(IdeaDiscussAck(idea_id=idea_id, admin_id=user.id))
            await session.commit()

        ack_count_result = await session.execute(
            select(func.count()).select_from(IdeaDiscussAck).where(IdeaDiscussAck.idea_id == idea_id)
        )
        ack_count = ack_count_result.scalar() or 0

        admins_result = await session.execute(select(User).where(User.id.in_(ADMIN_IDS)))
        admins = admins_result.scalars().all()

        if ack_count == 3:
            idea.status = "final_voting"
            await session.commit()

    await callback.answer("✅ Отметка «Обсудили» сохранена.")
    await refresh_vote_cards(idea_id)

    if ack_count == 3:
        for admin in admins:
            try:
                await bot.send_message(
                    admin.id,
                    f"🧾 Финальное голосование по идее #{idea_id}",
                    reply_markup=final_vote_kb(idea_id),
                )
            except Exception:
                pass

        remind_minutes = await get_int_setting("remind_final_minutes", 60)
        scheduler.add_job(
            remind_final_vote,
            trigger="date",
            run_date=datetime.now() + timedelta(minutes=remind_minutes),
            args=[idea_id],
            id=f"idea_final_{idea_id}",
            replace_existing=True,
        )


@router.callback_query(lambda c: c.data.startswith("final:"))
async def handle_final_vote(callback: CallbackQuery, user):
    if not user or user.role not in {"admin", "mario"}:
        await callback.answer("⛔ Доступ только для башжитәк.", show_alert=True)
        return

    _, idea_id_raw, vote_value = callback.data.split(":")
    idea_id = int(idea_id_raw)

    async with async_session() as session:
        idea_result = await session.execute(select(Idea).where(Idea.id == idea_id))
        idea = idea_result.scalar_one_or_none()
        if not idea or idea.status != "final_voting":
            await callback.answer("⚠ Финальное голосование уже закрыто.", show_alert=True)
            return

        exists = await session.execute(
            select(IdeaVote).where(
                IdeaVote.idea_id == idea_id,
                IdeaVote.admin_id == user.id,
                IdeaVote.vote_stage == "final",
            )
        )
        if exists.scalar_one_or_none():
            await callback.answer("⚠ Ваш финальный голос уже учтен.", show_alert=True)
            return

        session.add(IdeaVote(idea_id=idea_id, admin_id=user.id, vote_stage="final", vote_value=vote_value))
        await session.commit()

        votes_result = await session.execute(
            select(IdeaVote.vote_value, func.count())
            .where(IdeaVote.idea_id == idea_id, IdeaVote.vote_stage == "final")
            .group_by(IdeaVote.vote_value)
        )
        votes = dict(votes_result.all())

        total_result = await session.execute(
            select(func.count()).select_from(IdeaVote).where(IdeaVote.idea_id == idea_id, IdeaVote.vote_stage == "final")
        )
        total_final = total_result.scalar() or 0

    if votes.get("approve", 0) == 3:
        await finalize_idea(idea_id, approved=True)
        await refresh_vote_cards(idea_id)
        await callback.answer("✅ Итог зафиксирован: идея одобрена.")
        return

    if votes.get("reject", 0) == 3:
        await finalize_idea(idea_id, approved=False)
        await refresh_vote_cards(idea_id)
        await callback.answer("✅ Итог зафиксирован: идея отклонена.")
        return

    if total_final == 3:
        await move_to_final_waiting(idea_id)
        await refresh_vote_cards(idea_id)
        await callback.answer("⚠ Финальные голоса не совпали. Нужен повторный этап обсуждения.", show_alert=True)
        return

    await refresh_vote_cards(idea_id)
    await callback.answer("✅ Финальный голос учтен.")


async def move_to_final_waiting(idea_id: int):
    async with async_session() as session:
        idea_result = await session.execute(select(Idea).where(Idea.id == idea_id))
        idea = idea_result.scalar_one_or_none()
        if not idea:
            return

        idea.status = "conflict_wait"
        await session.execute(delete(IdeaDiscussAck).where(IdeaDiscussAck.idea_id == idea_id))
        await session.execute(delete(IdeaVote).where(IdeaVote.idea_id == idea_id, IdeaVote.vote_stage == "final"))

        admins_result = await session.execute(select(User).where(User.id.in_(ADMIN_IDS)))
        admins = admins_result.scalars().all()
        await session.commit()

    for admin in admins:
        try:
            await bot.send_message(
                admin.id,
                f"⚠ Финальные голоса по идее #{idea_id} не совпали. Обсудите ещё раз и нажмите 'Обсудили'.",
                reply_markup=discuss_kb(idea_id),
            )
        except Exception:
            pass


async def remind_discuss_pending(idea_id: int):
    async with async_session() as session:
        idea_result = await session.execute(select(Idea).where(Idea.id == idea_id))
        idea = idea_result.scalar_one_or_none()
        if not idea or idea.status != "conflict_wait":
            return

        ack_count_result = await session.execute(
            select(func.count()).select_from(IdeaDiscussAck).where(IdeaDiscussAck.idea_id == idea_id)
        )
        ack_count = ack_count_result.scalar() or 0
        if ack_count >= 3:
            return

        admins_result = await session.execute(select(User).where(User.id.in_(ADMIN_IDS)))
        admins = admins_result.scalars().all()

    for admin in admins:
        try:
            await bot.send_message(admin.id, f"⏰ Напоминание: идея #{idea_id} ждёт отметки 'обсудили'.")
        except Exception:
            pass


async def remind_final_vote(idea_id: int):
    async with async_session() as session:
        idea_result = await session.execute(select(Idea).where(Idea.id == idea_id))
        idea = idea_result.scalar_one_or_none()
        if not idea or idea.status != "final_voting":
            return

        count_result = await session.execute(
            select(func.count()).select_from(IdeaVote).where(IdeaVote.idea_id == idea_id, IdeaVote.vote_stage == "final")
        )
        count = count_result.scalar() or 0
        if count >= 3:
            return

        admins_result = await session.execute(select(User).where(User.id.in_(ADMIN_IDS)))
        admins = admins_result.scalars().all()

    for admin in admins:
        try:
            await bot.send_message(
                admin.id,
                f"⏰ Напоминание: финальное голосование по идее #{idea_id} не завершено.",
                reply_markup=open_vote_kb(idea_id),
            )
        except Exception:
            pass


async def finalize_idea(idea_id: int, approved: bool):
    async with async_session() as session:
        idea_result = await session.execute(select(Idea).where(Idea.id == idea_id))
        idea = idea_result.scalar_one_or_none()
        if not idea:
            return

        idea.status = "approved" if approved else "rejected"
        await session.commit()

        if not approved:
            return

        section_result = await session.execute(select(Section).where(Section.id == idea.section_id))
        section = section_result.scalar_one_or_none()

        answers_result = await session.execute(
            select(IdeaAnswer, SectionField)
            .join(SectionField, IdeaAnswer.field_id == SectionField.id)
            .where(IdeaAnswer.idea_id == idea_id)
            .order_by(SectionField.order_index)
        )
        answers = answers_result.all()

    if not CHAT_ID:
        return

    lines = ["📢 <b>Новая идея</b>"]
    lines.append(f"📚 Раздел: <b>{section.name if section else '-'}</b>")
    lines.append("")

    for answer, field in answers:
        lines.append(f"<b>{field.field_name}:</b>")
        lines.append(answer.value)
        lines.append("")

    await bot.send_message(CHAT_ID, "\n".join(lines), parse_mode="HTML")
