"""Claude CLI(`claude -p`) 실행 도우미 — API 키가 아니라 Claude 구독 토큰으로 동작.

- PC: 이미 설치된 `claude` 명령을 그대로 쓴다 (로그인 상태 그대로).
- Streamlit Cloud(Linux): CLI가 없으므로 처음 한 번 공식 배포 서버에서 실행 파일을 받아
  `~/.cache/claude-cli/`에 둔다 (공식 install.sh와 같은 주소·같은 SHA-256 검증).
  인증은 secrets의 `CLAUDE_CODE_OAUTH_TOKEN` (PC에서 `claude setup-token`으로 발급, 1년 유효).
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import tempfile
import threading
import urllib.request
from pathlib import Path
from typing import Optional

DOWNLOAD_BASE = "https://downloads.claude.ai/claude-code-releases"
CACHE_DIR = Path.home() / ".cache" / "claude-cli"
MODEL = "haiku"          # 정리 작업은 짧고 단순 → 빠른 모델
TIMEOUT_SEC = 90

_install_lock = threading.Lock()


class ClaudeCLIError(RuntimeError):
    pass


def _platform_name() -> Optional[str]:
    if platform.system() != "Linux":
        return None
    arch = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(
        platform.machine().lower()
    )
    if not arch:
        return None
    musl = Path(f"/lib/libc.musl-{platform.machine()}.so.1").exists()
    return f"linux-{arch}{'-musl' if musl else ''}"


def _fetch(url: str, timeout: int = 30) -> bytes:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return resp.read()


def _download_binary() -> Path:
    """공식 배포 서버에서 Linux용 claude 실행 파일을 받아 검증 후 경로를 돌려준다."""
    plat = _platform_name()
    if plat is None:
        raise ClaudeCLIError("이 서버에서는 Claude CLI를 자동 설치할 수 없습니다.")

    version = _fetch(f"{DOWNLOAD_BASE}/latest").decode().strip()
    if not version[:1].isdigit():
        raise ClaudeCLIError("Claude CLI 최신 버전 정보를 받지 못했습니다.")

    target = CACHE_DIR / f"claude-{version}-{plat}"
    if target.exists():
        return target

    manifest = json.loads(_fetch(f"{DOWNLOAD_BASE}/{version}/manifest.json"))
    checksum = manifest["platforms"][plat]["checksum"]

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".part")
    sha = hashlib.sha256()
    with urllib.request.urlopen(f"{DOWNLOAD_BASE}/{version}/{plat}/claude", timeout=300) as resp, open(tmp, "wb") as f:
        while chunk := resp.read(1 << 20):
            sha.update(chunk)
            f.write(chunk)
    if sha.hexdigest() != checksum:
        tmp.unlink(missing_ok=True)
        raise ClaudeCLIError("Claude CLI 파일 검증(SHA-256)에 실패했습니다.")
    tmp.chmod(0o755)
    tmp.replace(target)
    return target


def find_claude(install: bool = True) -> str:
    """claude 실행 파일 경로. 없으면 (Linux에서) 내려받는다."""
    found = shutil.which("claude")
    if found:
        return found
    cached = sorted(CACHE_DIR.glob("claude-*-linux-*")) if CACHE_DIR.exists() else []
    cached = [p for p in cached if not p.name.endswith(".part")]
    if cached:
        return str(cached[-1])
    if not install:
        raise ClaudeCLIError("Claude CLI가 설치되어 있지 않습니다.")
    with _install_lock:
        return str(_download_binary())


def _env(token: Optional[str]) -> dict:
    env = os.environ.copy()
    # API 키가 있으면 -p 모드에서 그쪽이 우선되어 종량제 과금이 됨 → 제거
    env.pop("ANTHROPIC_API_KEY", None)
    if token:
        env["CLAUDE_CODE_OAUTH_TOKEN"] = token
    env.setdefault("DISABLE_AUTOUPDATER", "1")
    env.setdefault("CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC", "1")
    return env


def ask(prompt: str, token: Optional[str] = None, model: str = MODEL, timeout: int = TIMEOUT_SEC) -> str:
    """`claude -p`로 프롬프트를 보내고 응답 텍스트를 돌려준다. 실패 시 ClaudeCLIError."""
    exe = find_claude()
    # 프롬프트는 stdin으로 전달 (Windows .cmd 래퍼에서 줄바꿈·따옴표가 깨지지 않도록)
    cmd = [exe, "-p", "--model", model, "--max-turns", "1", "--output-format", "text"]
    # 프로젝트 파일(CLAUDE.md 등)을 읽지 않도록 빈 임시 폴더에서 실행
    with tempfile.TemporaryDirectory() as workdir:
        try:
            proc = subprocess.run(
                cmd, cwd=workdir, env=_env(token), capture_output=True, input=prompt,
                text=True, encoding="utf-8", errors="replace", timeout=timeout,
            )
        except subprocess.TimeoutExpired as e:
            raise ClaudeCLIError("Claude 응답 시간이 초과되었습니다.") from e
        except OSError as e:
            raise ClaudeCLIError(f"Claude CLI 실행 실패: {e}") from e
    if proc.returncode != 0:
        msg = (proc.stderr or proc.stdout or "").strip()[:300]
        raise ClaudeCLIError(f"Claude CLI 오류 (코드 {proc.returncode}): {msg}")
    return proc.stdout
