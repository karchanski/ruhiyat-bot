from sqlalchemy import select, update

from database.db import async_session
from database.models import Season


async def get_active_season():
    async with async_session() as session:
        result = await session.execute(select(Season).where(Season.is_active.is_(True)))
        return result.scalar_one_or_none()


async def start_new_season(name: str) -> Season:
    async with async_session() as session:
        await session.execute(update(Season).values(is_active=False))
        season = Season(name=name.strip(), is_active=True)
        session.add(season)
        await session.commit()
        await session.refresh(season)
        return season
