import asyncio

from sqlalchemy import select

from database.db import async_session
from database.models import Section, SectionField, User

DEFAULT_SECTIONS = [
    {
        "name": "Ивенты",
        "description": "Идеи для мероприятий и активностей",
        "fields": ["Название идеи", "Описание", "Ожидаемый результат"],
    },
    {
        "name": "Обучение",
        "description": "Идеи для развития и обучения команды",
        "fields": ["Тема", "Почему это важно", "Формат"],
    },
    {
        "name": "Организация",
        "description": "Идеи по улучшению процессов и коммуникации",
        "fields": ["Проблема", "Предлагаемое решение", "Ресурсы"],
    },
]


async def get_creator_id() -> int:
    async with async_session() as session:
        admin = await session.execute(select(User).where(User.role == "admin"))
        admin_user = admin.scalars().first()
        if admin_user:
            return admin_user.id

        any_user = await session.execute(select(User))
        user = any_user.scalars().first()
        if user:
            return user.id

        fallback = User(id=1, username="system", full_name="System", role="admin")
        session.add(fallback)
        await session.commit()
        return fallback.id


async def ensure_section(section_data: dict, creator_id: int) -> tuple[str, int]:
    async with async_session() as session:
        existing = await session.execute(select(Section).where(Section.name == section_data["name"]))
        section = existing.scalars().first()

        created = False
        if not section:
            section = Section(
                name=section_data["name"],
                description=section_data["description"],
                is_active=True,
                created_by=creator_id,
            )
            session.add(section)
            await session.flush()
            created = True

        field_result = await session.execute(
            select(SectionField).where(SectionField.section_id == section.id).order_by(SectionField.order_index)
        )
        current_fields = {f.field_name for f in field_result.scalars().all()}

        next_index = 1
        idx_result = await session.execute(select(SectionField).where(SectionField.section_id == section.id))
        for _ in idx_result.scalars().all():
            next_index += 1

        added_fields = 0
        for field_name in section_data["fields"]:
            if field_name in current_fields:
                continue

            session.add(
                SectionField(
                    section_id=section.id,
                    field_name=field_name,
                    field_type="long_text",
                    is_required=True,
                    order_index=next_index,
                )
            )
            next_index += 1
            added_fields += 1

        if created:
            status = "created"
        elif added_fields:
            status = "updated"
        else:
            status = "exists"

        await session.commit()
        return status, added_fields


async def main() -> None:
    creator_id = await get_creator_id()
    print(f"Using created_by user_id={creator_id}")

    for section in DEFAULT_SECTIONS:
        status, added = await ensure_section(section, creator_id)
        print(f"[{status}] {section['name']} (added_fields={added})")


if __name__ == "__main__":
    asyncio.run(main())
