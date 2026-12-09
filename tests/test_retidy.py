import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import retidy  # noqa: E402

RAW = {"id": "a1", "title": "(정리 안 됨) 내일 점심 김민수 팀장님이랑 밥", "priority": "보통",
       "due_date": "2026-12-16", "done": False, "created_at": "2026-12-09 08:10"}


def test_is_raw_and_speech():
    assert retidy.is_raw(RAW)
    assert retidy.raw_speech(RAW) == "내일 점심 김민수 팀장님이랑 밥"
    assert not retidy.is_raw({"title": "보고서 작성"})


def test_spoken_day_uses_created_at():
    assert retidy.spoken_day(RAW) == date(2026, 12, 9)
    assert retidy.spoken_day({"created_at": ""}, fallback=date(2026, 1, 1)) == date(2026, 1, 1)


def test_tidy_one_uses_claude_and_spoken_day():
    seen = {}

    def ask(prompt):
        seen["prompt"] = prompt
        return '{"title": "회의비 12/10(목) 12:00 김민수 팀장님 점심 식사", "priority": "보통"}'

    fixed = retidy.tidy_one(RAW, ask)
    assert fixed == {"title": "회의비 12/10(목) 12:00 김민수 팀장님 점심 식사",
                     "priority": "보통", "due_date": "2026-12-16"}  # 말한 날 + 7일
    assert "2026-12-09" in seen["prompt"]  # 오늘이 아니라 말한 날 기준


def test_tidy_one_keeps_raw_when_claude_fails():
    def ask(prompt):
        raise RuntimeError("offline")
    assert retidy.tidy_one(RAW, ask) is None


def test_tidy_one_ignores_normal_todo():
    assert retidy.tidy_one({"id": "x", "title": "보고서"}, lambda p: "{}") is None


def test_tidy_all_updates_only_raw_and_skips_tried():
    todos = [RAW, {"id": "b2", "title": "우유 사기", "created_at": "2026-12-09 09:00"},
             {"id": "c3", "title": "(정리 안 됨) 치과 예약 급해", "created_at": "2026-12-08 10:00"}]
    updates = []
    reply = {"a1": '{"title": "회의비 A", "priority": "보통"}', "c3": '{"title": "치과 예약", "priority": "높음"}'}

    def ask(prompt):
        return reply["c3"] if "치과 예약 급해" in prompt else reply["a1"]

    tried = set()
    done, failed = retidy.tidy_all(todos, ask, lambda *a: updates.append(a), skip_ids=tried)
    assert (done, failed) == (2, 0)
    assert updates == [("a1", "회의비 A", "보통", "2026-12-16"), ("c3", "치과 예약", "높음", "2026-12-15")]
    # 같은 세션에서 다시 부르면 이미 시도한 항목은 건너뜀
    assert retidy.tidy_all(todos, ask, lambda *a: updates.append(a), skip_ids=tried) == (0, 0)


def test_tidy_all_counts_failures():
    todos = [RAW]
    assert retidy.tidy_all(todos, lambda p: "모르겠어요", lambda *a: None) == (0, 1)
