"""폰 음성 앱(APK)이 원문으로 저장한 할일을 Claude 정리본으로 바꾼다.

폰 앱은 말한 내용을 곧바로 `(정리 안 됨) 원문` 제목으로 Supabase에 저장한다 (할일이 사라지지 않게).
그 뒤 이 모듈이 Claude CLI로 정리해 제목·우선순위·마감일을 덮어쓴다.
- Claude가 실패하면 그대로 둔다 → 다음에 앱을 열 때 다시 시도.
- 말한 날짜("내일" 등)는 정리하는 날이 아니라 **말한 날(created_at)** 기준으로 계산한다.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Callable, Optional

import voice_parser

RAW_PREFIX = "(정리 안 됨)"


def is_raw(todo: dict) -> bool:
    return str(todo.get("title") or "").startswith(RAW_PREFIX)


def raw_speech(todo: dict) -> str:
    return str(todo.get("title") or "")[len(RAW_PREFIX):].strip()


def spoken_day(todo: dict, fallback: Optional[date] = None) -> date:
    """created_at("YYYY-MM-DD HH:MM")에서 말한 날짜를 얻는다."""
    text = str(todo.get("created_at") or "")[:10]
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return fallback or date.today()


def tidy_one(todo: dict, ask_claude: Callable[[str], str]) -> Optional[dict]:
    """정리에 성공하면 {"title", "priority", "due_date"}를, 아니면 None을 돌려준다."""
    if not is_raw(todo):
        return None
    speech = raw_speech(todo)
    if not speech:
        return None
    result = voice_parser.tidy(speech, today=spoken_day(todo), ask_claude=ask_claude)
    if result.get("by") != "claude":
        return None  # Claude 연결 안 됨 → 원문 그대로 두고 나중에 다시
    return {k: result[k] for k in ("title", "priority", "due_date")}


def tidy_all(
    todos: list[dict],
    ask_claude: Callable[[str], str],
    update: Callable[[str, str, str, str], None],
    skip_ids: Optional[set] = None,
) -> tuple[int, int]:
    """원문 할일들을 정리해 저장한다. (정리한 개수, 실패 개수)를 돌려준다."""
    skip_ids = skip_ids if skip_ids is not None else set()
    done = failed = 0
    for todo in todos:
        if not is_raw(todo) or todo.get("id") in skip_ids:
            continue
        skip_ids.add(todo.get("id"))
        fixed = tidy_one(todo, ask_claude)
        if fixed is None:
            failed += 1
            continue
        update(todo["id"], fixed["title"], fixed["priority"], fixed["due_date"])
        done += 1
    return done, failed
