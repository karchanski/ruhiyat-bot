import asyncio

from sqlalchemy import delete, select

from database.db import async_session
from database.models import Idea, Section, SectionField, User

TARGET = [
    {
        "name": "Домашка",
        "description": "Идеи по домашним заданиям и их улучшению",
        "fields": ["Название", "Описание", "Как внедрить"],
    },
    {
        "name": "Вечерка",
        "description": "Идеи для вечерних мероприятий",
        "fields": ["Название вечерки", "Сценарий", "Ресурсы"],
    },
    {
        "name": "Свечка",
        "description": "Идеи для свечки и рефлексии",
        "fields": ["Тема свечки", "Формат", "Ожидаемый эффект"],
    },
]


async def creator_id() -> int:
    async with async_session() as session:
        admin = await session.execute(select(User).where(User.role == "admin"))
        user = admin.scalars().first()
        if user:
            return user.id

        any_user = await session.execute(select(User))
        user = any_user.scalars().first()
        if user:
            return user.id

        fallback = User(id=1, username="system", full_name="System", role="admin")
        session.add(fallback)
        await session.commit()
        return fallback.id


async def main() -> None:
    c_id = await creator_id()
    target_names = {item["name"] for item in TARGET}

    async with async_session() as session:
        existing_sections_result = await session.execute(select(Section))
        existing_sections = existing_sections_result.scalars().all()

        for section in existing_sections:
            if section.name in target_names:
                continue

            ideas_count_result = await session.execute(
                select(Idea).where(Idea.section_id == section.id)
            )
            has_ideas = ideas_count_result.scalars().first() is not None
            if has_ideas:
                print(f"skip delete '{section.name}' (has ideas)")
                continue

            await session.execute(delete(SectionField).where(SectionField.section_id == section.id))
            await session.delete(section)
            print(f"deleted '{section.name}'")

        await session.flush()

        for item in TARGET:
            section_result = await session.execute(select(Section).where(Section.name == item["name"]))
            section = section_result.scalar_one_or_none()

            if not section:
                section = Section(
                    name=item["name"],
                    description=item["description"],
                    is_active=True,
                    created_by=c_id,
                )
                session.add(section)
                await session.flush()
                print(f"created '{section.name}'")
            else:
                section.description = item["description"]
                section.is_active = True

            await session.execute(delete(SectionField).where(SectionField.section_id == section.id))

            for idx, field in enumerate(item["fields"], start=1):
                session.add(
                    SectionField(
                        section_id=section.id,
                        field_name=field,
                        field_type="long_text",
                        is_required=True,
                        order_index=idx,
                    )
                )

        await session.commit()

    print("sync complete")


if __name__ == "__main__":
    asyncio.run(main())
