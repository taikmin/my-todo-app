import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import claude_cli as cc  # noqa: E402


def test_env_removes_api_key_and_sets_token(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "should-be-removed")
    env = cc._env("tok-123")
    assert "ANTHROPIC_API_KEY" not in env          # 종량제 과금 방지
    assert env["CLAUDE_CODE_OAUTH_TOKEN"] == "tok-123"


def test_ask_passes_prompt_via_stdin(monkeypatch):
    seen = {}

    def fake_run(cmd, **kw):
        seen["cmd"], seen["input"] = cmd, kw["input"]
        return subprocess.CompletedProcess(cmd, 0, stdout='{"title":"x"}', stderr="")

    monkeypatch.setattr(cc, "find_claude", lambda install=True: "claude")
    monkeypatch.setattr(cc.subprocess, "run", fake_run)
    assert cc.ask("줄바꿈\n있는 \"프롬프트\"") == '{"title":"x"}'
    assert seen["input"] == "줄바꿈\n있는 \"프롬프트\""
    assert "-p" in seen["cmd"] and "--model" in seen["cmd"]


def test_ask_raises_on_cli_error(monkeypatch):
    monkeypatch.setattr(cc, "find_claude", lambda install=True: "claude")
    monkeypatch.setattr(
        cc.subprocess, "run",
        lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, stdout="", stderr="401 Invalid bearer token"),
    )
    with pytest.raises(cc.ClaudeCLIError, match="401"):
        cc.ask("hi")


def test_ask_raises_on_timeout(monkeypatch):
    def slow(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, 1)

    monkeypatch.setattr(cc, "find_claude", lambda install=True: "claude")
    monkeypatch.setattr(cc.subprocess, "run", slow)
    with pytest.raises(cc.ClaudeCLIError):
        cc.ask("hi")
