# 통합 업무 배분

이 문서는 팀 간 업무 경계를 요약한다. 개별 요구사항, 수용 기준, 증빙과 차단 상태는 [Quality Gate Register](QUALITY_GATE_REGISTER.md)에서 관리한다. G0는 통과했다. G1-A~C 이후 PM이 범위를 승인하면 G2·G5 오프라인 코드 및 합성 검증을 진행할 수 있다. G1-E 공식 Archive 통합은 별도 PR이다. [G1 단계](QUALITY_GATE_REGISTER.md#g1-세부-단계-및-선행-조건) · [기존 업무 ID 대응](QUALITY_GATE_REGISTER.md#기존-업무-id-대응)

Codex는 핵심 개발·통합, Muse는 데이터 엔지니어링, Wilson은 퀀트 연구를 담당한다. Claude는 독립 기술 QA, GPT PM은 범위·검증 판단, Duet은 읽기 전용 운영 감시, Project Owner는 공식 승인과 운영 전환 결정을 맡는다.

| ID | Phase | 작업 | 담당 | 선행 | 우선 | 코드·합성 상태 | 실데이터·운영 검증 | 완료 기준 | Issue·브랜치 |
|---|---|---|---|---|---|---|---|---|---|
| GOV-01 | 0 | 형상관리·문서·CI | Codex | 기존 Codex 보존 | P0 | G0 PASS | 단계 범위 외 | PR #2 병합과 develop CI 129건 확인 | [#1], [PR #2] · `feature/engine-project-governance` |
| GOV-02 | 0 | 기존 VM 작업 확보·충돌 매핑 | Codex | 두 VM의 코드·증빙 제출 | P0 | BLOCKED | 해당 없음 | base/HEAD와 변경 파일 대조, PR 분할 결정 | 미등록 · 예정 `feature/engine-integration-audit` |
| GOV-03 | 0 | 보호 브랜치 강제 | 저장소 관리자 | 관리 권한 | P0 | 해당 없음 | G0 PASS | Ruleset 29395042에서 양쪽 보호·승인·필수 CI 설정 확인 | [#1] · [GitHub 설정](GIT_WORKFLOW.md) |
| GOV-QA-07 | 0 | 데이터·전략 계약 호환 검증 | Codex 및 생산자·소비자 | 범위 승인 | P1 | 후속 등록 | 해당 없음 | 자료형·NULL·시간대·의미와 소비자 호환 검증 | [#5] · 미정 |
| DATA-01 | 1 | 인증 adapter·오류 처리 | Meta Muse 코드·합성 / Codex 실측 | [#4]에서 기존 코드 대비 검토 | P0 | 리뷰·합성 준비 가능 | KIS·KRX 읽기 전용 표본 성공. 키움 OAuth `kiwoom_3` 및 DART 설정 미주입으로 해당 검증 BLOCKED | 비밀 없이 설정 예시·오류 테스트 제출. 실제 선행 권한 확인 후 공급처별 검증 | [#4] · 예정 `feature/data-kiwoom-auth` |
| DATA-02 | 2~3 | 파생 3분봉·3/5분 소스 계약 | Meta Muse 코드·합성 / Codex 실측 | archive E2E 비교, 실측은 AUTH-01 | P0 | 리뷰·합성 준비 가능 | 신규 3분봉 실측 BLOCKED | 합성으로 source·영수증·특별 세션 회귀 확인. 실측은 1종목부터 확대 | [#4] · 예정 `feature/data-3m-validation` |
| DATA-03 | 2~3 | 100종목 커버리지·캘린더·감사 | Meta Muse 코드·합성 / Codex 실측 | 기존 감사·checkpoint 검토, 실측은 REC-01 | P1 | 리뷰·합성 준비 가능 | 기존 데이터 접근 BLOCKED, 유실 UNKNOWN | 누락·실패 원인을 합성으로 구분하고 실제 명부·거래일·커버리지 근거 제출 | [#4] · 예정 `feature/data-cohort-coverage` |
| DATA-04 | 3~4 | 3분봉 가용 시각 증빙 | Meta Muse 코드·합성 / Codex 실측 | DATA-02, 계약 공동 리뷰 | P1 | 계약 검토 대기 | BLOCKED | 정상·지연·정정 영수증으로 cutoff 재생 검증 | 미등록 · 예정 `feature/data-3m-observation` |
| REC-01 | 2~4 | 이전 Cloud 데이터·영수증 접근 | Codex / Owner | 이전 환경 또는 볼륨의 읽기 전용 접근 | P0 | 운영 PR과 별도 | 접근 BLOCKED, 유실 UNKNOWN | 기존 DB·manifest·파일 해시와 관측 증거 확인 | [#6] · 플랫폼 지원/외부 백업 증빙 대기 |
| AUTH-01 | 1 | 키움 OAuth 원인 확인 | Codex / Owner | Owner의 앱 환경·발신 IP 설정 확인 | P0 | 운영 PR과 별도 | BLOCKED | 설정 확인 후 승인된 환경에서 제한된 읽기 전용 재검증 | [#4], [#7] |
| RES-01 (RESEARCH-01) | 4~9 | 탐색 연구 수정 제출·재현성 | GPT Dot | 연구 소스·합성 fixture·전략 계약 | P1 | 수정 제출 범위에서 진행 | 독립 실성과 검증 대기 | 원본 보존, 후보·대조군·사전 등록·편향 통제 명세 | [#3]의 검증 요구사항 · 기능 Issue 미등록 |
| RES-02 (RESEARCH-02) | 10 | 독립 holdout·walk-forward | GPT Dot | RES-01, DATA-04, 동결 데이터 | P1 | 사전 등록 보완 | BLOCKED | 불변 데이터·비용·표본과 과최적화 검증 | [#3]의 검증 요구사항 · 기능 Issue 미등록 |
| ENGINE-01 | 10 | 3분봉 엔진 통합과 경계 확인 | Codex | GOV-02, 생산자 계약, develop SHA와 별도 승인 | P0 | BLOCKED | 실데이터 BLOCKED | 5분 호환·재현과 청산 방어 | 기능 Issue 미등록 · 예정 `feature/engine-3m-integration` |
| ENGINE-02 | 10~11 | TOP-N·공유 자본·현금·리스크 | Codex | 랭킹·데이터 계약 합의와 별도 승인 | P2 | NOT_STARTED | 해당 없음 | 자본 보존·동시 보유·비용·turnover와 자산곡선 검증 | [#3]의 검증 요구사항 · 기능 Issue 미등록 |

Meta Muse의 코드는 합성 자료로 리뷰하고, 실제 인증·수집·비공개 DB 검증은 승인된 Codex Cloud에서 수행한다. REC-01과 AUTH-01의 차단은 운영 PR 보완과 합성 검증을 지연시키지 않는다. 공식 기능 구현은 확정된 develop SHA와 개별 Issue 승인 이후 시작한다.

## Meta Muse VM에 전달할 작업 지시서

1. 기존 로컬 변경을 보존하고 [제출 양식](HANDOFF.md)으로 base SHA·HEAD SHA·브랜치와 코드 전용 패치를 제출한다.
2. [#4]에 따라 DATA-01의 설정 예시·오류 분류, DATA-02의 3/5분봉 경계와 특별 세션, DATA-03의 명부·감사·checkpoint를 읽기 전용으로 리뷰하고 합성 검증을 준비한다. 보존본의 기존 회귀와 겹치는 구현은 재사용한다.
3. Codex가 합성 결과를 통합한 뒤 승인된 환경에서만 실제 인증·수집·증빙을 검증한다. 민감정보가 제거된 결과를 Muse와 PM에 공유한다.

## GPT Dot VM에 전달할 작업 지시서

1. **RES-01은 기존 RESEARCH-01의 현재 제출 ID다.** 원본을 보존하고 탐색 연구의 범위, 재현 명령·지문·입력 기준과 수정 증빙을 [제출 양식](HANDOFF.md)으로 제출한다.
2. RES-02는 사전 등록 보완 범위에서 진행한다. 독립 성과 검증은 DATA-04와 승인된 동결 입력을 확보한 뒤 시작한다. Codex에서 대신 실행한 결과는 독립 재현 완료와 구분한다.

[#1]: https://github.com/Stockrec85/krx-alpha-engine/issues/1
[PR #2]: https://github.com/Stockrec85/krx-alpha-engine/pull/2
[#3]: https://github.com/Stockrec85/krx-alpha-engine/issues/3
[#4]: https://github.com/Stockrec85/krx-alpha-engine/issues/4
[#5]: https://github.com/Stockrec85/krx-alpha-engine/issues/5

[#6]: https://github.com/Stockrec85/krx-alpha-engine/issues/6
[#7]: https://github.com/Stockrec85/krx-alpha-engine/issues/7
