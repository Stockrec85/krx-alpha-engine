# 통합 개발 현황 · 2026-12-13

공식 운영 기준 `main`은 `5864b18c37145d640016b62bbb08351a43ab25a1`이고, 공식 통합 기준 `develop`은 `360fb3955769867306b4ca7f20ac046887bc585b`다. PM은 Review 07 병합 결과와 병합 후 CI 129건 통과를 검토해 **G0 PASS**를 최종 승인했다. Review 08에서 그 결과를 공식 문서에 반영했다. 양쪽 공식 브랜치는 Ruleset 29395042로 보호된다. [PR #2](https://github.com/Stockrec85/krx-alpha-engine/pull/2) · [CI 실행](https://github.com/Stockrec85/krx-alpha-engine/actions/runs/49070318557)

P0/P1 및 파생 3분봉은 별도 Feature Archive `bff886dc829319bdb9cc4cc74736e84635c8d7c3`에서 추적한다. 전략 성과·실데이터 재구축·정규 운영 승인은 각 Gate에서 별도로 관리한다. 공개 대시보드 JSON의 마지막 갱신일은 2026-12-05다. [Quality Gate Register](QUALITY_GATE_REGISTER.md) · [단계 정의](ROADMAP.md)

상태는 `NOT_STARTED` → `IN_PROGRESS` → `IMPLEMENTED` → `UNIT_TEST_PASSED` → `INTEGRATION_TEST_PASSED` → `REAL_DATA_VALIDATED` → `COMPLETED` 순서로 검증 근거를 표시한다. `BLOCKED`는 선행 자료·권한·검증 조건으로 진행할 수 없는 항목이다. 각 행은 해당 범위의 상태다.

| 기준 | 범위 | 상태 | 검증 및 제한 |
|---|---|---|---|
| Phase 0 | 요구사항·출처·로드맵·대시보드 | COMPLETED | 기존 공식 상태 JSON과 대시보드 테스트 확인 |
| Phase 1 | 공급처 표본 검증 | REAL_DATA_VALIDATED | 키움·KIS 표본. 전체 보존 범위와 공급 조건은 Phase 완료 전 검증 대상 |
| 현재 Codex Cloud | KIS·KRX 읽기 전용 표본 | REAL_DATA_VALIDATED | KIS 일봉과 KRX KOSPI 명부 표본 조회 성공. 전체 기간·기존 DB의 검증과 별개 |
| 현재 Codex Cloud | 키움·DART 인증 | BLOCKED | 키움 OAuth `kiwoom_3`, DART 설정 미주입. Owner 확인 전 재시도 보류 |
| Phase 2 | 기존 4종목 통합 적재 | REAL_DATA_VALIDATED | 248거래일, 가격 77,097행과 스냅샷 독립 재생성 기록. 전체 시장으로 확대는 진행 중 |
| Phase 3 | 로드맵의 품질 검증 | INTEGRATION_TEST_PASSED | 세션·중복·해시·ISIN 회귀. 결측 원인과 기업행위 등 시장 전체 검증 미완료 |
| Phase 3 보고서 | 오프라인 5분봉 참조 전략 | INTEGRATION_TEST_PASSED | 실제 과거 스냅샷 재생. 신호 가용 시각 증빙 부족으로 완료 거래 0건, 성과 판단 보류 |
| Phase 4 | 로드맵의 공통·엔진별 특징 생성 | IN_PROGRESS | 스윙 특징·전략 코드 일부 존재. 전체 독립 평가 기준은 미충족 |
| Phase 4 보고서 | 봉 가용성 관측과 forward 동결 | INTEGRATION_TEST_PASSED | 수신·정정, replay cutoff·동결 테스트. 가용성이 입증된 독립 실데이터 평가 구간 없음 |
| Phase 3 로컬 | 파생 3분봉 DB → 스냅샷 → 백테스트 | INTEGRATION_TEST_PASSED | 보존 브랜치의 모의 HTTP E2E와 5분봉 호환성 검증 |
| Phase 3 로컬 | 키움 인증·파생 3분봉 실데이터 | BLOCKED | 읽기 전용 OAuth에서 `kiwoom_3`. 네이티브 3분봉 지원 및 파생 결과 미확인 |
| Phase 2 확대 | 100종목 가격 커버리지 실측 | BLOCKED | 이번 환경에 승인된 데이터 경로와 전체 실측 결과가 제공되지 않음 |
| REC-01 | 기존 Cloud DB·스냅샷 접근 | BLOCKED | 기존 접근 실패 확인. 플랫폼 지원 또는 승인된 외부 백업 단서 확보 시 재조사. 데이터 유실 UNKNOWN |
| 독립 연구 | Holdout·walk-forward 실성과 | BLOCKED | 충분한 관측·증빙 기간과 동결 기준 필요 |
| 포트폴리오 | TOP-N 공용 자본·현금·위험 검증 | NOT_STARTED | 기존 `Portfolio` 체결·현금 구현과 별도로 통합 평가 계약 필요 |
| 통합 | Meta Muse·GPT Dot 작업본 검토·통합 | BLOCKED | VM 현황 보고 접수. 담당별 소스 diff·재현 증빙과 통합 승인 대기 |

DATA-01·02·03의 **코드 리뷰·합성 검증 준비**는 Meta Muse가 [#4](https://github.com/Stockrec85/krx-alpha-engine/issues/4)에서 진행할 수 있다. 운영 인증·실데이터·비공개 DB 검증은 Codex의 승인 환경에서 개별 상태로 추적한다. GPT Dot의 **RES-01**은 기존 **RESEARCH-01**의 수정 제출이며, 공식 검증 요구사항은 [#3](https://github.com/Stockrec85/krx-alpha-engine/issues/3)에 기록한다. 신규 구현은 develop 기준 SHA 확정 및 개별 Issue 승인 후 시작한다.

[테스트 보고](TEST_REPORT.md) · [업무 배분](WORK_ALLOCATION.md)
