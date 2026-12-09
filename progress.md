# Progress — 현재 상황

**최종 업데이트**: 2026-12-09 (Session S006)

---

## 전체 진행률

| Phase | 상태 | 비고 |
|-------|------|------|
| Phase 1: 뼈대 | ✅ 완료 | Gate 통과 |
| Phase 2: 핵심 기능 | ✅ 완료 | Gate 통과 |
| Phase 3: 배포·모바일 | ✅ 완료 | 제목 정렬·모바일 줄바꿈 해결 (S004) |
| Phase 3.6: 로컬 실행 편의 | ✅ 완료 | 아이콘·바로가기 (S005) |
| Phase 3.7: 음성 할일 추가 | 🟡 코드 완료 | 배포·폰 확인 대기 (S006) |
| Phase 4: 마무리 | ⬜ 대기 | 테스트·에러 핸들링·README |

---

## 최근 세션 (S006) — 2026-12-09 🎙️ 음성 할일 추가

### 완료
- 폰에서 `앱주소/?voice=1`을 열면 **바로 듣기 시작** → 말이 2.5초 끊기면 종료 → Claude CLI가 정리 → **즉시 저장** → "저장했어요!" 후 끝
  - 자동 시작이 막히면 큰 빨간 마이크 버튼을 한 번 탭
  - 여러 가지를 말해도 할일 하나로 합침 / 우선순위 기본 보통 / 마감 기본 오늘+7일
- 새 파일: `src/voice_component/index.html`(Web Speech API ko-KR 컴포넌트, 빌드 불필요), `src/voice_page.py`(음성 화면),
  `src/voice_parser.py`(정리 로직 + 규칙 기반 대체), `src/claude_cli.py`(CLI 실행·클라우드 자동 설치)
- 메인 화면 위에 "🎙️ 말로 할일 추가하기" 버튼 추가 (타이핑 입력은 그대로)
- pytest 26개 통과 (`tests/test_voice_parser.py`, `tests/test_claude_cli.py`)
- PC 확인: 인식 결과를 주입해 "음 내일까지 … 급해" → "🔴 … 확인하기 / 높음 / 내일"로 Supabase에 저장됨 (테스트 항목은 바로 삭제)

### 폰 테스트 후 수정 (미커밋)
- 배포 후 폰에서 동작 확인됨. 사용자 요청으로 정리 규칙 3가지 추가(회의비 앞머리 / 날짜·시간 힌트 있으면 제목에 / 이름 정확히), 말 끊김 대기 2.5초→5초
- 실제 Claude 확인: "다음 주 화요일 오후 2시에 정태호 팀장님하고 최윤서 교수님이랑 회의" → "회의비 12/16(화) 14:00 정태호 팀장님, 최윤서 교수님 회의"
- pytest 36개 통과
- 추가 수정(사용자 강조): 말한 날짜는 마감일이 아니라 제목에만 넣고, 마감일은 무조건 말한 날+7일로 고정. "금요일까지 예산안 제출 급해" → "12/11(금)까지 예산안 제출" (마감 12/16)

- 무전기 방식으로 변경(미커밋): 버튼을 누르고 있는 동안만 녹음, 손 떼면 저장. 자동 시작·침묵 종료 제거. 길게 누를 때 메뉴·글자 선택 방지. PC에서 가짜 인식기로 누름→끊김 재시작→뗌→저장까지 확인 (테스트 항목 삭제)

### Streamlit Cloud에서 Claude CLI 쓰는 방법
- 클라우드엔 CLI가 없어서, 서버가 처음 뜰 때 공식 배포 서버(downloads.claude.ai)에서 Linux 실행 파일(약 300MB)을 받아
  `~/.cache/claude-cli/`에 둠 (SHA-256 검증, 백그라운드). 서버가 재시작되면 다시 받음
- 인증: PC에서 `claude setup-token` → 나온 토큰을 Streamlit Cloud 앱 Settings → Secrets에
  `CLAUDE_CODE_OAUTH_TOKEN = "sk-ant-oat01-..."` 로 추가 (구독으로 동작, API 키 아님, 1년 유효)
- CLI 다운로드·인증이 실패해도 **규칙 기반 간이 정리로 저장은 됨** (화면에 안내 문구 표시)

### 미검증 (배포 후 확인 필요)
- 클라우드에서 CLI 다운로드·토큰 인증 실제 동작 (일부 사용자가 setup-token 401 오류를 보고한 적 있음)
- 갤럭시 크롬에서 페이지 열자마자 자동 녹음 시작되는지 (안 되면 버튼 한 번 탭)

### 다음 할 일
1. 사용자: `claude setup-token` → Streamlit secrets 등록
2. 사용자 승인 후 commit + push → 클라우드 배포
3. 폰 크롬에서 `앱주소/?voice=1` 열기 → 메뉴 → "홈 화면에 추가" → 측면 버튼 연결

---

## (이전) 최근 세션 (S005) — 2026-07-31

### 완료
- **실행 아이콘 + 바로가기 생성**
  - `tools/make_icon.py` — Pillow로 `.ico` 생성 (인디고→스카이블루 그라데이션 + 체크리스트)
  - `assets/todo.ico` — 16/32/48/64/128/256 멀티 사이즈
  - 바로가기 `나의 할일.lnk` 2곳: 바탕화면, 시작 메뉴(`%APPDATA%\...\Start Menu\Programs`)
  - 바로가기 타깃은 `cmd.exe /c run.bat` (최소화 실행)
    → `.bat`을 직접 타깃으로 두면 Windows가 작업 표시줄 고정을 허용하지 않기 때문

### 알게 된 것
- **Windows 11은 프로그램에서 작업 표시줄 고정(`taskbarpin` verb)을 차단**함.
  `Shell.Application`으로 verb 목록을 조회해도 "작업 표시줄에 고정"이 없음
  (있는 것은 "시작 화면에 고정"뿐). → 사용자가 드래그 또는 우클릭으로 직접 고정해야 함
- **run.bat의 PATH 문제는 해소됨**: `streamlit.exe`, `pip.exe` 모두
  `C:\Users\TMLEE\AppData\Local\Programs\Python\Python312\Scripts\`로 정상 해석됨
  (S004에 기록된 "Store 스텁에 가려짐" 이슈는 `python` 명령에 한정된 것으로 보임)

### 미검증
- 바로가기를 실제로 더블클릭해 앱이 뜨는지는 확인하지 않음 (서버 기동을 피함)

### 다음 할 일
1. Streamlit Cloud에 배포 반영 (git push) — **여전히 배포본 미반영, S004부터 이월**
2. Phase 4: pytest 테스트 작성 (todo_manager.py), 에러 핸들링, README.md
3. plan.md와 task.md의 Phase 3 정의 불일치 정리

---

## 이전 세션 (S004) — 2026-07-31

### 완료
- **모바일 긴 제목 편집 불가 버그 수정** (app.py CSS)
  - 근본 원인 1: 선택자가 `button[data-testid="baseButton-secondary"]`였는데
    Streamlit 1.39부터 testid가 `stBaseButton-secondary`로 변경 → **CSS가 전혀 적용되지 않고 있었음**
    (S003의 "제목 왼쪽 정렬 미해결"도 동일 원인)
  - 근본 원인 2: 모바일 `.stButton > button { min-height: 2.6rem }` + 버튼 기본 한 줄 처리로
    제목 2번째 줄이 잘려 탭 영역 소실. PC는 폭이 넓어 증상이 안 보였음
  - 해법: 선택자를 `[class*="st-key-title_"]`로 교체 (key 기반, 버전 변화에 강함)
    + `white-space: normal`, `height: auto`, `overflow-wrap: anywhere`
    + `st.columns(..., vertical_alignment="center")`로 다중 행 정렬
- 빈 라벨 경고 제거 (`st.checkbox("")` → `"완료"` + collapsed)
- **로컬 실행 환경 확인**: Python 3.12.10 (PATH 미등록), 의존성 설치 완료

### 검증
- 폰(같은 Wi-Fi, http://<로컬IP>:8501)에서 긴 제목 2줄 표시 + 탭 편집 진입 정상 확인
- 서버 HTTP 200, Traceback 0건

### 다음 할 일
1. Streamlit Cloud에 배포 반영 (git push) — **아직 배포본에는 미반영**
2. Phase 4: pytest 테스트 작성 (todo_manager.py), 에러 핸들링, README.md
3. plan.md와 task.md의 Phase 3 정의 불일치 정리 (아래 참고)

### 알려진 이슈
- ~~`run.bat`이 `streamlit`을 PATH에서 찾는데, 이 PC는 `python`이 Microsoft Store 스텁에 가려져 실패~~
  → S005에서 재확인 결과 `streamlit`/`pip`은 PATH에서 정상 해석됨 (해소)
- plan.md의 Phase 3 = "고급 기능(카테고리·검색·내보내기)" vs task.md의 Phase 3 = "배포·모바일" — 정의가 다름

---

## 최근 세션 (S003) — 2026-07-23

### 완료
- **Supabase 연동**: todo_manager.py를 JSON 파일 → Supabase Cloud DB로 교체
- **데이터 마이그레이션**: migrate.py로 기존 5개 항목 Supabase로 이전
- **Streamlit Cloud 배포**: https://my-todo-app-elrsqe6nwm3jvnct8kxhqg.streamlit.app/
- **모바일 반응형 CSS**: 버튼 터치 크기, 폰트 크기 최적화
- **UI 개선**:
  - 편집 버튼(✏️) 제거 → 제목 클릭으로 수정 모드 진입
  - 삭제 버튼(🗑️)만 오른쪽에 표시
  - Android 홈 화면에 앱으로 추가 가능

### 미해결
- 제목 버튼 왼쪽 정렬 문제 (CSS 선택자가 Streamlit 내부 구조와 불일치 가능성)

### 현재 상태
- PC·폰 모두 동일한 URL로 접속 가능
- Supabase DB에 데이터 저장 (앱 재시작해도 유지)
- Android Chrome에서 홈 화면 추가 시 앱처럼 실행

### 다음 할 일
1. 제목 버튼 왼쪽 정렬 CSS 해결 (F12 Inspector로 실제 HTML 구조 확인 필요)
2. Phase 4: pytest 테스트 작성
3. 에러 핸들링

---

## 인프라 정보
| 항목 | 값 |
|------|-----|
| 앱 URL | https://my-todo-app-elrsqe6nwm3jvnct8kxhqg.streamlit.app/ |
| GitHub | https://github.com/taikmin/my-todo-app |
| Supabase URL | https://hcjzaxbgmzbqzyelhzwl.supabase.co |
| Supabase 키 위치 | .streamlit/secrets.toml (로컬), Streamlit Cloud Secrets (배포) |

---

## 이전 세션 (S002) — 2026-07-23

### 완료
- 할일 편집 기능 구현 (update() 함수 + 인라인 편집 폼)
- plan.md를 실제 프로젝트 기준으로 재정의
