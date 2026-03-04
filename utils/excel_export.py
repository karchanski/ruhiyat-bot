import os
import re
import tempfile
from datetime import datetime
from typing import Dict, Iterable, List, Optional, Tuple

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font
except Exception:  # pragma: no cover
    Workbook = None
    Font = None
from sqlalchemy import func, select

from app.config import ADMIN_IDS
from database.db import async_session
from database.models import (
    Homework,
    HomeworkCompletion,
    Idea,
    IdeaAnswer,
    IdeaVote,
    Meeting,
    Season,
    Section,
    SectionField,
    User,
)


STATUS_RU = {
    "pending": "на модерации",
    "approved": "одобрено",
    "rejected": "отклонено",
    "conflict_wait": "конфликт",
    "final_voting": "финальное голосование",
}


def _ensure_openpyxl() -> None:
    if Workbook is None or Font is None:
        raise RuntimeError(
            "openpyxl не установлен. Установите зависимость: python3 -m pip install openpyxl"
        )


def _clean_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-zА-Яа-я0-9_]+", "_", (name or "").strip())
    return cleaned.strip("_") or "Report"


def _xlsx_filename(season_name: Optional[str]) -> str:
    today = datetime.now().strftime("%d_%m_%Y")
    if season_name:
        return f"Ruhiyat_{_clean_name(season_name)}_{today}.xlsx"
    return f"Ruhiyat_Report_{today}.xlsx"


def _decision_ru(vote_value: Optional[str]) -> str:
    if vote_value == "approve":
        return "одобрил"
    if vote_value == "reject":
        return "отклонил"
    return ""


def _sheet_setup(ws, headers: List[str]) -> None:
    ws["A1"] = f"Дата генерации отчёта: {datetime.now().strftime('%d.%m.%Y %H:%M')}"
    ws.append(headers)
    for cell in ws[2]:
        cell.font = Font(bold=True)
    ws.freeze_panes = "A3"


def _autosize_and_filter(ws) -> None:
    if ws.max_row >= 2 and ws.max_column > 0:
        ws.auto_filter.ref = f"A2:{ws.cell(row=ws.max_row, column=ws.max_column).coordinate}"

    for col_cells in ws.columns:
        max_len = 0
        col_letter = col_cells[0].column_letter
        for cell in col_cells:
            value = "" if cell.value is None else str(cell.value)
            max_len = max(max_len, len(value))
        ws.column_dimensions[col_letter].width = min(max(max_len + 2, 12), 60)


def _pick_value(answer_map: Dict[str, str], keywords: Iterable[str]) -> str:
    for key, value in answer_map.items():
        key_l = key.lower()
        if any(word in key_l for word in keywords):
            return value
    return ""


async def _fetch_ideas_bundle(
    season_id: Optional[int] = None,
    section_id: Optional[int] = None,
) -> Tuple[List[Idea], Dict[int, Section], Dict[int, User], Dict[int, Dict[str, str]], Dict[int, Dict[int, str]]]:
    async with async_session() as session:
        conditions = []
        if season_id is not None:
            conditions.append(Idea.season_id == season_id)
        if section_id is not None:
            conditions.append(Idea.section_id == section_id)

        ideas_result = await session.execute(select(Idea).where(*conditions).order_by(Idea.id.asc()))
        ideas = ideas_result.scalars().all()

        if not ideas:
            return [], {}, {}, {}, {}

        section_ids = {idea.section_id for idea in ideas}
        author_ids = {idea.author_id for idea in ideas}
        idea_ids = [idea.id for idea in ideas]

        sections_result = await session.execute(select(Section).where(Section.id.in_(section_ids)))
        users_result = await session.execute(select(User).where(User.id.in_(author_ids)))
        answers_result = await session.execute(
            select(IdeaAnswer, SectionField)
            .join(SectionField, IdeaAnswer.field_id == SectionField.id)
            .where(IdeaAnswer.idea_id.in_(idea_ids))
            .order_by(SectionField.order_index.asc())
        )
        votes_result = await session.execute(
            select(IdeaVote).where(IdeaVote.idea_id.in_(idea_ids)).order_by(IdeaVote.created_at.asc(), IdeaVote.id.asc())
        )

    sections = {section.id: section for section in sections_result.scalars().all()}
    users = {user.id: user for user in users_result.scalars().all()}

    answers_map: Dict[int, Dict[str, str]] = {}
    for answer, field in answers_result.all():
        answers_map.setdefault(answer.idea_id, {})[field.field_name] = answer.value

    votes_map: Dict[int, Dict[int, str]] = {}
    for vote in votes_result.scalars().all():
        current = votes_map.setdefault(vote.idea_id, {})
        # final vote has priority over primary vote
        if vote.vote_stage == "final" or vote.admin_id not in current:
            current[vote.admin_id] = vote.vote_value

    return ideas, sections, users, answers_map, votes_map


def _ideas_headers() -> List[str]:
    return [
        "ID идеи",
        "Название раздела",
        "Автор (telegram username)",
        "Тема",
        "Формат",
        "Эффект",
        "Статус",
        "Голос БЖ1",
        "Голос БЖ2",
        "Голос БЖ3",
        "Дата создания",
    ]


def _write_ideas_sheet(ws, ideas, sections, users, answers_map, votes_map) -> None:
    _sheet_setup(ws, _ideas_headers())
    admin_ids_sorted = sorted(ADMIN_IDS)

    for idea in ideas:
        answer_map = answers_map.get(idea.id, {})
        votes = votes_map.get(idea.id, {})
        theme = _pick_value(answer_map, ["тема"])
        fmt = _pick_value(answer_map, ["формат"])
        effect = _pick_value(answer_map, ["эффект", "результат", "ожидаемый"])

        row_votes = []
        for admin_id in admin_ids_sorted[:3]:
            row_votes.append(_decision_ru(votes.get(admin_id)))
        while len(row_votes) < 3:
            row_votes.append("")

        author = users.get(idea.author_id)
        username = f"@{author.username}" if author and author.username else ""
        ws.append(
            [
                idea.id,
                sections.get(idea.section_id).name if sections.get(idea.section_id) else "",
                username,
                theme,
                fmt,
                effect,
                STATUS_RU.get(idea.status, idea.status),
                row_votes[0],
                row_votes[1],
                row_votes[2],
                idea.created_at.strftime("%d.%m.%Y %H:%M") if idea.created_at else "",
            ]
        )
    _autosize_and_filter(ws)


async def _write_sections_sheet(wb: Workbook, season_id: Optional[int] = None) -> None:
    ws = wb.create_sheet("Разделы")
    _sheet_setup(ws, ["ID раздела", "Название", "Количество идей", "Активен", "Дата создания"])
    async with async_session() as session:
        sections_result = await session.execute(select(Section).order_by(Section.id.asc()))
        sections = sections_result.scalars().all()
        count_query = select(Idea.section_id, func.count(Idea.id)).group_by(Idea.section_id)
        if season_id is not None:
            count_query = count_query.where(Idea.season_id == season_id)
        count_result = await session.execute(count_query)
        counts = {section_id: cnt for section_id, cnt in count_result.all()}

    for section in sections:
        ws.append(
            [
                section.id,
                section.name,
                counts.get(section.id, 0),
                "да" if section.is_active else "нет",
                section.created_at.strftime("%d.%m.%Y %H:%M") if section.created_at else "",
            ]
        )
    _autosize_and_filter(ws)


async def _write_votes_sheet(wb: Workbook, season_id: Optional[int] = None) -> None:
    ws = wb.create_sheet("Голосования")
    _sheet_setup(ws, ["ID идеи", "Имя БЖ", "Решение", "Дата голосования"])
    async with async_session() as session:
        query = (
            select(IdeaVote, User)
            .join(User, User.id == IdeaVote.admin_id)
            .join(Idea, Idea.id == IdeaVote.idea_id)
            .order_by(IdeaVote.id.asc())
        )
        if season_id is not None:
            query = query.where(Idea.season_id == season_id)
        rows = (await session.execute(query)).all()

    for vote, admin in rows:
        admin_name = admin.full_name or (f"@{admin.username}" if admin.username else f"ID {admin.id}")
        ws.append(
            [
                vote.idea_id,
                admin_name,
                _decision_ru(vote.vote_value),
                vote.created_at.strftime("%d.%m.%Y %H:%M") if vote.created_at else "",
            ]
        )
    _autosize_and_filter(ws)


async def _write_homework_sheet(wb: Workbook, season_id: Optional[int] = None) -> None:
    ws = wb.create_sheet("Домашка")
    _sheet_setup(ws, ["ID", "Текст задания", "Дата создания", "Дедлайн", "Список выполнивших"])
    async with async_session() as session:
        hw_query = select(Homework).order_by(Homework.id.asc())
        if season_id is not None:
            hw_query = hw_query.where(Homework.season_id == season_id)
        homeworks = (await session.execute(hw_query)).scalars().all()
        hw_ids = [hw.id for hw in homeworks]
        users = (await session.execute(select(User))).scalars().all()
        users_map = {u.id: u for u in users}
        completions_map: Dict[int, List[int]] = {}
        if hw_ids:
            comp_rows = (
                await session.execute(
                    select(HomeworkCompletion).where(HomeworkCompletion.homework_id.in_(hw_ids))
                )
            ).scalars().all()
            for comp in comp_rows:
                completions_map.setdefault(comp.homework_id, []).append(comp.user_id)

    for hw in homeworks:
        done_users = []
        for user_id in completions_map.get(hw.id, []):
            u = users_map.get(user_id)
            if u:
                done_users.append(f"@{u.username}" if u.username else (u.full_name or str(u.id)))
        ws.append(
            [
                hw.id,
                hw.text,
                hw.created_at.strftime("%d.%m.%Y %H:%M") if hw.created_at else "",
                hw.deadline,
                ", ".join(done_users),
            ]
        )
    _autosize_and_filter(ws)


async def _write_meetings_sheet(wb: Workbook, season_id: Optional[int] = None) -> None:
    ws = wb.create_sheet("Собрания")
    _sheet_setup(ws, ["ID", "Дата", "Время", "Место", "Комментарий", "Дата создания записи"])
    async with async_session() as session:
        query = select(Meeting).order_by(Meeting.id.asc())
        if season_id is not None:
            query = query.where(Meeting.season_id == season_id)
        meetings = (await session.execute(query)).scalars().all()

    for meeting in meetings:
        ws.append(
            [
                meeting.id,
                meeting.date,
                meeting.time,
                meeting.location or "",
                meeting.description or "",
                meeting.created_at.strftime("%d.%m.%Y %H:%M") if meeting.created_at else "",
            ]
        )
    _autosize_and_filter(ws)


async def generate_excel_report_all(season: Optional[Season] = None) -> str:
    _ensure_openpyxl()
    wb = Workbook()
    wb.remove(wb.active)

    season_id = season.id if season else None
    ideas, sections, users, answers_map, votes_map = await _fetch_ideas_bundle(season_id=season_id)
    ideas_ws = wb.create_sheet("Идеи")
    _write_ideas_sheet(ideas_ws, ideas, sections, users, answers_map, votes_map)

    await _write_sections_sheet(wb, season_id=season_id)
    await _write_votes_sheet(wb, season_id=season_id)
    await _write_homework_sheet(wb, season_id=season_id)
    await _write_meetings_sheet(wb, season_id=season_id)

    file_name = _xlsx_filename(season.name if season else None)
    tmp_dir = tempfile.mkdtemp(prefix="ruhiyat_export_")
    file_path = os.path.join(tmp_dir, file_name)
    wb.save(file_path)
    return file_path


async def generate_excel_report_by_section(section: Section, season: Optional[Season] = None) -> str:
    _ensure_openpyxl()
    wb = Workbook()
    ws = wb.active
    ws.title = (section.name or "Раздел")[:31]
    season_id = season.id if season else None
    ideas, sections, users, answers_map, votes_map = await _fetch_ideas_bundle(season_id=season_id, section_id=section.id)
    _write_ideas_sheet(ws, ideas, sections, users, answers_map, votes_map)

    file_name = _xlsx_filename(season.name if season else None)
    tmp_dir = tempfile.mkdtemp(prefix="ruhiyat_export_")
    file_path = os.path.join(tmp_dir, file_name)
    wb.save(file_path)
    return file_path
