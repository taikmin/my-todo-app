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
    assert r == {"title": "보고서 마무리, 우유 사기", "priority": "높음", "due_date": "2026-12-10", "by": "claude"}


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
    assert r["title"] == "내일 은행 가기"
    assert r["due_date"] == "2026-12-10"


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


@pytest.mark.parametrize("speech,due", [
    ("오늘 운동", "2026-12-09"),
    ("내일 회의 준비", "2026-12-10"),
    ("모레 택배 보내기", "2026-12-11"),
    ("금요일에 발표", "2026-12-11"),
    ("수요일에 미팅", "2026-12-16"),       # 오늘이 수요일 → 다음 주
    ("다음 주 월요일 보고", "2026-12-14"),
    ("12월 25일 선물 사기", "2026-12-25"),
    ("1월 3일 여행 예약", "2027-01-03"),    # 지난 날짜 → 내년
])
def test_rule_due(speech, due):
    assert vp.rule_based(speech, TODAY)["due_date"] == due


def test_fillers_removed():
    assert vp.clean_speech("음 그러니까 보고서 쓰기") == "보고서 쓰기"


def test_empty_speech():
    r = vp.tidy("   ", TODAY, ask_claude=lambda p: '{"title": "x"}')
    assert r["title"] == "음성 메모" and r["by"] == "rule"


def test_long_title_is_cut():
    r = vp.tidy("가" * 500, TODAY)
    assert len(r["title"]) <= vp.MAX_TITLE_LEN
