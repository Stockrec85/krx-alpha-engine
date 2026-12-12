# 세 개발 환경의 통합 업무 배분

| ID | Phase | 모듈·작업 | 담당 | 선행 | 우선 | 상태 | 완료 기준·검증 | Issue | 브랜치 |
|---|---|---|---|---|---|---|---|---|---|
| GOV-01 | 0 | 형상관리·문서·CI | Codex | 기존 Codex 보존 | P0 | INTEGRATION_TEST_PASSED | 로컬 검증 완료. PR의 원격 CI와 리뷰 확인 필요 | [#1](https://github.com/Stockrec85/krx-alpha-engine/issues/1) | `feature/engine-project-governance` |
| GOV-02 | 0 | 기존 VM 작업 확보·충돌 매핑 | Codex | 두 VM 제출 | P0 | BLOCKED | base/HEAD와 변경 파일 대조, PR 분할 결정 | 미등록 | 예정 `feature/engine-integration-audit` |
| GOV-03 | 0 | 보호 브랜치 강제 | 저장소 관리자 | CI check 노출, 관리 권한 | P0 | BLOCKED | main·develop에 PR 승인·CI 필수 설정 확인 | [#1](https://github.com/Stockrec85/krx-alpha-engine/issues/1) | GitHub 설정 |
| DATA-01 | 1 | 키움 OAuth와 읽기 전용 표본 | Meta Muse | 기존 secret 연결 | P0 | BLOCKED | 완결 거래일에 인증·1분봉 성공, 비밀 미노출 | 미등록 | 예정 `feature/data-kiwoom-auth` |
| DATA-02 | 2~3 | 파생 3분봉 실측·3/5분 소스 대조 | Meta Muse | DATA-01, 로컬 작업 리뷰 | P0 | BLOCKED | 1종목부터 4종목, OHLCV·누락·영수증·ID 대조 | 미등록 | 예정 `feature/data-3m-validation` |
| DATA-03 | 2~3 | 100종목 가격 커버리지와 2027 일정 | Meta Muse | 공식 명부·캘린더·시세 접근 | P1 | BLOCKED | 시장별 50종목, 거래일·결측 사유와 공식 출처 증빙 | 미등록 | 예정 `feature/data-cohort-coverage` |
| DATA-04 | 3~4 | 3분봉 실제 available_at 증빙 | Meta Muse | DATA-02, 계약 공동 리뷰 | P1 | BLOCKED | 정상·지연·정정 영수증으로 cutoff 재생 검증 | 미등록 | 예정 `feature/data-3m-observation` |
| RESEARCH-01 | 4~9 | 가설·팩터·국면·엘리어트 정량화 프로토콜 | GPT Dot | 합성 fixture와 전략 계약 | P1 | NOT_STARTED | 사전 등록, 가변성·대조군·표본 검증 | 미등록 | 예정 `feature/research-protocol` |
| RESEARCH-02 | 10 | 독립 holdout·walk-forward | GPT Dot | RESEARCH-01, DATA-04, 동결 데이터 | P1 | BLOCKED | 불변 기간·계약·거래 수·비용·과최적화 보고 | 미등록 | 예정 `feature/research-walk-forward` |
| ENGINE-01 | 10 | 3분봉 통합과 엔진 경계 확인 | Codex | GOV-02, 생산자 계약 | P0 | BLOCKED | 5분 호환·재현, 다중 스냅샷·미해결 방어 | 미등록 | 예정 `feature/engine-3m-integration` |
| ENGINE-02 | 10~11 | TOP-N·공유 자본·현금·리스크 | Codex | 랭킹·데이터 계약 합의 | P2 | NOT_STARTED | 자본 보존·동시 보유·비용·turnover와 자산곡선 검증 | 미등록 | 예정 `feature/engine-portfolio` |

병렬 작업은 데이터 인증·일정 조사, 연구 프로토콜·합성 표본 검증, 계약 및 엔진 CI 검토다. 실데이터 결론은 인증 → 소규모 시세 → 집계와 provenance → 가용성 관측 → 데이터 동결 → 독립 성과 순서로 진행한다. 표의 미등록 Issue와 예정 브랜치는 업무 계획이며 신규 기능 착수 시 승인·생성한다.

## Meta Muse VM에 전달할 작업 지시서

1. 기존 로컬 변경을 보존하고 [제출 양식](HANDOFF.md)으로 base SHA·HEAD SHA·작업 브랜치 또는 코드 패치를 제출한다. 데이터 접근 방식과 공개 가능한 검증 근거를 함께 기록한다.
2. 승인된 DATA-01 범위에서 키움 읽기 전용 인증을 점검하고, 성공하면 완료된 하루의 1종목으로 실제 1분봉·파생 3분봉 재현을 준비한다. 오류 코드는 값이 가려진 상태로 남긴다.
3. DATA-02~04는 5분봉 혼동 방지, 세션 예외, KRX 양 시장 roster와 수신 영수증을 중심으로 검증한다. 소스·파일 해시 및 차단 사유를 문서화한다.

## GPT Dot VM에 전달할 작업 지시서

1. 기존 연구 코드와 미커밋 변경을 [제출 양식](HANDOFF.md)으로 제출한다. 전략 버전, 참조 결과, 데이터셋 ID, 입력 cutoff와 holdout 명세를 포함한다.
2. 승인된 RESEARCH-01에서 독립 평가 계획을 사전 등록한다. 후보·대조군, 시장 국면, 엘리어트 파동의 정량화 기준, 평가 기간·거래비용·다중비교 통제·표본 기준을 먼저 고정한다.
3. 실데이터가 준비될 때까지 합성 자료로 계약을 검증한다. DATA-04와 동결 입력이 확보된 뒤 RESEARCH-02의 워크포워드·과최적화·독립 성과를 보고한다.

이 문서는 두 환경에 전달할 지시서다. 해당 환경의 접근 권한과 제출 작업본 상태는 [현황](PROJECT_STATUS.md)에 기록한다.
