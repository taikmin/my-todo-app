# 음성 할일 (안드로이드 앱)

측면 버튼 두 번 → 이 앱이 열리고 바로 듣기 → 말한 내용을 `(정리 안 됨) 원문`으로 Supabase에 즉시 저장
→ 화면 뒤에서 Streamlit 앱 `?tidy=1`을 열어 Claude가 정리 → 저절로 닫힘.

## 다시 빌드하려면
1. `secrets.properties.example`을 `secrets.properties`로 복사해 값 채우기 (이미 PC에 있으면 그대로)
2. `voice-todo.jks`(서명 키)가 이 폴더에 있어야 새 버전을 덮어 설치할 수 있음 — **잃어버리지 말 것**
3. Android SDK(platform 35) 경로를 `local.properties`의 `sdk.dir`에 적고:
   ```
   gradlew testReleaseUnitTest assembleRelease
   ```
4. 결과: `app/build/outputs/apk/release/app-release.apk`

`secrets.properties`, `*.jks`, `*.apk`는 `.gitignore`로 GitHub에 올라가지 않습니다.
