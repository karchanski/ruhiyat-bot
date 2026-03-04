import os
from typing import Set

from dotenv import load_dotenv

load_dotenv()


def _parse_admin_ids(raw: str) -> Set[int]:
    ids: Set[int] = set()
    for part in (raw or "").split(","):
        part = part.strip()
        if not part:
            continue
        try:
            ids.add(int(part))
        except ValueError:
            continue
    return ids


BOT_TOKEN = os.getenv("BOT_TOKEN", "")
DB_URL = os.getenv("DB_URL", "")
CHAT_ID = int(os.getenv("CHAT_ID", "0"))
ADMIN_IDS = _parse_admin_ids(os.getenv("ADMIN_IDS", ""))
MARIO_ID = int(os.getenv("MARIO_ID", "1179785180"))

if len(ADMIN_IDS) != 3:
    raise RuntimeError("ADMIN_IDS must contain exactly 3 Telegram IDs")
