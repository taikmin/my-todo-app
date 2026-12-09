"""말한 내용(음성 인식 결과)을 할일 하나로 정리한다.

1순위: Claude CLI (`claude -p`)에게 제목·우선순위·마감일을 JSON으로 뽑게 한다.
2순위: CLI가 없거나 실패하면 규칙 기반 간이 정리로 대체한다. (할일은 반드시 저장되게)

규칙
- 여러 가지를 말해도 할일 **하나**로 합친다.
- 우선순위 기본값 "보통", 마감일 기본값 오늘 + 7일.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from typing import Callable, Optional

PRIORITIES = ("높음", "보통", "낮음")
DEFAULT_PRIORITY = "보통"
DEFAULT_DUE_DAYS = 7
MAX_TITLE_LEN = 120

WEEKDAYS = ["월", "화", "수", "목", "금", "토", "일"]


def default_due(today: date) -> str:
    return (today + timedelta(days=DEFAULT_DUE_DAYS)).isoformat()


def build_prompt(speech: str, today: date) -> str:
    wd = WEEKDAYS[today.weekday()]
    return f"""너는 할일 정리 도우미다. 사용자가 휴대폰에 대고 말한 내용을 할일 '하나'로 정리해라.

오늘 날짜: {today.isoformat()} ({wd}요일)

규칙:
1. title: 할일 내용을 짧고 명확한 한국어로 정리한다. 군더더기 말(음, 어, 그러니까, 해야 돼 등)은 뺀다.
   여러 가지를 말했으면 하나의 할일로 합친다 (예: "우유 사기, 세탁소 들르기").
   우선순위 표현(급해, 천천히 등)은 title에서 뺀다.
2. 회의비: 식사(아침·점심·저녁·식사·밥), 회의, 미팅, 모임, 회식, 커피·차 약속처럼 사람을 만나 먹거나
   회의하는 내용이면 title 맨 앞에 "회의비"를 붙인다. (예: "회의비 12/10(목) 12:00 김민수, 박지영 점심 식사")
3. 날짜·시간: 말한 내용에 날짜나 시간의 힌트(오늘, 내일, 모레, 금요일, 다음 주, 12월 20일, 점심, 저녁 7시,
   오후 3시 등)가 있으면 오늘 날짜 기준으로 추정해서 title에 "M/D(요일) HH:MM" 형식으로 쓴다.
   시간 힌트가 없으면 날짜만, 날짜 힌트 없이 시간만 있으면 오늘 날짜로 본다.
   점심은 12:00, 저녁은 18:00처럼 대략적인 힌트도 시간으로 추정해도 된다.
   힌트가 전혀 없으면 title에 날짜·시간을 쓰지 않는다. 절대 지어내지 마라.
   title 순서: [회의비] [날짜 시간] [사람] [내용]
4. 사람: 말한 사람 이름은 한 명도 빠뜨리지 말고 말한 그대로 정확히 쓴다. 이름을 고치거나, 줄이거나,
   비슷한 다른 이름으로 바꾸지 마라. 직함(교수님, 팀장님 등)을 말했으면 그대로 붙인다.
5. priority: "높음", "보통", "낮음" 중 하나. 급하다/중요하다/꼭/당장 → "높음",
   여유 있다/천천히/나중에/시간 나면 → "낮음", 언급이 없으면 "보통".
6. due_date: 3번에서 추정한 날짜를 YYYY-MM-DD로. 날짜 힌트가 없으면 null.

반드시 아래 형식의 JSON 한 줄만 출력하고 다른 말은 하지 마라.
{{"title": "...", "priority": "보통", "due_date": null}}

사용자가 말한 내용:
\"\"\"{speech}\"\"\""""


def _extract_json(text: str) -> Optional[dict]:
    """응답에서 첫 번째 JSON 객체를 꺼낸다. (```json 코드블록이 붙어도 됨)"""
    if not text:
        return None
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def _valid_date(value) -> Optional[str]:
    if not value or not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value.strip()[:10]).isoformat()
    except ValueError:
        return None


def normalize(data: dict, speech: str, today: date) -> dict:
    """Claude 응답(dict)을 앱에 저장 가능한 형태로 검증·보정한다."""
    title = str(data.get("title") or "").strip()
    if not title:
        title = clean_speech(speech)
    # 날짜 표기 통일: "12/09(수)" → "12/9(수)", "01/05(화)" → "1/5(화)"
    title = re.sub(r"(?<!\d)0(\d)(?=/\d)", r"\1", title)
    title = re.sub(r"(?<=/)0(\d)(?=\()", r"\1", title)
    title = title[:MAX_TITLE_LEN]

    priority = data.get("priority")
    if priority not in PRIORITIES:
        priority = DEFAULT_PRIORITY

    due = _valid_date(data.get("due_date")) or default_due(today)
    return {"title": title, "priority": priority, "due_date": due}


# ---------------------------------------------------------------- 규칙 기반 대체

_FILLERS = re.compile(r"(^|\s)(음+|어+|아+|그+|저기|그러니까|있잖아)(?=\s|$|[,.])")

_HIGH = ("급해", "급한", "급하게", "중요", "꼭", "당장", "반드시", "빨리")
_LOW = ("천천히", "여유", "나중에", "시간 나면", "급하지 않")


def clean_speech(speech: str) -> str:
    text = _FILLERS.sub(" ", speech or "")
    text = re.sub(r"\s+", " ", text).strip(" ,.")
    return text[:MAX_TITLE_LEN] if text else "음성 메모"


def _rule_priority(speech: str) -> str:
    if any(w in speech for w in _LOW):
        return "낮음"
    if any(w in speech for w in _HIGH):
        return "높음"
    return DEFAULT_PRIORITY


MEETING_PREFIX = "회의비"
_MEETING = ("식사", "점심", "저녁", "아침", "밥", "회의", "미팅", "모임", "회식", "커피", "티타임", "만찬", "오찬")


def _hinted_date(speech: str, today: date) -> Optional[date]:
    """말에 날짜 힌트가 있으면 그 날짜, 없으면 None."""
    if "모레" in speech:
        return today + timedelta(days=2)
    if "내일" in speech:
        return today + timedelta(days=1)
    if "오늘" in speech:
        return today
    m = re.search(r"(\d{1,2})\s*월\s*(\d{1,2})\s*일", speech)
    if m:
        try:
            d = date(today.year, int(m.group(1)), int(m.group(2)))
            return d if d >= today else date(today.year + 1, d.month, d.day)
        except ValueError:
            pass
    m = re.search(r"(이번\s*주|다음\s*주)?\s*([월화수목금토일])요일", speech)
    if m:
        target = WEEKDAYS.index(m.group(2))
        delta = (target - today.weekday()) % 7
        if m.group(1) and m.group(1).startswith("다음"):
            delta = (target - today.weekday()) + 7
        elif delta == 0:
            delta = 7
        return today + timedelta(days=delta)
    if re.search(r"다음\s*주", speech):
        return today + timedelta(days=7)
    return None


def _hinted_time(speech: str) -> Optional[str]:
    """말에 시간 힌트가 있으면 "HH:MM", 없으면 None."""
    m = re.search(r"(오전|오후|아침|저녁|밤|낮)?\s*(\d{1,2})\s*시\s*(반|(\d{1,2})\s*분)?", speech)
    if m:
        hour = int(m.group(2))
        minute = 30 if m.group(3) == "반" else int(m.group(4) or 0)
        if m.group(1) in ("오후", "저녁", "밤") and hour < 12:
            hour += 12
        elif m.group(1) is None and 1 <= hour <= 6:
            hour += 12  # "3시 회의" → 보통 오후
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return f"{hour:02d}:{minute:02d}"
    if "점심" in speech:
        return "12:00"
    if "저녁" in speech:
        return "18:00"
    return None


def format_when(d: Optional[date], t: Optional[str]) -> str:
    """제목에 넣을 날짜·시간 표기: "12/10(목) 12:00" / "12/10(목)" / ""."""
    if d is None:
        return ""
    when = f"{d.month}/{d.day}({WEEKDAYS[d.weekday()]})"
    return f"{when} {t}" if t else when


def rule_based(speech: str, today: date) -> dict:
    d = _hinted_date(speech, today)
    t = _hinted_time(speech)
    if d is None and t is not None:
        d = today  # 시간만 말했으면 오늘
    parts = []
    if any(w in speech for w in _MEETING):
        parts.append(MEETING_PREFIX)
    when = format_when(d, t)
    if when:
        parts.append(when)
    parts.append(clean_speech(speech))
    return {
        "title": " ".join(parts)[:MAX_TITLE_LEN],
        "priority": _rule_priority(speech),
        "due_date": d.isoformat() if d else default_due(today),
    }


# ---------------------------------------------------------------- 진입점

def tidy(
    speech: str,
    today: Optional[date] = None,
    ask_claude: Optional[Callable[[str], str]] = None,
) -> dict:
    """말한 내용을 {"title", "priority", "due_date", "by"} 로 정리한다.

    ask_claude: 프롬프트를 받아 Claude 응답 텍스트를 돌려주는 함수. 실패 시 예외를 던진다.
    by: "claude" 또는 "rule" (어느 방식으로 정리됐는지)
    """
    today = today or date.today()
    speech = (speech or "").strip()
    if ask_claude is not None and speech:
        try:
            data = _extract_json(ask_claude(build_prompt(speech, today)))
            if data is not None:
                return {**normalize(data, speech, today), "by": "claude"}
        except Exception:  # CLI 미설치, 인증 실패, 시간 초과 등 → 규칙 기반으로
            pass
    return {**rule_based(speech, today), "by": "rule"}
