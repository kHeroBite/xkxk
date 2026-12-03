; 별별UI 매니페스트 생성기 미출시 진단 목록(RS2008 출시 추적, 부록 a20 §4.3)

### New Rules

Rule ID | Category | Severity | Notes
--------|----------|----------|-------
XKUIGEN001 | XkxkUi.Manifest | Error | JSON 문법 오류·schema 값 불일치
XKUIGEN002 | XkxkUi.Manifest | Warning | 모르는 키
XKUIGEN004 | XkxkUi.Manifest | Error | 필수 키 누락·형식 불일치·@ 참조 문법 오류
XKUIGEN005 | XkxkUi.Manifest | Error | 같은 종류 안 id 중복
XKUIGEN006 | XkxkUi.Manifest | Error | 메뉴 commandId·parent·order 참조를 찾을 수 없음
XKUIGEN007 | XkxkUi.Manifest | Error | 창 내용 키·형식 키 조합 오류, 아이콘 그림 원천 개수 오류
XKUIGEN008 | XkxkUi.Manifest | Error | 문구 원천 kind·pattern {lang}·사전 값 오류
