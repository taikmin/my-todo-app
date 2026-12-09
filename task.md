# Task — Session S007

**날짜**: 2026-12-10
**목표**: 측면 버튼으로 여는 폰 전용 음성 앱(APK)
**상태**: APK 완성 · 폰 테스트 대기 (커밋·푸시는 사용자 승인 후)

## Phase 3.8: 폰 전용 음성 앱 (S007)
- [x] Streamlit: 원문 할일 정리 모듈 (`src/retidy.py`) + `?tidy=1` 화면 + 메인 화면 열 때 자동 정리
- [x] pytest (`tests/test_retidy.py` 포함 43개 통과)
- [x] 안드로이드 앱 (`android/`): 자동 듣기, 원문 즉시 저장, 오프라인 보관, 화면 뒤 정리, 자동 닫힘
- [x] 단위 테스트 (`TodoFactoryTest` 6개 통과) + APK 빌드·서명
- [ ] Streamlit Cloud 배포 (push 후에야 `?tidy=1` 정리가 동작 — 그 전엔 원문으로 저장됨)
- [ ] 폰에 APK 설치 + 마이크 권한 허용 (사용자)
- [ ] 측면 버튼 두 번 누르기 → 앱 열기 → "음성 할일" 연결 (사용자)
- [ ] **GATE**: 폰에서 측면 버튼 → 말하기 → 정리된 할일 확인

---

# Task — Session S006

**날짜**: 2026-12-09
**목표**: 음성(무전기 방식)으로 할일 추가 기능
**상태**: 코드 완료 · 배포 대기 (사용자 승인 후 push)

## Phase 3.7: 음성 할일 추가 (S006)
- [x] 음성 인식 컴포넌트 (`src/voice_component/index.html`, Web Speech API ko-KR, 자동 시작 + 버튼 대체)
- [x] Claude CLI 실행/설치 모듈 (`src/claude_cli.py`)
- [x] 음성 정리 모듈 (`src/voice_parser.py`) — Claude 정리 + 규칙 기반 대체
- [x] 음성 화면 (`src/voice_page.py`) + `app.py`에 `?voice=1` 분기 + 메인 화면 "말로 할일 추가하기" 버튼
- [x] pytest 작성·통과 (`tests/test_voice_parser.py`, `tests/test_claude_cli.py` — 26개)
- [x] PC 브라우저에서 동작 확인 (마이크 대신 인식 결과 주입 → Claude 정리 → Supabase 저장 확인, 테스트 항목 삭제함)
- [ ] `claude setup-token` 토큰을 Streamlit Cloud secrets `CLAUDE_CODE_OAUTH_TOKEN`에 등록 (사용자)
- [ ] Streamlit Cloud 배포 (사용자 승인 후 push)
- [ ] 클라우드에서 Claude CLI 자동 설치·인증 동작 확인 (실패해도 규칙 기반으로 저장됨)
- [ ] 폰 홈 화면에 `앱주소/?voice=1` 바로가기 추가 + 측면 버튼 연결 (사용자)
- [ ] **GATE**: 폰에서 말하기 → 할일 저장 확인

---

# (이전) Task — Session S004

**날짜**: 2026-07-31
**목표**: 모바일에서 긴 제목 편집 불가 버그 수정
**상태**: 완료 (배포 반영은 미완)

---

## Phase 1: 프로젝트 뼈대
- [x] 폴더 구조 생성 (src/, tests/, data/)
- [x] requirements.txt 작성
- [x] 기본 Streamlit 앱 뼈대
- [x] **GATE**: streamlit run app.py 정상 표시 ✅

## Phase 2: 핵심 기능
- [x] 할일 추가 (제목·우선순위·마감일)
- [x] 할일 목록 조회 (필터·정렬·진행률 바)
- [x] 완료 체크/해제
- [x] 할일 삭제 (개별·완료 일괄)
- [x] 할일 편집 (S002 추가)
- [x] **GATE**: CRUD 전체 동작 확인 ✅

## Phase 3: 배포 및 모바일 (S003 신규)
- [x] Supabase DB 연동 (JSON → Cloud DB)
- [x] 기존 데이터 마이그레이션 (migrate.py)
- [x] Streamlit Cloud 배포
- [x] 모바일 반응형 CSS 추가
- [x] 편집 버튼 제거 → 제목 클릭으로 수정
- [x] 편집·삭제 버튼 같은 행에 배치
- [x] 제목 버튼 왼쪽 정렬 (S004 해결 — testid 변경이 원인이었음)

## Phase 3.5: 모바일 버그 수정 (S004)
- [x] 긴 제목이 2줄 넘어갈 때 편집 진입 불가 버그 수정
- [x] 제목 버튼 CSS 선택자를 key 기반(`st-key-title_`)으로 교체
- [x] 체크박스·삭제 버튼 세로 중앙 정렬
- [x] **GATE**: 폰에서 긴 제목 표시·편집 진입 확인 ✅
- [ ] Streamlit Cloud 배포 반영 (git push) — 다음 세션

## Phase 4: 마무리
- [ ] 테스트 작성 (pytest — todo_manager.py 단위 테스트)
- [ ] 에러 핸들링 (빈 제목, 잘못된 날짜 등)
- [ ] README.md 작성
- [ ] run.bat의 Python 경로 문제 수정
- [ ] plan.md / task.md의 Phase 3 정의 불일치 정리
- [ ] **GATE**: pytest 전체 통과
