import os

from aiogram import Router
from aiogram.types import CallbackQuery, FSInputFile
from sqlalchemy import select

from database.db import async_session
from database.models import Season, Section
from keyboards.reports import export_menu_kb, export_sections_kb
from utils.excel_export import generate_excel_report_all, generate_excel_report_by_section
from utils.roles import is_admin_role
from utils.season import get_active_season

router = Router()


@router.callback_query(lambda c: c.data == "admin_export")
async def export_menu(callback: CallbackQuery, user):
    if not is_admin_role(user):
        return

    async with async_session() as session:
        seasons_count = (await session.execute(select(Season))).scalars().first()
    has_seasons = bool(seasons_count)

    await callback.message.edit_text(
        "📥 Выгрузка отчёта Excel\n\nВыберите формат выгрузки:",
        reply_markup=export_menu_kb(has_seasons=has_seasons),
    )
    await callback.answer()


@router.callback_query(lambda c: c.data == "export_all")
async def export_all(callback: CallbackQuery, user):
    if not is_admin_role(user):
        return
    await callback.answer("Формирую файл, подождите...")
    file_path = None
    try:
        file_path = await generate_excel_report_all()
        await callback.message.answer_document(
            FSInputFile(file_path),
            caption="📊 Отчёт успешно сформирован",
        )
    except Exception as e:
        await callback.message.answer(f"⚠ Не удалось сформировать отчёт.\n{e}")
    finally:
        if file_path and os.path.exists(file_path):
            os.remove(file_path)


@router.callback_query(lambda c: c.data == "export_by_season")
async def export_by_season(callback: CallbackQuery, user):
    if not is_admin_role(user):
        return

    season = await get_active_season()
    if not season:
        await callback.answer("⚠ Нет активной смены.", show_alert=True)
        return

    await callback.answer("Формирую файл по активной смене...")
    file_path = None
    try:
        file_path = await generate_excel_report_all(season=season)
        await callback.message.answer_document(
            FSInputFile(file_path),
            caption="📊 Отчёт успешно сформирован",
        )
    except Exception as e:
        await callback.message.answer(f"⚠ Не удалось сформировать отчёт по смене.\n{e}")
    finally:
        if file_path and os.path.exists(file_path):
            os.remove(file_path)


@router.callback_query(lambda c: c.data == "export_by_section")
async def export_by_section_menu(callback: CallbackQuery, user):
    if not is_admin_role(user):
        return

    async with async_session() as session:
        sections = (
            await session.execute(
                select(Section).where(Section.is_active.is_(True)).order_by(Section.id.desc())
            )
        ).scalars().all()

    if not sections:
        await callback.answer("⚠ Нет активных разделов.", show_alert=True)
        return

    items = [(s.id, s.name) for s in sections]
    await callback.message.edit_text(
        "📚 Выберите раздел для выгрузки:",
        reply_markup=export_sections_kb(items),
    )
    await callback.answer()


@router.callback_query(lambda c: c.data.startswith("export_section:"))
async def export_section(callback: CallbackQuery, user):
    if not is_admin_role(user):
        return

    section_id = int(callback.data.split(":")[1])
    async with async_session() as session:
        section_result = await session.execute(select(Section).where(Section.id == section_id))
        section = section_result.scalar_one_or_none()
    if not section:
        await callback.answer("⚠ Раздел не найден.", show_alert=True)
        return

    await callback.answer("Формирую файл по разделу...")
    file_path = None
    try:
        file_path = await generate_excel_report_by_section(section=section)
        await callback.message.answer_document(
            FSInputFile(file_path),
            caption="📊 Отчёт успешно сформирован",
        )
    except Exception as e:
        await callback.message.answer(f"⚠ Не удалось сформировать отчёт по разделу.\n{e}")
    finally:
        if file_path and os.path.exists(file_path):
            os.remove(file_path)
