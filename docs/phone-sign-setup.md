# 휴대폰 서명 — 서버 설정 (관리자가 한 번만)

휴대폰 서명은 Firebase Realtime Database(`smartexplorer-d569e`)의 `sign/` 경로를 잠깐 중계로 씁니다.
(PC가 QR 을 만들면서 `sign/<무작위 32자리>` 칸을 만들고 → 휴대폰이 서명 획을 그 칸에 쓰고 → PC가 읽은 뒤 바로 지움)

1. Firebase 콘솔 → 프로젝트 `smartexplorer-d569e` → Realtime Database → **규칙** 탭
2. 같은 폴더의 `firebase_rules.json` 내용 **전체**를 붙여 넣고 **게시**
   (기존 `installs`·`daily`·`apps` 규칙은 그대로 들어 있고, 맨 아래 `sign` 블록만 추가된 것입니다)
3. 휴대폰 쪽 화면은 https://smartgong.kr/sign/ (스마트공 사이트의 `sign/index.html`)

규칙을 올리기 전에는 PC에 "서버에 서명 중계 규칙이 아직 없습니다"라고 나옵니다.

- 서명 칸 주소는 추측할 수 없는 32자리 무작위 값이라, 그 QR 을 찍은 사람만 쓸 수 있습니다. (목록 읽기·전체 읽기는 막혀 있음)
- 받은 즉시 지우며, 안 쓰고 닫은 칸도 PC가 닫을 때 지웁니다. 비정상 종료로 남은 칸은 콘솔에서 `sign` 을 지우면 됩니다.
