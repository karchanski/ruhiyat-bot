import asyncio
import logging
from datetime import datetime, timedelta

from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from sqlalchemy import inspect, select, text

from app.bot import bot
from app.scheduler import scheduler
from database.db import async_session
from database.db import engine
from database.models import Base, Homework, Idea, IdeaDiscussAck, IdeaVote, Meeting
from handlers import admin_panel, auth, fields, homework, ideas, mario, meetings, reports, season, sections, voting
from middlewares.activity import ActivityLogMiddleware
from middlewares.role import RoleMiddleware
from utils.settings import get_int_setting

dp = Dispatcher(storage=MemoryStorage())


async def create_tables() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def migrate_legacy_schema() -> None:
    async with engine.begin() as conn:
        async def ensure_column(table: str, column: str, ddl: str):
            def _columns(sync_conn):
                return {c["name"] for c in inspect(sync_conn).get_columns(table)}

            columns = await conn.run_sync(_columns)
            if column not in columns:
                await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {ddl}"))

        await ensure_column("ideas", "season_id", "season_id INTEGER")
        await ensure_column("meetings", "season_id", "season_id INTEGER")
        await ensure_column("homeworks", "season_id", "season_id INTEGER")
        await ensure_column("idea_votes", "created_at", "created_at DATETIME")
        await ensure_column("homework_completions", "created_at", "created_at DATETIME")

        await conn.execute(text("UPDATE users SET role = 'member' WHERE role = 'aydaman'"))

        # Allow duplicate season names (SQLite table was previously created with UNIQUE(name)).
        dialect_name = conn.dialect.name
        if dialect_name == "sqlite":
            index_rows = await conn.execute(text("PRAGMA index_list('seasons')"))
            index_rows = index_rows.fetchall()
            has_unique_name = False
            for row in index_rows:
                idx_name = row[1]
                is_unique = row[2]
                if not is_unique:
                    continue
                cols = await conn.execute(text(f"PRAGMA index_info('{idx_name}')"))
                cols = [c[2] for c in cols.fetchall()]
                if cols == ["name"]:
                    has_unique_name = True
                    break

            if has_unique_name:
                await conn.execute(text("PRAGMA foreign_keys=OFF"))
                await conn.execute(
                    text(
                        """
                        CREATE TABLE IF NOT EXISTS seasons_new (
                            id INTEGER PRIMARY KEY,
                            name VARCHAR(100) NOT NULL,
                            is_active BOOLEAN NOT NULL DEFAULT 1,
                            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                        )
                        """
                    )
                )
                await conn.execute(
                    text(
                        "INSERT INTO seasons_new (id, name, is_active, created_at) "
                        "SELECT id, name, is_active, created_at FROM seasons"
                    )
                )
                await conn.execute(text("DROP TABLE seasons"))
                await conn.execute(text("ALTER TABLE seasons_new RENAME TO seasons"))
                await conn.execute(text("PRAGMA foreign_keys=ON"))


async def restore_scheduled_jobs() -> None:
    now = datetime.now()
    primary_minutes = await get_int_setting("remind_primary_minutes", 60)
    discuss_minutes = await get_int_setting("remind_discuss_minutes", 60)
    final_minutes = await get_int_setting("remind_final_minutes", 60)
    meeting_minutes = await get_int_setting("remind_meeting_minutes", 60)
    homework_minutes = await get_int_setting("remind_homework_minutes", 120)
    async with async_session() as session:
        # Pending primary voting reminders.
        pending_ideas = (
            await session.execute(select(Idea).where(Idea.status == "pending").order_by(Idea.id.desc()))
        ).scalars().all()
        for idea_obj in pending_ideas:
            vote_count = (
                await session.execute(
                    select(text("count(*)")).select_from(IdeaVote).where(
                        IdeaVote.idea_id == idea_obj.id, IdeaVote.vote_stage == "primary"
                    )
                )
            ).scalar() or 0
            if vote_count >= 3:
                continue
            run_at = (idea_obj.created_at or now) + timedelta(minutes=primary_minutes)
            if run_at <= now:
                run_at = now + timedelta(minutes=1)
            scheduler.add_job(
                ideas.remind_admins_primary_vote,
                trigger="date",
                run_date=run_at,
                args=[idea_obj.id],
                id=f"idea_primary_{idea_obj.id}",
                replace_existing=True,
            )

        # Conflict discuss reminders.
        conflict_ideas = (
            await session.execute(select(Idea).where(Idea.status == "conflict_wait").order_by(Idea.id.desc()))
        ).scalars().all()
        for idea_obj in conflict_ideas:
            ack_count = (
                await session.execute(
                    select(text("count(*)")).select_from(IdeaDiscussAck).where(IdeaDiscussAck.idea_id == idea_obj.id)
                )
            ).scalar() or 0
            if ack_count >= 3:
                continue
            scheduler.add_job(
                voting.remind_discuss_pending,
                trigger="date",
                run_date=now + timedelta(minutes=discuss_minutes),
                args=[idea_obj.id],
                id=f"idea_discuss_{idea_obj.id}",
                replace_existing=True,
            )

        # Final voting reminders.
        final_ideas = (
            await session.execute(select(Idea).where(Idea.status == "final_voting").order_by(Idea.id.desc()))
        ).scalars().all()
        for idea_obj in final_ideas:
            final_count = (
                await session.execute(
                    select(text("count(*)")).select_from(IdeaVote).where(
                        IdeaVote.idea_id == idea_obj.id, IdeaVote.vote_stage == "final"
                    )
                )
            ).scalar() or 0
            if final_count >= 3:
                continue
            scheduler.add_job(
                voting.remind_final_vote,
                trigger="date",
                run_date=now + timedelta(minutes=final_minutes),
                args=[idea_obj.id],
                id=f"idea_final_{idea_obj.id}",
                replace_existing=True,
            )

        # Meeting reminders.
        meetings_rows = (await session.execute(select(Meeting))).scalars().all()
        for meeting_obj in meetings_rows:
            try:
                meeting_dt = datetime.strptime(f"{meeting_obj.date} {meeting_obj.time}", "%d.%m.%Y %H:%M")
            except ValueError:
                continue
            remind_at = meeting_dt - timedelta(minutes=meeting_minutes)
            if remind_at <= now:
                continue
            scheduler.add_job(
                meetings.send_meeting_reminder,
                trigger="date",
                run_date=remind_at,
                args=[meeting_obj.id],
                id=f"meeting_chat_{meeting_obj.id}",
                replace_existing=True,
            )

        # Homework reminders for members.
        homeworks_rows = (await session.execute(select(Homework))).scalars().all()
        for hw in homeworks_rows:
            try:
                deadline_dt = datetime.strptime(hw.deadline, "%d.%m.%Y %H:%M")
            except ValueError:
                continue
            member_remind = deadline_dt - timedelta(minutes=homework_minutes)
            if member_remind <= now:
                continue
            scheduler.add_job(
                homework.remind_homework_members,
                trigger="date",
                run_date=member_remind,
                args=[hw.id],
                id=f"hw_member_{hw.id}",
                replace_existing=True,
            )


def register_routers() -> None:
    dp.include_router(auth.router)
    dp.include_router(mario.router)
    dp.include_router(admin_panel.router)
    dp.include_router(season.router)
    dp.include_router(sections.router)
    dp.include_router(fields.router)
    dp.include_router(reports.router)
    dp.include_router(ideas.router)
    dp.include_router(voting.router)
    dp.include_router(meetings.router)
    dp.include_router(homework.router)


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    dp.message.middleware(RoleMiddleware())
    dp.callback_query.middleware(RoleMiddleware())
    dp.message.middleware(ActivityLogMiddleware())
    dp.callback_query.middleware(ActivityLogMiddleware())

    register_routers()
    await create_tables()
    await migrate_legacy_schema()

    if not scheduler.running:
        scheduler.start()
    await restore_scheduled_jobs()

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
