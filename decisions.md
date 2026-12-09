# Decisions — 설계 결정 기록 (ADR-lite)

> 왜 이런 선택을 했는지 기록합니다.
> 나중에 "왜 이렇게 했지?" 하고 돌아볼 때 유용합니다.

---

## DEC-01: 그래프 라이브러리 — Plotly 선택

**날짜**: 2026-XX-XX | **세션**: S001

### Context
- Streamlit 앱에서 그래프를 표시해야 함
- 사용자가 마우스로 줌/팬/호버 가능해야 함

### Decision
- **Plotly** 선택

### Alternatives Considered
- A) Matplotlib — 정적 이미지, 인터랙티브 불가 → 기각
- B) Altair — Streamlit 지원 좋으나 대용량 데이터에 느림 → 대안 유지
- C) Plotly — 인터랙티브 + Streamlit 네이티브 → **채택**

---

## DEC-02: 데이터 저장 — JSON 선택

**날짜**: 2026-XX-XX | **세션**: S001

### Context
- TODO 앱에서 할 일 데이터를 영구 저장해야 함
- SQLite vs JSON vs CSV 비교

### Decision
- **JSON** 선택 (단순 구조, 외부 의존성 없음)

### Alternatives Considered
- A) SQLite — 과도 (이 규모에선 불필요)
- B) CSV — 구조적 데이터 표현 어려움
- C) JSON — 간단, Python dict와 직접 매핑 → **채택**

---

## DEC-03: 음성 할일 — Web Speech API + Claude CLI(구독 토큰)

**날짜**: 2026-12-09 | **세션**: S006

### Context
- 폰에서 버튼 하나 누르고 말하면 정리해서 할일 하나로 저장하고 싶음
- 정리는 API 키(종량제)가 아니라 **Claude CLI**로 (사용자 요구)

### Decision
- 음성→글자: **Chrome Web Speech API** (무료, 서버 불필요). 빌드 없는 자체 Streamlit 컴포넌트로 구현
- 정리: **`claude -p --model haiku`** + `CLAUDE_CODE_OAUTH_TOKEN`(`claude setup-token`) — 클라우드에선 공식 실행 파일을 런타임에 내려받음
- CLI 실패 대비 **규칙 기반 간이 정리**로 대체해 저장은 항상 되게 함

### Alternatives Considered
- A) Whisper 등 서버 음성 인식 — 비용·용량 부담 → 기각
- B) Anthropic API / BizRouter 키 — 사용자가 CLI를 원함 → 기각
- C) packages.txt로 nodejs + npm 설치 — Debian nodejs 버전이 낮고 전역 설치 권한 문제 → 기각
- D) streamlit-mic-recorder — 자동 시작 불가(버튼 필수) → 기각

---

## DEC-04: 폰 전용 음성 앱 — 원문 먼저 저장, 정리는 Streamlit의 Claude CLI

**날짜**: 2026-12-10 | **세션**: S007

### Context
- 갤럭시 측면 버튼으로 바로 듣기 시작하는 앱이 필요 (Chrome 페이지는 자동 녹음 시작이 불안정)
- Claude 정리는 API 키 없이 기존 구독 토큰(CLI)으로, 폰에는 토큰을 두지 않기

### Decision
- 네이티브 APK(Java, 라이브러리 없음) + 폰 내장 SpeechRecognizer
- 말한 원문을 `(정리 안 됨)` 제목으로 Supabase에 **먼저 저장** → 할일이 절대 사라지지 않음
- 정리는 APK가 WebView로 Streamlit `?tidy=1`을 열어 서버의 Claude CLI가 처리. 실패 시 메인 화면을 열 때 재시도

### Alternatives Considered
- A) APK에서 Claude API 직접 호출 — API 키 필요, 토큰이 폰에 남음 → 기각
- B) 정리가 끝날 때까지 저장을 미룸 — 인터넷·Streamlit이 안 되면 할일을 잃음 → 기각
- C) Kotlin/Compose — 빌드 도구·용량 부담, 이 정도 화면엔 과함 → 기각

---

## (새 결정 시 여기에 추가)
