from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from database.db import async_session
from database.models import UserActionLog


class ActivityLogMiddleware(BaseMiddleware):
    async def __call__(self, handler, event: TelegramObject, data):
        response = await handler(event, data)

        tg_user = None
        action_type = ""
        action_data = ""

        if isinstance(event, Message):
            tg_user = event.from_user
            action_type = "message"
            action_data = (event.text or event.caption or "[non-text message]").strip()
        elif isinstance(event, CallbackQuery):
            tg_user = event.from_user
            action_type = "callback"
            action_data = (event.data or "[no data]").strip()

        if tg_user and action_type:
            user = data.get("user")
            role_snapshot = user.role if user else None
            try:
                async with async_session() as session:
                    session.add(
                        UserActionLog(
                            tg_user_id=tg_user.id,
                            username=tg_user.username,
                            full_name=tg_user.full_name,
                            role_snapshot=role_snapshot,
                            action_type=action_type,
                            action_data=action_data[:1000],
                        )
                    )
                    await session.commit()
            except Exception:
                pass

        return response
