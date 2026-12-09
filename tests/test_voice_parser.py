import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import voice_parser as vp  # noqa: E402

TODAY = date(2026, 12, 9)  # 수요일


# ---------------------------------------------------------------- Claude 응답 처리

def test_claude_json_is_used():
    reply = '{"title": "보고서 마무리, 우유 사기", "priority": "높음", "due_date": "2026-12-10"}'
    r = vp.tidy("음 내일까지 보고서 마무리하고 우유도 사야 돼 급해", TODAY, ask_claude=lambda p: reply)
    # Claude가 due_date를 줘도 무시 — 마감은 항상 말한 날 + 7일
    assert r == {"title": "보고서 마무리, 우유 사기", "priority": "높음", "due_date": "2026-12-16", "by": "claude"}


def test_claude_json_inside_code_block():
    reply = '```json\n{"title": "치과 예약", "priority": "보통", "due_date": null}\n```'
    r = vp.tidy("치과 예약", TODAY, ask_claude=lambda p: reply)
    assert r["title"] == "치과 예약"
    assert r["due_date"] == "2026-12-16"  # 마감 언급 없음 → 오늘 + 7일
    assert r["by"] == "claude"


def test_claude_bad_values_are_corrected():
    reply = '{"title": "", "priority": "아주급함", "due_date": "다음주"}'
    r = vp.tidy("세금 신고 하기", TODAY, ask_claude=lambda p: reply)
    assert r["title"] == "세금 신고 하기"   # 빈 제목 → 말한 내용
    assert r["priority"] == "보통"          # 잘못된 우선순위 → 기본값
    assert r["due_date"] == "2026-12-16"    # 잘못된 날짜 → 기본값


def test_claude_failure_falls_back_to_rules():
    def boom(prompt):
        raise RuntimeError("CLI 없음")
    r = vp.tidy("내일 은행 가기", TODAY, ask_claude=boom)
    assert r["by"] == "rule"
    assert r["title"] == "12/10(목) 내일 은행 가기"
    assert r["due_date"] == "2026-12-16"   # 말한 날짜는 제목에만


def test_claude_non_json_falls_back_to_rules():
    r = vp.tidy("장보기", TODAY, ask_claude=lambda p: "죄송하지만 이해하지 못했어요")
    assert r["by"] == "rule"


def test_prompt_contains_today_and_speech():
    p = vp.build_prompt("우유 사기", TODAY)
    assert "2026-12-09" in p and "수요일" in p and "우유 사기" in p
    assert "하나" in p  # 여러 항목 → 하나로 합치라는 지시


# ---------------------------------------------------------------- 규칙 기반 대체

def test_rule_defaults():
    r = vp.rule_based("우유 사기", TODAY)
    assert r == {"title": "우유 사기", "priority": "보통", "due_date": "2026-12-16"}


@pytest.mark.parametrize("speech,priority", [
    ("급해 보고서 내기", "높음"),
    ("꼭 전화하기", "높음"),
    ("천천히 책 정리", "낮음"),
    ("시간 나면 사진 정리", "낮음"),
])
def test_rule_priority(speech, priority):
    assert vp.rule_based(speech, TODAY)["priority"] == priority


@pytest.mark.parametrize("speech,when", [
    ("오늘 운동", "12/9(수)"),
    ("내일 은행", "12/10(목)"),
    ("모레 택배 보내기", "12/11(금)"),
    ("금요일에 발표", "12/11(금)"),
    ("수요일에 세미나", "12/16(수)"),       # 오늘이 수요일 → 다음 주
    ("다음 주 월요일 보고", "12/14(월)"),
    ("12월 25일 선물 사기", "12/25(금)"),
    ("1월 3일 여행 예약", "1/3(일)"),       # 지난 날짜 → 내년
])
def test_rule_spoken_date_goes_to_title_not_due(speech, when):
    r = vp.rule_based(speech, TODAY)
    assert when in r["title"]               # 말한 날짜는 제목(할일 내용)에
    assert r["due_date"] == "2026-12-16"    # 마감은 항상 말한 날 + 7일


def test_fillers_removed():
    assert vp.clean_speech("음 그러니까 보고서 쓰기") == "보고서 쓰기"


def test_empty_speech():
    r = vp.tidy("   ", TODAY, ask_claude=lambda p: '{"title": "x"}')
    assert r["title"] == "음성 메모" and r["by"] == "rule"


def test_long_title_is_cut():
    r = vp.tidy("가" * 500, TODAY)
    assert len(r["title"]) <= vp.MAX_TITLE_LEN


# ---------------------------------------------------------------- S006 정리 규칙 (회의비 / 날짜·시간 / 사람)

def test_prompt_has_user_rules():
    p = vp.build_prompt("내일 점심 김민수랑 식사", TODAY)
    assert "회의비" in p
    assert "M/D(요일) HH:MM" in p
    assert "이름" in p and "정확히" in p
    assert "마감일이 아니라" in p and "due_date" not in p   # 말한 날짜 → 제목, 마감일은 묻지 않음


@pytest.mark.parametrize("speech,title,due", [
    ("내일 점심 김민수 박지영이랑 식사", "회의비 12/10(목) 12:00 내일 점심 김민수 박지영이랑 식사", "2026-12-16"),
    ("금요일 오후 3시 이영희 교수님 미팅", "회의비 12/11(금) 15:00 금요일 오후 3시 이영희 교수님 미팅", "2026-12-16"),
    ("저녁 7시 반 회식", "회의비 12/9(수) 19:30 저녁 7시 반 회식", "2026-12-16"),   # 시간만 → 오늘 날짜
    ("12월 20일 회의 자료 준비", "회의비 12/20(일) 12월 20일 회의 자료 준비", "2026-12-16"),
    ("보고서 쓰기", "보고서 쓰기", "2026-12-16"),                                   # 힌트 없음 → 제목에 날짜 없음, 마감 +7일
    ("우유 사기 모임 없음", "회의비 우유 사기 모임 없음", "2026-12-16"),
])
def test_rule_title_rules(speech, title, due):
    r = vp.rule_based(speech, TODAY)
    assert r["title"] == title
    assert r["due_date"] == due


def test_format_when():
    from datetime import date
    assert vp.format_when(date(2026, 12, 10), "12:00") == "12/10(목) 12:00"
    assert vp.format_when(date(2026, 12, 10), None) == "12/10(목)"
    assert vp.format_when(None, "12:00") == ""


def test_claude_title_kept_and_due_default():
    reply = '{"title": "회의비 김민수, 박지영 점심 식사", "priority": "보통", "due_date": null}'
    r = vp.tidy("김민수 박지영이랑 점심 먹기", TODAY, ask_claude=lambda p: reply)
    assert r["title"] == "회의비 김민수, 박지영 점심 식사"
    assert r["due_date"] == "2026-12-16"   # 마감은 항상 7일 뒤

def test_claude_date_zero_padding_normalized():
    reply = '{"title": "회의비 12/09(수) 19:30 이상훈 커피", "priority": "보통", "due_date": "2026-12-09"}'
    assert vp.tidy("오늘 저녁 7시 반 이상훈 커피", TODAY, ask_claude=lambda p: reply)["title"] == "회의비 12/9(수) 19:30 이상훈 커피"