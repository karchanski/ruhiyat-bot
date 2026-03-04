from html import escape

from sqlalchemy import select

from app.bot import bot
from app.config import ADMIN_IDS
from database.db import async_session
from database.models import (
    Idea,
    IdeaAnswer,
    IdeaDiscussAck,
    IdeaVote,
    IdeaVoteMessage,
    Section,
    SectionField,
    User,
)
from keyboards.voting import discuss_kb, final_vote_kb, vote_info_kb, vote_kb


def _admin_alias(idx: int) -> str:
    return f"БЖ{idx}"


async def upsert_vote_card_message(idea_id: int, admin_id: int, chat_id: int, message_id: int) -> None:
    async with async_session() as session:
        existing_result = await session.execute(
            select(IdeaVoteMessage).where(IdeaVoteMessage.idea_id == idea_id, IdeaVoteMessage.admin_id == admin_id)
        )
        existing = existing_result.scalar_one_or_none()
        if existing:
            existing.chat_id = chat_id
            existing.message_id = message_id
        else:
            session.add(
                IdeaVoteMessage(
                    idea_id=idea_id,
                    admin_id=admin_id,
                    chat_id=chat_id,
                    message_id=message_id,
                )
            )
        await session.commit()


async def build_vote_card(idea_id: int, viewer_admin_id: int):
    async with async_session() as session:
        idea_result = await session.execute(select(Idea).where(Idea.id == idea_id))
        idea = idea_result.scalar_one_or_none()
        if not idea:
            return None, None

        section_result = await session.execute(select(Section).where(Section.id == idea.section_id))
        section = section_result.scalar_one_or_none()

        author_result = await session.execute(select(User).where(User.id == idea.author_id))
        author = author_result.scalar_one_or_none()
        author_text = f"@{author.username}" if author and author.username else f"ID {idea.author_id}"

        answers_result = await session.execute(
            select(IdeaAnswer, SectionField)
            .join(SectionField, IdeaAnswer.field_id == SectionField.id)
            .where(IdeaAnswer.idea_id == idea_id)
            .order_by(SectionField.order_index)
        )
        answers = answers_result.all()

        primary_votes_result = await session.execute(
            select(IdeaVote.admin_id, IdeaVote.vote_value).where(
                IdeaVote.idea_id == idea_id,
                IdeaVote.vote_stage == "primary",
            )
        )
        primary_votes = {admin_id: vote for admin_id, vote in primary_votes_result.all()}

        final_votes_result = await session.execute(
            select(IdeaVote.admin_id, IdeaVote.vote_value).where(
                IdeaVote.idea_id == idea_id,
                IdeaVote.vote_stage == "final",
            )
        )
        final_votes = {admin_id: vote for admin_id, vote in final_votes_result.all()}

        acks_result = await session.execute(select(IdeaDiscussAck.admin_id).where(IdeaDiscussAck.idea_id == idea_id))
        discuss_acks = {row[0] for row in acks_result.all()}

    if idea.status == "final_voting":
        stage = "final"
        current_votes = final_votes
        stage_title = "финальное голосование"
    else:
        stage = "primary"
        current_votes = primary_votes
        stage_title = "первичное голосование"

    lines = [
        f"📦 <b>Идея #{idea.id}</b>",
        "━━━━━━━━━━━━━━━━━━",
        "",
        f"📚 Раздел: {escape(section.name) if section else '-'}",
        f"👤 Автор: {escape(author_text)}",
        "",
        "━━━━━━━━━━━━━━━━━━",
        "📝 <b>Описание идеи</b>",
        "",
    ]

    for answer, field in answers:
        lines.append(f"🔹 <b>{escape(field.field_name)}:</b>")
        lines.append(escape(answer.value))
        lines.append("")

    lines.extend(
        [
            "━━━━━━━━━━━━━━━━━━",
            f"🗳 <b>{stage_title.title()}</b>",
            "",
        ]
    )

    for idx, admin_id in enumerate(ADMIN_IDS, start=1):
        vote_value = current_votes.get(admin_id)
        if vote_value == "approve":
            status_text = "🟢 Одобрил"
        elif vote_value == "reject":
            status_text = "🔴 Отклонил"
        else:
            status_text = "⏳ Ожидает"
        lines.append(f"👑 {_admin_alias(idx)} — {status_text}")

    if idea.status == "conflict_wait":
        lines.extend(
            [
                "",
                "━━━━━━━━━━━━━━━━━━",
                f"🤝 Обсуждение подтверждено: {len(discuss_acks)}/3",
            ]
        )

    reply_markup = vote_info_kb(idea_id)
    if idea.status in {"pending", "conflict_wait"}:
        if viewer_admin_id not in primary_votes and idea.status == "pending":
            reply_markup = vote_kb(idea_id)
        elif idea.status == "conflict_wait" and viewer_admin_id not in discuss_acks:
            reply_markup = discuss_kb(idea_id)
    elif idea.status == "final_voting":
        if viewer_admin_id not in final_votes:
            reply_markup = final_vote_kb(idea_id)

    return "\n".join(lines), reply_markup


async def refresh_vote_cards(idea_id: int) -> None:
    async with async_session() as session:
        cards_result = await session.execute(select(IdeaVoteMessage).where(IdeaVoteMessage.idea_id == idea_id))
        cards = cards_result.scalars().all()

    for card in cards:
        text, markup = await build_vote_card(idea_id, card.admin_id)
        if not text:
            continue
        try:
            await bot.edit_message_text(
                text,
                chat_id=card.chat_id,
                message_id=card.message_id,
                reply_markup=markup,
                parse_mode="HTML",
            )
        except Exception:
            pass
