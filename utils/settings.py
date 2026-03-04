from typing import Optional

from sqlalchemy import select

from database.db import async_session
from database.models import BotSetting

DEFAULT_SETTINGS = {
    "text_admin_panel": (
        "👑 Добро пожаловать в панель башжитәк.\n\n"
        "Здесь вы можете:\n"
        "• управлять разделами и вопросами для идей;\n"
        "• проводить голосования по идеям;\n"
        "• создавать собрания и отслеживать расписание;\n"
        "• выдавать домашки и смотреть отчеты;\n"
        "• запускать новую смену.\n\n"
        "Выберите раздел ниже:"
    ),
    "text_member_menu": (
        "👤 Добро пожаловать в меню әйдаман.\n\n"
        "Здесь вы можете:\n"
        "• предложить новую идею;\n"
        "• посмотреть собрания и домашки;\n"
        "• отмечать выполнение домашнего задания.\n\n"
        "Выберите действие:"
    ),
    "btn_idea_label": "💡 Предложить идею",
    "btn_meetings_label": "📅 Собрания",
    "remind_primary_minutes": "60",
    "remind_discuss_minutes": "60",
    "remind_final_minutes": "60",
    "remind_meeting_minutes": "60",
    "remind_homework_minutes": "120",
}


async def get_setting(key: str, default: Optional[str] = None) -> str:
    async with async_session() as session:
        result = await session.execute(select(BotSetting).where(BotSetting.key == key))
        setting = result.scalar_one_or_none()
        if setting:
            return setting.value
    if default is not None:
        return default
    return DEFAULT_SETTINGS.get(key, "")


async def get_int_setting(key: str, default: int) -> int:
    raw = await get_setting(key, str(default))
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return default
    if value < 0:
        return default
    return value


async def set_setting(key: str, value: str) -> None:
    async with async_session() as session:
        result = await session.execute(select(BotSetting).where(BotSetting.key == key))
        setting = result.scalar_one_or_none()
        if setting:
            setting.value = value
        else:
            session.add(BotSetting(key=key, value=value))
        await session.commit()


async def list_settings() -> list[tuple[str, str]]:
    async with async_session() as session:
        result = await session.execute(select(BotSetting).order_by(BotSetting.key.asc()))
        rows = result.scalars().all()
    data = {row.key: row.value for row in rows}
    keys = sorted(set(DEFAULT_SETTINGS.keys()) | set(data.keys()))
    return [(key, data.get(key, DEFAULT_SETTINGS.get(key, ""))) for key in keys]
