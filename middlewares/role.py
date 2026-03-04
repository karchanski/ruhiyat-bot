from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject
from sqlalchemy import select

from app.config import ADMIN_IDS, MARIO_ID
from database.db import async_session
from database.models import User


class RoleMiddleware(BaseMiddleware):
    async def __call__(self, handler, event: TelegramObject, data):
        tg_user = None
        if isinstance(event, Message):
            tg_user = event.from_user
        elif isinstance(event, CallbackQuery):
            tg_user = event.from_user

        if not tg_user:
            data["user"] = None
            return await handler(event, data)

        async with async_session() as session:
            result = await session.execute(select(User).where(User.id == tg_user.id))
            user = result.scalar_one_or_none()

            # /start is mandatory: do not auto-create users here.
            if user:
                # Role mapping priority:
                # 1) MARIO_ID is always mario
                # 2) ADMIN_IDS are always admin
                # 3) others keep assigned role or fallback to member
                desired_role = user.role or "member"
                if tg_user.id == MARIO_ID:
                    desired_role = "mario"
                elif tg_user.id in ADMIN_IDS:
                    desired_role = "admin"
                updated = False
                if user.role != desired_role:
                    user.role = desired_role
                    updated = True
                if user.username != tg_user.username:
                    user.username = tg_user.username
                    updated = True
                if user.full_name != tg_user.full_name:
                    user.full_name = tg_user.full_name
                    updated = True
                if updated:
                    await session.commit()

            data["user"] = user

        return await handler(event, data)
