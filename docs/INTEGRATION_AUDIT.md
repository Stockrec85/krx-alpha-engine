# Codex Cloud 초기 상태 감사 · 2026-12-12

## 기준과 보존

- 기존 체크아웃 `/workspace/krx-alpha-engine`의 `work`, HEAD `5864b18c37145d640016b62bbb08351a43ab25a1`. GitHub에 직접 조회한 `main`과 같은 커밋이다. 기존 `origin/main` 캐시는 `235a013`으로 뒤처져 있었으므로 원격 조회로 비교했다.
- 원격 기준 대비 수정 17개, 미추적 테스트 2개였다. 애플리케이션 P0/P1과 파생 3분봉 변경은 원본 체크아웃에 그대로 있고, 소스 전용 archive 브랜치 `archive/codex-pre-normalization-20261212`의 커밋 `bff886dc829319bdb9cc4cc74736e84635c8d7c3`에 19개 파일을 보존했다. 원본 바이트와 archive 소스를 비교하고 SHA-256으로 별도 코드 패치를 검증했다. 비공개 보존본은 공개 원격에 올리지 않았다.
- `feature/engine-project-governance`는 공식 기준에서 시작한 별도 작업 트리다. 이 구분으로 사전 검토가 필요한 구현 변경을 운영 문서·CI 리뷰와 섞지 않는다. 운영 작업은 [Issue #1](https://github.com/Stockrec85/krx-alpha-engine/issues/1)에 기록한다.
- GitHub에 `develop`을 기준 커밋에서 생성했다. 연결에 쓰기 권한은 있으나 관리자 권한이 없다. [보호·운영 통제](GIT_WORKFLOW.md)

## 코드와 자료 점검

| 범위 | 확인 결과 |
|---|---|
| 로컬 P0/P1 | 세션 기반 완료 판단, 미확인 날짜 fail-closed, 추정 스냅샷 배제, cohort 및 membership ID 방어, 미해결 성과 차단을 코드와 테스트로 확인했다. |
| 파생 3분봉 | `pilot.fetch_batch`가 키움 1분봉을 받아 검증된 연속매매 시간에 맞춰 완전한 3개 행을 집계한다. `kiwoom_3m` 소스와 전용 버전, 스냅샷 필터·캐시 실행으로 기존 5분봉과 분리된다. 신규 3분봉은 모의 HTTP E2E 검증 범위다. |
| 비공개 데이터·스냅샷 | 현재 `KRX_PRIVATE_DIR`이 환경이나 프로젝트 설정에 지정돼 있지 않아 DB·스냅샷 실물 및 신규 3분봉 Dataset ID 확인은 BLOCKED다. 기존 5분봉 ID는 아래 보고서 값이다. |
| 인증정보 검사 | 보존한 19개 소스 경로에서 비공개 파일 형식은 발견되지 않았다. Gitleaks 8.28.0으로 소스 패치를 redaction 검사했고 탐지는 없었다. |
| 다른 VM | 실제 HEAD·브랜치·패치 미제출로 중복 내용과 충돌 비교는 BLOCKED다. |
| 코드 경계 위험 | `observe_pilot_bars.py`와 `backtest/observed_input.py`는 5분봉의 관측·forward 재생에 고정돼 있어 새 3분봉의 시점 증빙 경로가 별도로 필요하다. 스냅샷의 가격 커버리지는 적어도 한 분봉이 있는 날을 확인한다. 일중 누락의 원인과 격자 완전성은 별도 실측 기준이 필요하다. Backtest의 명부 조회와 일부 연구 스크립트는 별도 진입점이므로 동일 cutoff·ISIN 계약의 교차 검토가 필요하다. |

| 보고된 데이터셋 | ID |
|---|---|
| 기존 Phase 2 | `cfcb74dcd99c0908e5df5b4057f9a20e02c75625761c17be1d250da68a389b82` |
| Phase 3 5분봉 재구성 | `1c5d9bb8e84a3241eeefd6efe169e85d99f8ec158ab6e80b1a71e7e4ad1cb695` |
| 신규 실측 파생 3분봉 | BLOCKED |

[기존 Phase 2 검증](PHASE2_PILOT.md) · [기존 Phase 3 시험 입력](PHASE3_REPORT.md) · [현재 테스트](TEST_REPORT.md)
