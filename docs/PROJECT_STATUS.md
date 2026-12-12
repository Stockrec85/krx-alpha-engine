# 통합 개발 현황 · 2026-12-12

공식 기준은 GitHub `main`의 `5864b18c37145d640016b62bbb08351a43ab25a1`이다. 최신 P0/P1·파생 3분봉은 Codex 보존본에서 검증했으며 승인된 main 반영으로 집계하지 않는다. 공개 대시보드 JSON의 마지막 갱신일은 2026-12-05다. [문서별 단계 표현과 기준](ROADMAP.md) · [작업 환경 감사](INTEGRATION_AUDIT.md)

상태는 `NOT_STARTED` → `IN_PROGRESS` → `IMPLEMENTED` → `UNIT_TEST_PASSED` → `INTEGRATION_TEST_PASSED` → `REAL_DATA_VALIDATED` → `COMPLETED` 순서로 검증 근거를 표시한다. `BLOCKED`는 선행 자료·권한·검증 조건으로 진행할 수 없는 항목이다. 각 행은 해당 범위의 상태다.

| 기준 | 범위 | 상태 | 검증 및 제한 |
|---|---|---|---|
| Phase 0 | 요구사항·출처·로드맵·대시보드 | COMPLETED | 기존 공식 상태 JSON과 대시보드 테스트 확인 |
| Phase 1 | 공급처 표본 검증 | REAL_DATA_VALIDATED | 키움·KIS 표본. 전체 보존 범위와 공급 조건은 Phase 완료 전 검증 대상 |
| Phase 2 | 기존 4종목 통합 적재 | REAL_DATA_VALIDATED | 248거래일, 가격 77,097행과 스냅샷 독립 재생성 기록. 전체 시장으로 확대는 진행 중 |
| Phase 3 | 로드맵의 품질 검증 | INTEGRATION_TEST_PASSED | 세션·중복·해시·ISIN 회귀. 결측 원인과 기업행위 등 시장 전체 검증 미완료 |
| Phase 3 보고서 | 오프라인 5분봉 참조 전략 | INTEGRATION_TEST_PASSED | 실제 과거 스냅샷 재생. 신호 가용 시각 증빙 부족으로 완료 거래 0건, 성과 판단 보류 |
| Phase 4 | 로드맵의 공통·엔진별 특징 생성 | IN_PROGRESS | 스윙 특징·전략 코드 일부 존재. 전체 독립 평가 기준은 미충족 |
| Phase 4 보고서 | 봉 가용성 관측과 forward 동결 | INTEGRATION_TEST_PASSED | 수신·정정, replay cutoff·동결 테스트. 가용성이 입증된 독립 실데이터 평가 구간 없음 |
| Phase 3 로컬 | 파생 3분봉 DB → 스냅샷 → 백테스트 | INTEGRATION_TEST_PASSED | 보존 브랜치의 모의 HTTP E2E와 5분봉 호환성 검증 |
| Phase 3 로컬 | 키움 인증·파생 3분봉 실데이터 | BLOCKED | 읽기 전용 OAuth에서 `kiwoom_3`. 네이티브 3분봉 지원 및 파생 결과 미확인 |
| Phase 2 확대 | 100종목 가격 커버리지 실측 | BLOCKED | 이번 환경에 승인된 데이터 경로와 전체 실측 결과가 제공되지 않음 |
| 독립 연구 | Holdout·walk-forward 실성과 | BLOCKED | 충분한 관측·증빙 기간과 동결 기준 필요 |
| 포트폴리오 | TOP-N 공용 자본·현금·위험 검증 | NOT_STARTED | 기존 `Portfolio` 체결·현금 구현과 별도로 통합 평가 계약 필요 |
| 통합 | Meta Muse·GPT Dot 기존 작업본 도착 | BLOCKED | 각 환경의 base/HEAD, 브랜치나 코드 패치, 테스트와 데이터셋 근거 미제출 |

[테스트 보고](TEST_REPORT.md) · [업무 배분](WORK_ALLOCATION.md)
