# 문서 지도 — 별별UI(frameworks/ui)

## 현행 문서
| 경로 | 역할 | 읽을 시점 |
|---|---|---|
| `CLAUDE.md` | 영역 지침 진입점(`@AGENTS.md` 한 줄) | 세션 시작(자동 로딩) |
| `AGENTS.md` | 영역 규칙(책임·수정 범위·읽는 순서·빌드·레이어 원칙) | 세션 시작, 작업 범위를 정할 때 |
| `INFRA.md` | 실행 환경(커밋 금지) | 빌드·배포·시험·접속 시(목차 Grep→절) |
| `plan/README.md` | 정본 문서 색인(진입점 `plan/index.json`) — 요구·설계·계획·결정. 하위 `plan/**/*.md`·`plan/index.json` 포함(문서 목록의 정본은 index.json documents) | 계획 수립·작업 착수 전 |
| `README.md` | UI PoC(별별UI) 빌드·실행·자동화 인자 안내 | 빌드·실측 시 |
| `docs/README.md` | 별별UI 소비자 문서 진입점(시작하기·확장·AI 안내·MCP 서버·판 호환 변경기록·공개 API 명세). 하위 `docs/**/*.md` 포함(`docs/api/` 는 생성물, 생성기 `tools/gen_api_docs.py`) | 다른 프로젝트가 별별UI 를 쓸 때·공개 API 를 바꿀 때 |
| `LAYERS.md` | 소스 계층 분류표(자동 생성물, 생성기 `tools/classify_layers.py`) | 레이어 배치를 확인·변경할 때 |
| `HISTORY.md` | 작업 이력(최신이 위, 2026-11-24 Pd 에서 UI 항목 이전) | 작업 마무리(DONE) 때 항목 추가, 이전 경과를 찾을 때 |
| `LESSONS.md` | 교훈 로그(최신이 위, 2026-11-24 Pd 에서 UI 항목 이전) | 작업 마무리(DONE) 때 항목 추가, 같은 실수 재발이 의심될 때 |
| `plan/05_아키텍처/01_XKXK_저장소구조.md` | XKXK 모노레포·별별UI 영역 디렉터리 구조 정본(UADR-0001) | 폴더·영역 경계·하네스 경로 설정을 바꿀 때 |
| `plan/90_결정관리/이전기록_2026-11-24.md` | Pd 에서 옮긴 경위·사용자 원문·복사 범위·남은 작업·대화 기록 이전 명령. 하위 `plan/90_결정관리/이전기록_2026-11-24_경로고정목록.md`·`plan/90_결정관리/이전기록_2026-11-24_사용자파일대조.md`(UTODO-0004·0005 근거)·`plan/90_결정관리/이전기록_2026-11-24_Pd열린UI과제.md`(UTODO-0006 근거, Pd 열린 UI TODO 발췌) 포함 | 이전 경위·Pd 쪽 남은 작업을 찾을 때, Pd 경로가 박힌 스크립트를 고칠 때 |
| `test/README.md` | 재사용 시험 자산 색인(test_root)·계층·안전 규칙·도구 이름 색인. 하위 `test/README_색인부록.md`(도구별 상세 행, UTODO-0090 300줄 분리)·`test/common/testdata/README.md` 포함 | 시험 도구를 고르거나 새 회차를 만들 때 |
| `tools/README.md` | 재사용 개발 도구 색인(tools_root) | 개발·검증 도구를 고르거나 추가할 때 |
| `assets/README.md` | 디자인 자산 폴더 구조·이름·형식·라이선스 규칙. 하위 `assets/logo_backup_20261030/MANIFEST.md` 포함 | 아이콘·로고·이미지·폰트 추가·사용 시 |
| `ref/README.md` | 외부 참조 색인(ref_root) | 오픈소스·경쟁 제품을 참고하기 전 |
| `vendor/NOTICE-pd.md` | 동봉 외부 소스 고지 | vendor 갱신·라이선스 확인 시 |

## 보관 문서
| 경로 | 역할 | 읽을 시점 |
|---|---|---|
