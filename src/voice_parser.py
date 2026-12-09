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
   날짜·우선순위 표현은 title에서 뺀다.
2. priority: "높음", "보통", "낮음" 중 하나. 급하다/중요하다/꼭/당장 → "높음",
   여유 있다/천천히/나중에/시간 나면 → "낮음", 언급이 없으면 "보통".
3. due_date: 마감일을 YYYY-MM-DD로. 오늘/내일/모레/이번 주 금요일/다음 주 월요일/12월 20일 같은 표현을
   오늘 날짜 기준으로 계산한다. 언급이 없으면 null.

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


def _rule_due(speech: str, today: date) -> str:
    if "모레" in speech:
        return (today + timedelta(days=2)).isoformat()
    if "내일" in speech:
        return (today + timedelta(days=1)).isoformat()
    if "오늘" in speech:
        return today.isoformat()
    m = re.search(r"(\d{1,2})\s*월\s*(\d{1,2})\s*일", speech)
    if m:
        try:
            d = date(today.year, int(m.group(1)), int(m.group(2)))
            if d < today:
                d = date(today.year + 1, d.month, d.day)
            return d.isoformat()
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
        return (today + timedelta(days=delta)).isoformat()
    if re.search(r"다음\s*주", speech):
        return (today + timedelta(days=7)).isoformat()
    return default_due(today)


def rule_based(speech: str, today: date) -> dict:
    return {
        "title": clean_speech(speech),
        "priority": _rule_priority(speech),
        "due_date": _rule_due(speech, today),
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
