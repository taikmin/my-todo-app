"""음성 전용 화면 (`?voice=1`).

열리면 바로 듣기 시작 → 말이 끝나면 Claude CLI로 정리 → 저장 버튼 없이 즉시 저장 → 확인 메시지 후 끝.
"""
from __future__ import annotations

import threading
from datetime import date
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

import claude_cli
import todo_manager as tm
import voice_parser

_COMPONENT_DIR = Path(__file__).parent / "voice_component"
_voice_input = components.declare_component("voice_input", path=str(_COMPONENT_DIR))

PRIORITY_EMOJI = {"높음": "🔴", "보통": "🟡", "낮음": "🟢"}


def _token():
    """Streamlit secrets의 Claude 구독 토큰 (PC에서는 없어도 됨 — 로그인된 CLI 사용)."""
    try:
        return st.secrets.get("CLAUDE_CODE_OAUTH_TOKEN")
    except Exception:  # secrets.toml 자체가 없을 때
        return None


@st.cache_resource
def warm_up():
    """서버 시작 시 한 번, Claude CLI가 없으면 백그라운드로 내려받아 둔다 (첫 음성 입력 지연 방지)."""
    def _job():
        try:
            claude_cli.find_claude()
        except Exception:
            pass  # 실패해도 음성 저장은 규칙 기반 정리로 동작
    threading.Thread(target=_job, daemon=True).start()
    return True


def _ask_claude(prompt: str) -> str:
    return claude_cli.ask(prompt, token=_token())


def _hide_chrome():
    st.markdown(
        """
<style>
.block-container { padding-top: 2rem; max-width: 520px; }
[class*="st-key-voice_back"] button { height: auto; white-space: normal; }
</style>
""",
        unsafe_allow_html=True,
    )


def _show_saved(saved: dict):
    emoji = PRIORITY_EMOJI.get(saved["priority"], "🟡")
    st.success("저장했어요!")
    st.markdown(f"### {emoji} {saved['title']}")
    st.caption(f"우선순위 {saved['priority']} · 마감 {saved['due_date']}")
    if saved.get("by") == "rule":
        st.caption("※ Claude 연결이 안 돼서 간단히 정리했어요. 목록에서 제목을 눌러 고칠 수 있어요.")
    with st.expander("내가 말한 내용"):
        st.write(saved["speech"])


def render_voice_page():
    _hide_chrome()
    st.markdown("## 🎙️ 말로 할일 추가")

    saved = st.session_state.get("voice_saved")
    if saved:
        _show_saved(saved)
    else:
        result = _voice_input(auto_start=True, lang="ko-KR", key="voice_input", default=None)
        if result and result.get("text") and result.get("id") != st.session_state.get("voice_done_id"):
            # 같은 결과를 두 번 저장하지 않도록 먼저 표시
            st.session_state["voice_done_id"] = result["id"]
            speech = result["text"]
            with st.spinner("정리해서 저장하는 중…"):
                todo = voice_parser.tidy(speech, today=date.today(), ask_claude=_ask_claude)
                tm.add(todo["title"], todo["priority"], todo["due_date"])
            st.session_state["voice_saved"] = {**todo, "speech": speech}
            st.rerun()

    st.write("")
    if st.button("목록 보기", key="voice_back", use_container_width=True):
        st.session_state.pop("voice_saved", None)
        st.query_params.clear()
        st.rerun()
