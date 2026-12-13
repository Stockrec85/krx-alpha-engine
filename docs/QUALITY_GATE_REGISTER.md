# Quality Gate Register

기준일 2026-12-13 KST. PM은 Review 07 병합 결과를 검토한 뒤 G0을 최종 승인했다. Review 08은 해당 승인과 기준을 공식 문서에 반영한다. 공식 `main`은 `5864b18c37145d640016b62bbb08351a43ab25a1`, 공식 개발·통합 기준 `develop`은 `360fb3955769867306b4ca7f20ac046887bc585b`, 별도 Feature Archive는 `bff886dc829319bdb9cc4cc74736e84635c8d7c3`이다. 양쪽 공식 브랜치는 활성 Ruleset 29395042로 보호된다. [PR #2](https://github.com/Stockrec85/krx-alpha-engine/pull/2) · [병합 후 CI](https://github.com/Stockrec85/krx-alpha-engine/actions/runs/49070318557)

| Gate | 개발·검증 판정 | 실제 운영·성과 승인 | 다음 통과 조건 |
|---|---|---|---|
| G0 개발 거버넌스·CI | PASS | 승인 범위 외 | 병합 관계·보호·129건 CI 통과를 기준선으로 보존 |
| G1 보안 강화·기존 코드 통합 | CONDITIONAL PASS | BLOCKED · 후속 통합 미승인 | 보안 통제 G1-A~C와 Archive 준비·통합 G1-D~E의 조건을 각각 검증 |
| G2 데이터 엔지니어링 | CONDITIONAL PASS | BLOCKED | 공식 거래 세션, 원천 1분봉, 커버리지·라벨 계약을 확인 |
| G3 Windows 운영 환경·영속성 | CONDITIONAL PASS | BLOCKED | 승인 버전 설치, 독립 백업 및 무인 운영 시험 |
| G4 API 인증·단계별 재구축 | BLOCKED | BLOCKED | G3 저장·복원, 공급처 인증, Owner의 수집 범위 승인 |
| G5 백테스트·포트폴리오 | CONDITIONAL PASS | BLOCKED | 가용성·체결·비용·공용 자본 계약과 전용 회귀 |
| G6 전략 연구·독립 성과 검증 | BLOCKED | BLOCKED | RES-01 원본·동결 입력·사전 등록 및 독립 재현 |
| G7 Forward Test·모의투자 | CONDITIONAL PASS · 기존 관측·동결 테스트 범위 | BLOCKED | 동시점 영수증, 결정 동결, 운영 실행과 모의투자 범위 승인 |
| G8 실전 운영 승인 | BLOCKED | BLOCKED | 선행 운영·성과·Forward Gate 충족 및 Owner의 별도 서면 승인 |
| 공통 · Claude QA / Duet 감시 | CONDITIONAL PASS | BLOCKED · 전체 재현 및 정기 감시 적격성 | Duet의 제한된 읽기 전용 감시 도입과 전체 운영 감시 적격성을 구분. 잠금 환경과 정기 실행 증빙 필요 |

G1~G8과 공통 항목은 기존 증빙을 바탕으로 등록한 현재 판단이다. 공식 Gate 종료와 운영 승인은 PM과 Owner가 해당 범위별로 기록한다.

## 관리 원칙

- **PASS**는 해당 행의 수용 기준 및 증빙 확보, **CONDITIONAL PASS**는 실증 범위가 제한된 통과, **REWORK**는 수정·재검증 필요, **BLOCKED**는 필수 선행 조건 미충족, **UNKNOWN**은 증빙 부족, **MISSING**은 요구 기능 미구현이다. Gate 판정과 개별 행의 코드·합성 증거, 독립 QA, 실측, 운영 승인을 따로 기록한다.
- 행의 심각도는 Claude 원문에 명시된 값 또는 설계 위험 등급이다. PM 우선순위는 기존 승인값만 싣는다. `—`는 미지정 또는 해당 없음이다. 표의 차단은 특정 다음 작업에만 적용한다. 동일 결함의 별칭 행에는 원본 행의 PM 운영 우선순위를 적용한다. 아래 교차 참조는 기존 업무와 검증 항목을 연결한다. 등록 행 집계와 고유 코드 결함 수를 구분한다.
- PASS 전환 시 PR/Commit SHA, 실행 환경, 테스트 로그·Run ID, 해당하는 경우 Dataset ID·해시·관측 및 복원 영수증을 확보한다. 독립 검증 주체와 검증 범위를 명시한다. 실측 증거의 공개본은 민감 원문을 제외한 요약과 지문을 사용한다.
- Risk acceptance는 별도 승인 사건으로 관리한다. PM 검토자, Owner 승인자, 날짜, 적용 Gate·SHA·범위, 만료 또는 재검토 조건을 적고 결함 상태와 수용을 함께 보존한다. 이번 등록은 개별 잔여 위험 수용을 새로 부여하지 않는다.
- Stockrec85와 playage85는 동일 Owner가 관리한다. 공식 절차는 Codex 개발·자체 테스트 → Claude 독립 기술 QA → GPT PM 검토 → 필수 GitHub Actions → Owner 공식 GitHub 승인 → Owner 최종 병합 승인이다. Owner GitHub 승인은 Owner 결정으로 기록한다. [브랜치 보호 및 승인 절차](GIT_WORKFLOW.md)

## 출처와 증빙 등급

- **P02**는 PM Review 02 및 Codex 응답의 공식 엔진 추적표와 윌슨 탐색 연구 검토다. 공식 엔진 기준 `5864b18`, Archive 관련 근거 `bff886d`. Wilson 원본 제출물의 SHA는 미확인이다.
- **P03–P04**는 PM Review 03·04 및 REC-01 후속 지시다. PR 기준 `ea7a5a5 → 3af8ce6`, Archive `bff886d`. 현재 운영 환경과 구분되는 역사적 기록이다.
- **P05–P06**은 PM Review 05·06과 결과 보고서다. PR `3af8ce6 → be4da4a`, Archive `bff886d`. 코드 및 합성 검증의 SHA 범위다.
- **P07–P08**은 Review 07 결과 검토의 G0 최종 승인과 Review 08의 공식 문서 반영을 뜻한다. **P08-A01**은 PM 운영 우선순위와 G1 단계·업무 ID 연결의 근거다. PR `be4da4a`, 병합 `360fb39`. 브랜치·Ruleset·CI는 GitHub 직접 확인 대상이다.
- **C01 요약**은 Claude Review 02·03에 전재된 QA01 항목이다. Review 01 원본 및 정확한 SHA 범위는 미확보다. **C02**는 Claude Review 02의 정적·합성 검토이며 `ea7a5a5` 및 `bff886d`가 대상이다. **C03**는 이전에 접수·검증한 Claude Review 03 및 재현 자료다. `be4da4a`, `bff886d`와 기준 `5864b18` 대조가 있다. 목록 대조·부분 실행·정적 검증과 Codex CI 증빙을 구분한다.
- **WIN**은 Owner의 Windows 합성 검증 영수증 요약이다. 운영 Git SHA 기반 설치는 미검증이다. **OPS**는 REC-01 합성 드릴 및 PM 운영 백로그, **MUSE**는 Muse 현황 제출 및 PM의 ENV-DATA-01 판정, **WILSON**은 초기 현황 및 PM이 인용한 RES-01 결과, **DUET**은 PM Review 05의 운영 감시 도입 보고다. 각 별도 환경의 실행 SHA가 확보되지 않은 경우 공란을 추정하지 않고 UNKNOWN으로 둔다.
- 이 문서에는 비공개 원본을 포함하지 않는다. 출처 집합이 필요한 경우 각 행의 제출물과 접근 조건을 확인한다. [PM 관리 #1][i1] · [엔진 #3][i3] · [데이터 #4][i4] · [계약 #5][i5] · [운영 #6][i6] · [재구축 #7][i7]

## 거버넌스·보안 및 보존

| 관리 ID · 대상 Gate | 발견 출처 · 기준 SHA | Claude / PM | 담당 / 독립 검증 | Issue | 결함 또는 요구사항 | 선행 조건 | 수용 기준 / 필수 회귀 | 확보 증빙 | 상태 | 다음 작업 차단 / 잔여 위험·Owner 승인 |
|---|---|---|---|---|---|---|---|---|---|---|
| **GOV-QA-01** · G0 | P04·P07 / 3af8ce6→360fb39 | —/— | Codex / PM | [#1][i1] | 역할과 범위 정합성 | 조직 승인 | 문서와 역할 경계 대조<br>회귀·확인: Muse 코드·Codex 실측·Wilson 연구 역할 유지 확인 | PR #2 반영 및 PM 승인 | PASS | 없음<br>역할 변경 시 PM 검토 |
| **GOV-QA-02** · G0 | P04·P07 / 3af8ce6→360fb39 | —/— | Codex / PM | [#1][i1] · [#4][i4] | DATA 코드와 실측 상태 분리 | GOV-QA-01 | 세 작업에 코드·실측 별도 상태<br>회귀·확인: 상태표 필드 대조 | PR #2 문서·검토 | PASS | 없음<br>운영 권한 별도 |
| **GOV-QA-03** · G0 | P04·P07 / 3af8ce6→360fb39 | —/— | Codex / PM | [#1][i1] · [#4][i4] · [#6][i6] | API 표본과 기존 데이터 복구 상태를 구분 | 표본 영수증 요약 | KIS·KRX 표본, 키움·DART, REC-01 각각 표시<br>회귀·확인: 문서·운영 상태 대조 | P02 표본과 PR #2 문서 | PASS | 없음<br>API 운영은 G4 |
| **GOV-QA-04** · G0 | P04·P07 / 3af8ce6→360fb39 | —/— | Codex / PM | [#1][i1] · [#3][i3] · [#4][i4] | Issue 및 연구 작업 관계 | 공식 작업 ID | RES-01과 RESEARCH-01 연결 및 Issue 대조<br>회귀·확인: 문서 링크 점검 | PR #2 및 Issue 확인 | PASS | 없음<br>연구 실성과 별도 |
| **GOV-QA-05** · G0 | P04–P07 / be4da4a | —/— | Codex / Claude | [#1][i1] | 경로·예시 환경값·이력 비밀 검사 | QA02-001/002 | 허용 범위만 통과하고 삭제된 중간 커밋 검출<br>회귀·확인: test_public_paths.py, 중간 비밀 탐지 | PR 및 develop CI 129건 | PASS | 없음<br>허용 내용 잔여는 QA03-A03 |
| **GOV-QA-06** · G0 | P07–P08 / 360fb39 | —/— | Owner / PM | [#1][i1] | 보호 브랜치 강제 | Owner 관리자 권한 | 양쪽 Active, PR·승인 1·CI·최신 기준·승인 무효화<br>회귀·확인: 규칙·필수 검사 API 대조 | Ruleset 29395042 및 PM 확인 | PASS | 없음<br>Owner 규칙 유지 |
| **GOV-QA-07** · G2/G5 | P04–P06 / be4da4a | —/P1 | Codex·Muse / Claude | [#5][i5] | 데이터·전략 의미 호환 | 생산자·소비자 계약 합의 | 자료형·NULL·시간대·의미별 호환<br>회귀·확인: 계약 매트릭스 및 소비자 회귀 | 기존 스키마 중심 3건, 의미 범위 미검증 | CONDITIONAL PASS | 의미 변경·운영 판정<br>공통 계약 승인 |
| **QA01-001** · G0 | C01 요약·P07 / 360fb39 | P1/— | Owner / PM | [#1][i1] | 브랜치 보호 이력 | GOV-QA-06 | 두 대상 보호와 필수 검사<br>회귀·확인: GitHub 규칙 조회 | GOV-QA-06 증빙과 동일 | PASS | 없음<br>별칭 |
| **QA01-002** · G1 | C01 요약·C02 / bff886d | P2 재평가/— | Codex / Claude | [#1][i1] | 기능 보존본 영속화 | Archive 보존 | 승인된 별도 위치 파일의 해시와 복원<br>회귀·확인: 독립 위치에서 패치 복원 | 코드 전용 ZIP과 Tree 검증, 장기 보존 확인 대기 | CONDITIONAL PASS | 영속 보존 선언<br>Owner 저장 위치 |
| **QA01-003** · G1 | C01 요약·C03 / be4da4a | P2/— | Codex / Claude | [#1][i1] | 공개 저장소 기준선 스캔 | QA02-001/002 | 기준선 검사와 미탐 범위 문서화<br>회귀·확인: 전체 참조 및 증분 점검 | PM05 접근 가능 23커밋 및 QA03-A03 잔여 | CONDITIONAL PASS | 공개 무결성 확대 주장<br>참조 밖 객체와 공급처 패턴 |
| **QA01-004** · 공통 | C01 요약·C03 / 5864b18·bff886d·be4da4a | P2/— | Codex / Claude | [#1][i1] | 테스트 수 차이 추적 | 소스별 고정 SHA | 수집 ID와 실행 결과를 범위별로 분리<br>회귀·확인: collect-only와 ID 차이 비교 | 독립 ID 대조 82/95/116/129/142, Codex 통과 | PASS | 없음<br>Claude 전체 실행은 별도 |
| **QA01-005** · G3 | C01 요약·C02 / 드릴 SHA 미확인 | P2/— | Codex·Owner / Claude | [#6][i6] | 영속성 운영 기준 | OPS-01 | 운영 검증 공백과 합성 증빙 분리<br>회귀·확인: 독립 복원과 운영 장애 시험 | 합성 드릴, QA02-006~008로 세분 | CONDITIONAL PASS | 운영 PASS<br>독립 백업 별도 |
| **QA01-006** · G1 | C01 요약·C02 / ea7a5a5 | P3/— | Codex / PM | [#1][i1] | PR의 요구사항 추적성 | GOV 절차 | Issue·증빙·잔여 항목을 PR에서 대조<br>회귀·확인: PR 본문과 체크리스트 비교 | P05 추적표 확보, 후속 PR 강제 여부 미검증 | CONDITIONAL PASS | 없음<br>표준화 후속 |
| **QA02-001** · G0 | C02→C03 / ea7a5a5→be4da4a | P2/P1 | Codex / Claude | [#1][i1] | 비공개 파일 경로 탐지 공백 | GOV-QA-05 | 18개 기존 이름 및 위장 객체 차단<br>회귀·확인: 파일 경로·바이너리·링크 회귀 | C03 18개 탐지 및 CI | PASS | 없음<br>내용 분류는 QA03-A03 |
| **QA02-002** · G0 | C02→C03 / ea7a5a5→be4da4a | P2/P1 | Codex / Claude | [#1][i1] | 새 브랜치 다중 커밋 검사 범위 | GOV-QA-05 | 공백·0·확인 불가 기준은 전체 접근 가능 이력 검사<br>회귀·확인: 중간 커밋 합성 마커·삭제 경로·얕은 clone | P05/CI 검증, Claude Gitleaks 실제 실행 미재현 | PASS | 없음<br>QA03-A02/A04 |
| **QA03-A01** · G1 | C03·P06 / be4da4a | P2/P1 | Codex·Owner / Claude | [#1][i1] | PR이 자기 검사기·워크플로를 약화 가능 | Owner 보호 및 기준 검사기 설계 | PR 변경과 독립된 신뢰 실행이 통제 파일을 검증<br>회귀·확인: 무해한 로컬 변경 방어 시나리오, 승인 조건 검증 | C03 합성 재현, 기존 보호 적용 확인 | REWORK | 보안 통제 강화 완료<br>Owner 통제 경로 승인 |
| **QA03-A02** · G1 | C03 / be4da4a | P3/P2 | Codex / Claude | [#1][i1] | 검사 도구 오류·이력 토폴로지 회귀 공백 | A01 설계 및 현 상태 표기 | 병합 부모 이력 및 스캐너 오류에서 실패 처리<br>회귀·확인: 도구 부재·오류 상태·merge ref | C03 재현 일부, 저장소 자동 회귀 공백 | REWORK | G1 방어 검증<br>기존 129건을 확대 해석하지 않음 |
| **QA03-A03** · G1 | C03·P06 / be4da4a | P3/P2 | Codex·PM / Claude | [#1][i1] | 허용 UTF-8 파일의 위장 데이터·크기 | 내용·출처 검토 프로토콜 | 합성 데이터 위장 및 크기 경계 결과와 오탐 기준 기록<br>회귀·확인: 합성 문서·경계 입력 및 리뷰 | SECURITY.md에 탐지 한계, 범용 탐지는 미입증 | REWORK | 공개 안전성 확대 판정<br>잔여 위험은 Owner 별도 수용 |
| **QA03-A04** · G1 | C03·P06 / be4da4a | P3/P3 | Codex / Claude | [#1][i1] | 전체 대체에서 diff 공백 검사 범위 표시 부정확 | 현행 증분 계약 | 출력·검증 범위를 맞추고 정상 증분 유지<br>회귀·확인: 0 SHA·정상 기준에서 출력과 종료 코드 | C03 및 Codex 정적 확인 | REWORK | 일반 PR 병합은 아님<br>전체 이력 비밀 검사와 구분 |
| **QA03-A05** · G1 | C03·P06 / be4da4a | P3/P2 | Codex / Claude | [#1][i1] | 정당한 인프라·소스 파일 허용 절차 | MISSING-A1 설계 | 승인된 정확 경로만 추가하고 비공개 파일 차단 유지<br>회귀·확인: CODEOWNERS 예시와 기본 차단 회귀 | C03 이름 검사, 정책 개선 대기 | REWORK | CODEOWNERS 도입<br>Owner 예외 승인 |
| **QA03-A06** · G1 | C03·P06 / f73db43→be4da4a | P3/P3 | Codex / Claude | [#1][i1] | 테스트 마커의 합성 출처와 생성 방식 | 로컬 합성 입력만 | 출처가 명백한 생성법에서도 같은 탐지·비출력<br>회귀·확인: Gitleaks 중간 커밋 테스트 | 합성 출처는 PM이 수용. P06 작성 근거·AST·1건 통과. 생성 방식 개선은 미완료 | CONDITIONAL PASS | 없음<br>외부 대조·인증 없이 관리 |
| **MISSING-A1** · G1 | C03 / be4da4a | —/P1 코드 소유자·검사기 통제, P2 공급처별 탐지 규칙 | Codex·Owner / Claude | [#1][i1] | CODEOWNERS와 공급처 전용 탐지 규칙 | A01·A05 및 합성 검증 설계 | 정확 경로 승인·오탐/누락 근거와 Owner 역할 검토<br>회귀·확인: 공급처별 양성·음성 합성 입력과 승인 경로 | 기본 Gitleaks만, 구성 미구현 | MISSING | G1 해당 통제 승인<br>동일 Owner 계정 간 인적 독립성 없음 |
| **QA02-009 d** · G1 | C02·C03 / ea7a5a5→be4da4a | P3/— | Codex·PM / Claude | [#1][i1] | 공개 감사 문서 운영 메타데이터 | 공개 범위 심사 | 공개 목적 없는 내부 경로 및 세부 상태 일반화<br>회귀·확인: diff·공개 경로·수동 내용 검토 | C03 정적 소견 | REWORK | 없음<br>PM/Owner 공개 범위 결정 |
| **QA02-009 e** · G1 | C02·C03 / be4da4a | P3/— | Codex / Claude | [#1][i1] | CI 도구·테스트 범위의 재현성 공백 | 고정 의존성과 기존 테스트 기준 | 하한·타입/린트·브라우저 정책을 절충 기록<br>회귀·확인: 테스트 목록·잠금 환경 비교 | 기존 CI 성공, 추가 도구 범위 미결정 | CONDITIONAL PASS | 없음<br>추가 도구 별도 승인 |
| **공개 내용 및 출처 검증** · G1 | P05–P06 / be4da4a | —/P2 · QA03-A03 참조 | PM·Codex / Claude | [#1][i1] | 경로 검사와 자료 출처 리뷰 연결 | A03 | 공개 파일 내용·권리·출처 확인 증빙<br>회귀·확인: 승인된 합성 및 공개 집계 샘플 리뷰 | SECURITY.md와 PM06 확인 조건 | CONDITIONAL PASS | 공개 예외 승인<br>Owner 위험 수용 별도 |
| **검사기 자체 변경 통제** · G1 | C03·P06 / be4da4a | P2/P1 | Codex·Owner / Claude | [#1][i1] | 보호 규칙을 검증 소스와 연결 | A01·MISSING-A1 | 판정 기준을 PR 작성본과 분리하고 위반 시 실패<br>회귀·확인: 신뢰 기준 보호·판정 우회 방어 회귀 | 현재 규칙 적용, 신뢰 검사기 경로 미구현 | REWORK | G1 보안 강화<br>QA03-A01의 별칭. 우선순위·종결 판단은 원본 행을 따른다. |
| **Feature Archive 보존** · G1 | P02·P07 / bff886d | —/— | Codex / Claude | [#1][i1] | 기능 작업 원본과 패치 보존 | 보존 원본 및 검증용 패치 | Tree와 SHA-256으로 원본과 복원 일치<br>회귀·확인: 독립 작업본에 패치 적용 후 Tree 대조 | Tree 707bdb7, 패치 SHA-256 P07, C03 교차 대조 | PASS | 없음<br>PASS는 코드·패치 정합성 범위다. 장기 독립 보존은 QA01-002의 별도 조건 |
| **Feature Archive 통합 검증** · G1/G2/G5 | P05·C03 / bff886d+be4da4a | —/— | Codex·Muse / Claude | [#1][i1] · [#3][i3] · [#4][i4] | 보존 기능을 승인된 기준에 통합 | 공식 통합 G1-E는 G1-D 및 관련 데이터·체결·계약 조건 충족 또는 범위를 명시한 위험 수용·PM/Owner 승인 | 5분 호환, 3분 E2E, 명부·가용시각 회귀와 통합 SHA<br>회귀·확인: 합성 3분 E2E 및 전체 회귀 | 격리 조합 142건, 공식 통합 미수행 | BLOCKED | 기능 통합 PR<br>실데이터 승인 별도 |

## 데이터·백테스트와 Forward

| 관리 ID · 대상 Gate | 발견 출처 · 기준 SHA | Claude / PM | 담당 / 독립 검증 | Issue | 결함 또는 요구사항 | 선행 조건 | 수용 기준 / 필수 회귀 | 확보 증빙 | 상태 | 다음 작업 차단 / 잔여 위험·Owner 승인 |
|---|---|---|---|---|---|---|---|---|---|---|
| **QA02-003** · G2 | C02·C03 / bff886d | P2/P1 | Muse / Claude | [#4][i4] · [#5][i5] | 표준 세션과 날짜별 공식 근거 혼용 | 공식 KRX 근거 수집 | 근거·적용일·특별장 구분, 미확인 차단<br>회귀·확인: 일반·특별·미확인일 가용성 회귀 | Archive 정적 확인, 개별 공식 증빙 부족 | REWORK | Archive 통합·실측<br>Owner 위험 수용 시 범위 기록 |
| **QA02-004** · G2 | C02·C03 / bff886d | P2/P1 | Muse / Claude | [#4][i4] · [#7][i7] | 파생 전 원천 1분봉 보존 불명 | 소스·가격 단위 계약 | 1분 원천의 지문·기간·checkpoint와 3/5분 소스 분리<br>회귀·확인: 원천 저장→재집계·중복 재시작 | Archive는 1분 입력 후 파생 반환, 별도 원천 보존 미확인 | REWORK | 재구축 확대<br>Private 저장 승인 |
| **QA02-005** · G2 | C02·C03 / bff886d | P2/P1 | Muse / Claude | [#4][i4] · [#5][i5] · [#7][i7] | 분봉 존재 기반 완전성 | QA02-003/004 | 예상·유효·누락·중복·무거래를 세션별 구분<br>회귀·확인: 결측·특별일·불완전 집계 | 합성 및 과거 간격 보고, 완전성 계약 공백 | REWORK | 스냅샷·실데이터 확대<br>품질 한계 기록 |
| **QA03-B01** · G5 | C03·P06 / 5864b18·bff886d | P2/P1 | Codex / Claude | [#3][i3] · [#5][i5] · [#7][i7] | 가용성 미확인 시가가 체결 프록시로 사용 | DR-3 및 데이터 계약 | 허용 여부·출처·사용 집계와 성과 차단 결정<br>회귀·확인: 가용·미확인·정정 입력 혼합 | Codex 합성 재현, 캐시 전부 미확인 시 거래 0건 | REWORK | 공식 체결·성과<br>소급 생성 금지 |
| **QA03-B02** · G2 | C03·P06 / 5864b18·bff886d | P2/P1 | Muse·Codex / Claude | [#4][i4] · [#5][i5] | 키움 봉 시작·종료 라벨 규약 | DR-1 및 Owner 승인 표본 | 오표기 차단, 복수 종목·시장·특별일 근거<br>회귀·확인: 종료 라벨·특별 세션·1→5분 교차 대조 | 문서의 한 종목·하루 표본, 합성 오표기 재현 | REWORK | 신규 종목·특별일 실측<br>승인 전 실제 호출 보류 |
| **QA03-B03** · G5 | C03 / bff886d | P3/P2 | Codex·Wilson / Claude | [#3][i3] · [#5][i5] | 3/5분 식별과 전략 의미 | 봉 단위 계약 | 간격·파라미터가 실행 식별자에 반영<br>회귀·확인: 3/5분 분 기준 경계 및 지문 차이 | C03 의미 확인, 동일 식별자 잔여 | REWORK | 전략 간 직접 비교<br>전략 변경은 별도 승인 |
| **QA03-B04** · G5 | C03·P06 / bff886d | P3/P1 | Codex / Claude | [#3][i3] · [#5][i5] | 미실행 성과가 0%처럼 표시 | 성과 출력 계약 | not_run과 0% 성과 구별 및 소비자 호환<br>회귀·확인: JSON·대시보드·구버전 입력 | C03 정적·실행 근거 | REWORK | 공식 성과 표시<br>별칭 없음 |
| **QA03-B05** · G5 | C03·P06 / 5864b18 | P3/P1 수용 기준 | Codex / Claude | [#3][i3] | 다종목 회귀 부족 | ENG-R12/13 | 동시 신호·현금 부족·공용 자본 보존<br>회귀·확인: 다종목 동일 시각 주문 | 저수준 경로 존재, 저장소 전용 회귀 공백 | REWORK | 포트폴리오 승인<br>랭킹 정책 PM 검토 |
| **QA03-B06** · G2/G5 | C03·P06 / bff886d | P3/P1 | Muse·Codex / Claude | [#3][i3] · [#4][i4] · [#5][i5] | 캐시 명부 cutoff 및 충돌 검사 | Historical Universe 계약 | 지연 정정·충돌·누락일·ISIN 처리 명시<br>회귀·확인: cutoff/명부 두 건/누락일 회귀 | C03 정적 확인, replay는 cutoff 적용 | REWORK | 과거 전략의 공식 평가<br>사후 입력 사용 제한 |
| **MISSING-B1** · G5 | C03 / 5864b18 | —/P1 | Codex·Wilson / Claude | [#3][i3] · [#5][i5] | 세금·호가 단위·최소 수수료 | 비용 정책·시장 규정 | 비용 전후 수익과 수수료·세금·슬리피지 구분<br>회귀·확인: 비용 경계·평탄 왕복·시장별 모델 | 기존 rate 기반 비용만 | MISSING | 비용 후 성과<br>Owner 실운영 승인 별도 |
| **MISSING-B2** · G5 | C03 / 5864b18 | —/P1 | Codex / Claude | [#3][i3] | 공용 자본 포트폴리오 경로 | ENG-R12/13·B05 | 현금·동시 보유·랭킹·비용·성과 집계<br>회귀·확인: 공용 자본 및 다중 신호 E2E | 개별 종목 드라이버, 저수준 모델 일부 | MISSING | 포트폴리오 성과<br>별도 구현 승인 |
| **MISSING-B3** · G7 | C03 / bff886d | —/P1 | Muse·Codex / Claude | [#3][i3] · [#4][i4] · [#5][i5] · [#7][i7] | 파생 3분봉 관측 replay | DATA-02·G2·실제 관측 증거 | 동시점 cutoff, 영수증, 소스·Dataset ID의 3분 경로<br>회귀·확인: 정상·지연·정정·동결 replay | 기존 5분 관측 경로, 3분 replay 미구현 | MISSING | 3분 Forward·성과<br>과거 증거 소급 금지 |
| **DR-1** · G2 | C02→C03 / 5864b18·bff886d | 높음/P1 | Muse / Claude | [#4][i4] · [#5][i5] | 응답 봉 라벨 위험 | QA03-B02 | 봉 레이블 검증과 근거 확보<br>회귀·확인: QA03-B02 참조 | 부분 공급처 표본 및 합성 | REWORK | 실측 확대<br>QA03-B02와 동일 |
| **DR-2** · G5 | C02→C03 / bff886d | 높음/P2 · QA03-B03 참조 | Codex / Claude | [#3][i3] · [#5][i5] | 3/5분 파라미터 의미 | QA03-B03 | 분·세션 의미 및 출력을 구분<br>회귀·확인: QA03-B03 참조 | C03 의미 확인 | CONDITIONAL PASS | 전략 비교<br>QA03-B03 잔여 유지 |
| **DR-3** · G5 | C02→C03 / 5864b18 | 높음/P1 | Codex / Claude | [#3][i3] · [#5][i5] · [#7][i7] | 가용성 없는 시가 사용 위험 | QA03-B01 | 프록시 출처 정책 고정<br>회귀·확인: QA03-B01 참조 | C03·Codex 합성 확인 | REWORK | 공식 성과<br>QA03-B01과 동일 |
| **ENG-R01** · G5 | P02·C03 / 5864b18·bff886d | —/— | Codex / Claude | [#3][i3] | 미래 정보 없이 순차 처리 | 동일 시점의 입력 계약 | 미래 삭제·수정에도 과거 결정 유지<br>회귀·확인: 가용 시간·미래 변경 속성 시험 | 기존 엔진 회귀 및 C03 1000 시드 합성 | CONDITIONAL PASS | 실측 성과<br>속성 시험 검출력 한계 |
| **ENG-R02** · G5 | P02 / 5864b18 | —/— | Codex / Claude | [#3][i3] | 다음 거래일 미체결 | ENG-R06 | 봉 없음·거래량 0·호가 제한을 구분<br>회귀·확인: 다음 개장 개별 거절 시험 | 기존 다음 거래일과 일부 거절 경로 구현 | CONDITIONAL PASS | 실제 체결 승인<br>호가 제한 모델 별도 |
| **ENG-R03** · G5 | P02 / 5864b18 | —/— | Codex·Muse / Claude | [#3][i3] · [#5][i5] | 거래정지·결측의 구분 | QA02-005 | 정지·무체결·공급처 결측 사유 분리<br>회귀·확인: 정지·결측·무거래 이력 | 0 거래량과 봉 없음만 프록시 처리 | CONDITIONAL PASS | 운영 체결 검증<br>공식 정지 증거 필요 |
| **ENG-R04** · G5 | P02·C03 / 5864b18·bff886d | —/— | Codex / Claude | [#3][i3] · [#5][i5] | 미해결 청산과 성과 억제 | 출력 계약 | 미해결 포지션 보존, 성과 차단 표시<br>회귀·확인: 0·29·30건, 예정 청산 결측 | Archive 지표 null 회귀, 공식 반영 대기 | CONDITIONAL PASS | 공식 완전 성과<br>Archive 반영 승인 |
| **ENG-R05** · G5 | P02–P03 / 5864b18 | —/— | Codex / Claude | [#3][i3] | 상하한가·상장폐지 체결 | 시장 규정·거래 사건 데이터 | 가격 제약 및 정리매매 정산 보수 모델<br>회귀·확인: 한도·정지·상폐 시나리오 | 명부 사건은 존재, 체결 모델 없음 | MISSING | 운영 체결<br>비용·체결 정책 승인 |
| **ENG-R06** · G2/G5 | P02·C03 / bff886d | —/P1 | Muse·Codex / Claude | [#3][i3] · [#4][i4] · [#5][i5] | 공식 거래일 적용 | QA02-003 | 일자별 근거와 미확인 차단<br>회귀·확인: 특별일·캘린더 범위 밖 | 코드 및 합성 회귀, C03 근거 개별성 지적 | CONDITIONAL PASS | 실제 거래 세션<br>공식 달력 확보 |
| **ENG-R07** · G2/G5 | P02·C03 / bff886d | —/P1 | Muse·Codex / Claude | [#3][i3] · [#4][i4] · [#5][i5] | Historical Universe와 ISIN | QA03-B06 | 날짜·cutoff·식별자 일관성<br>회귀·확인: ticker 변경·중복·정정 명부 | ID 변경 회귀와 Archive 중복 검사, 캐시 cutoff 미충족 | CONDITIONAL PASS | 실데이터 성과<br>정정 시 새 입력 지문 |
| **ENG-R08** · G5/G7 | P02 / 5864b18 | —/— | Codex / Claude | [#3][i3] · [#5][i5] | Point-in-time 입력 | 영수증·Dataset | cutoff 전 수신·정정만 사용<br>회귀·확인: 지연 명부·정정 봉 제외 | 관측 replay 회귀 통과, 전체 영수증 미확보 | CONDITIONAL PASS | 성과·Forward 승인<br>소급 금지 |
| **ENG-R09** · G5/G7 | P02·C03 / 5864b18 | —/P1 | Codex·Muse / Claude | [#3][i3] · [#5][i5] · [#7][i7] | available_at 검증 | QA03-B01·MISSING-B3 | 신호·체결 출처·실제 관측 시각 검증<br>회귀·확인: 가용성 미확인과 관측/정정 replay | 기존 신호 가용성 필터, 체결 프록시 공백 | CONDITIONAL PASS | 공식 성과<br>과거 관측값 추정 금지 |
| **ENG-R10** · G5 | P02–P03 / 5864b18 | —/P1 비용 모델 | Codex / Claude | [#3][i3] · [#5][i5] | 총수익률과 순수익률 출력 분리 | MISSING-B1 | 거래·전략 모두 비용 전후 수익 표시<br>회귀·확인: 평탄 왕복·비용 분리 | 연구 라벨 일부 존재, 공식 성과 쌍 없음 | MISSING | 비용 후 성과<br>계약 버전 검토 |
| **ENG-R11** · G5 | P02 / 5864b18 | —/P1 비용 모델 | Codex / Claude | [#3][i3] · [#5][i5] | 수수료·슬리피지 분리 | 실제 시장 비용 근거 | 별도 가정과 체결별 비용 보존<br>회귀·확인: 매수·매도 adverse slippage | 기존 분리 회귀, 실제 세금·유동성 검증 없음 | CONDITIONAL PASS | 운영 비용 평가<br>MISSING-B1 추가 |
| **ENG-R12** · G5 | P02–P03·C03 / 5864b18 | —/P1 | Codex / Claude | [#3][i3] | 공통 자본 포트폴리오 | MISSING-B2 | 현금 제약과 공용 리스크 포함<br>회귀·확인: TOP-N 자본 보존 | 저수준 캐시 구조만, 공식 드라이버 없음 | MISSING | 포트폴리오 성과<br>별도 설계 승인 |
| **ENG-R13** · G5 | P02–P03·C03 / 5864b18 | —/P1 수용 기준 | Codex / Claude | [#3][i3] | 동시 신호·자본 부족 정책 | QA03-B05 | 우선순위·거절·현금 보존 증명<br>회귀·확인: 동시 주문·부족 자본 회귀 | 저수준 ticker 정렬, 전용 회귀 부족 | CONDITIONAL PASS | 공유 자본 운영<br>랭킹·정책 승인 |
| **DATA-01** · G2/G4 | P02·P04·MUSE / 5864b18 | —/P0 | Muse·Codex / Claude | [#4][i4] · [#7][i7] | 인증 adapter 및 오류 분류 | 승인된 환경과 AUTH-01 | 성공·거절·일시 오류·비노출 구분<br>회귀·확인: 모의 HTTP·redaction, 승인 표본 | 모의 준비 가능, KIS·KRX 표본, 키움·DART 차단 | CONDITIONAL PASS | 키움·DART 실측<br>Secret 이동은 별도 승인 |
| **DATA-02** · G2 | P02·C03 / bff886d | —/P0 | Muse·Codex / Claude | [#4][i4] · [#5][i5] · [#7][i7] | 파생 3분봉·5분 호환 | QA02-003~005·B02 | 저장·소스 분리·동시점 품질 검증<br>회귀·확인: 모의 collector→DB→snapshot→backtest | Archive E2E 합성 통과, 실측 차단 | CONDITIONAL PASS | 실측 확대<br>Owner 인증·수집 승인 |
| **DATA-03** · G2 | P02·P04·MUSE / bff886d | —/P1 | Muse·Codex / Claude | [#4][i4] · [#7][i7] | 100종목 명부·가격·감사 | REC-01 또는 승인 신규 Dataset | 종목별 기간·분모·실패 분류와 manifest 검증<br>회귀·확인: 합성 누락·명부·checkpoint | 기존 확대 수치는 운영 증빙 미확보 | CONDITIONAL PASS | 100종목 실측<br>승인된 단계별 확대 |
| **Forward 동결과 모의투자** · G7 | P02·P05 / 5864b18·bff886d | —/— | Codex·Wilson / Claude | [#3][i3] · [#5][i5] · [#7][i7] | 검증된 관측으로 진입 전 결정 동결 | G2–G6, MISSING-B3 | input cutoff·frozen_at·fingerprint 불변, 별도 모의 영수증<br>회귀·확인: 사후 입력·결정 변경 차단 | 기존 관측·동결 회귀, 운영 모의 증빙 없음 | CONDITIONAL PASS | 모의투자 운영<br>Owner 모의 범위 승인 |
| **실전 운영 승인** · G8 | P08 / 360fb39 | —/— | Owner·Codex / PM·Claude | [#3][i3] · [#6][i6] · [#7][i7] | 실전 전 종합 품질·위험 승인 | 운영·성과·Forward Gate 승인 | Owner 서면 승인과 중단·복구 증빙<br>회귀·확인: 승인된 모의 장애·위험 한도 검증 | 실행 증빙 없음 | BLOCKED | 실전 운영<br>Owner 별도 승인 |

## Windows 운영·복구와 재구축

| 관리 ID · 대상 Gate | 발견 출처 · 기준 SHA | Claude / PM | 담당 / 독립 검증 | Issue | 결함 또는 요구사항 | 선행 조건 | 수용 기준 / 필수 회귀 | 확보 증빙 | 상태 | 다음 작업 차단 / 잔여 위험·Owner 승인 |
|---|---|---|---|---|---|---|---|---|---|---|
| **OPS-01** · G3 | P04–P07·WIN / 운영 SHA 미확인 | —/— | Codex·Owner / Claude | [#6][i6] | 영속성 및 장애 복구 | 운영 대상·증빙 계획 | OPS-QA-01~10 및 전환 승인 충족<br>회귀·확인: 운영 스키마·재부팅·예약 복원 스위트 | 로컬 합성·재부팅·로그인 예약만 통과 | CONDITIONAL PASS | 운영·대규모 수집<br>Owner 운영 환경 승인 |
| **OPS-QA-01** · G3 | OPS·P05 / 드릴 SHA 미확인 | —/— | Codex·Owner / Claude | [#6][i6] | 볼륨 식별·장애 영역 분리 | 승인 독립 위치 | 새 세션 원본 검증과 별도 영역 복원<br>회귀·확인: 별도 장치 복구·동일 볼륨 구별 | 같은 D:의 격리 복원 증빙만 | BLOCKED | 독립 복원·REC-02<br>Owner 저장 위치 |
| **OPS-QA-02** · G3 | OPS·C02 / 운영 SHA 미확인 | —/— | Codex·Muse / Claude | [#6][i6] | 운영 DB 단일 writer | 운영 프로세스 목록 | 수집·관측·스냅샷 간 쓰기 충돌 차단<br>회귀·확인: 경합 프로세스 동시 실행 | 합성 SQLite 2번째 writer 거절, 운영 DuckDB 미검증 | REWORK | 운영 수집<br>DR-4 |
| **OPS-QA-03** · G3 | OPS·WIN / 운영 SHA 미확인 | —/— | Codex·Owner / Claude | [#6][i6] | 강제 종료·재부팅 복구 | 격리 운영 스키마 | checkpoint 재생에서 중복·누락 0<br>회귀·확인: 강제 종료 전후·재부팅 | Windows 정상 재부팅 후 읽기만 확인 | CONDITIONAL PASS | 장애 복구 승인<br>운영 경로 승인 |
| **OPS-QA-04** · G3 | OPS·C02 / 드릴 SHA 미확인 | —/— | Codex / Claude | [#6][i6] | 백업 쓰기 내구성과 원자 확정 | 백업 경계·파일시스템 정의 | 확정 전후 강제 중단에서 완전한 백업만 노출<br>회귀·확인: 파일·manifest·디렉터리 flush 및 중단 시험 | 동일 이름 수준 원자성, 영속 flush 미확인 | REWORK | 운영 백업<br>QA02-006 |
| **OPS-QA-05** · G3 | OPS·C02 / 드릴 SHA 미확인 | —/— | Codex / Claude | [#6][i6] | 대용량 합성 부하 | 예상 규모·디스크·시간 예산 | 대표량의 시간·메모리·디스크 기준 통과<br>회귀·확인: 대량 적재·스냅샷·복원 | 합성 3행 결과만 | UNKNOWN | 확대 운영 승인<br>Owner 용량·예산 확정 |
| **OPS-QA-06** · G3 | OPS·C02 / 운영 SHA 미확인 | —/— | Codex·Muse / Claude | [#6][i6] | 실제 운영 스키마형 복원 | 버전 고정 스키마와 합성 자료 | 복원 후 manifest·인덱스·원장·행 불변식, snapshot verify 통과<br>회귀·확인: 운영 스키마 합성 및 검증 명령 | 기존 합성 소형 DB만 | REWORK | 운영 복원<br>실데이터 접근 승인 별도 |
| **OPS-QA-07** · G3 | OPS / 운영 SHA 미확인 | —/— | Codex·Owner / Claude | [#6][i6] | 백업 암호화·접근 제어 | 승인 저장 위치·계정 | 최소 권한과 허용/거절 및 복구 권한 확인<br>회귀·확인: 읽기·복원 allow/deny 및 암호화 | 운영 대상 증빙 없음 | UNKNOWN | 운영 백업 사용<br>Owner ACL·키 관리 승인 |
| **OPS-QA-08** · G3 | OPS·WIN / 운영 SHA 미확인 | —/— | Codex·Owner / Claude | [#6][i6] | 무인 예약·영수증·실패 알림 | 운영 계정·저장 경로 | 로그아웃·재부팅·누락·실패·알림에 영수증 생성<br>회귀·확인: 일회성 대비 무인 반복 실패 시나리오 | 로그인 일회성 성공, 무인과 경보 미확인 | CONDITIONAL PASS | 무인 운영<br>알림 채널 승인 |
| **OPS-QA-09** · G3 | OPS·C02 / 운영 SHA 미확인 | —/— | Codex / Claude | [#6][i6] | 코드·실행 환경 지문 연결 | 공식 배포 및 영수증 규격 | SHA·환경/볼륨·런타임 버전과 자료 지문 결합<br>회귀·확인: 합성 영수증 비교·변조 검증 | 합성 데이터 지문 있음, 환경 연결 부족 | REWORK | 운영 감사<br>식별정보는 민감값 제거 |
| **OPS-QA-10** · G3 | OPS·C02 / 운영 SHA 미확인 | —/— | Owner·Codex / Claude | [#6][i6] | 복구 시간·시점 관리 | 합의 RPO/RTO와 DR-10 | 복구 기준 이내 측정 및 영수증<br>회귀·확인: 중단 후 시간과 복구 데이터 지점 측정 | 목표 및 측정 미확정 | BLOCKED | 복구 승인<br>Owner 목표 승인 |
| **QA02-006** · G3 | C02·P05 / 드릴 SHA 미확인 | P2/P1 | Codex / Claude | [#6][i6] | 백업 쓰기 내구성 | OPS-QA-04 | OS별 영속 기록과 원자 확정 입증<br>회귀·확인: 중단 후 불완전 백업 거부 | Claude의 정적·합성 근거 | REWORK | 운영 백업<br>OPS-QA-04 별칭 |
| **QA02-007** · G3 | C02·P05 / 드릴 SHA 미확인 | P2/P1 | Codex·Owner / Claude | [#6][i6] | 독립성·환경 식별 증거 공백 | OPS-QA-01/09 | 독립 복원과 볼륨·실행 영수증<br>회귀·확인: 같은 장치 및 잘못된 환경 판별 | 동일 드라이브만 검증 | BLOCKED | 독립 백업<br>OPS-QA-01/09 참조 |
| **QA02-008** · G3 | C02·P05 / 드릴 SHA 미확인 | P3/P2~P3 | Codex / Claude | [#6][i6] | 중단 잔여물·저널·권한·진단 보완 | OPS-QA-02/03/04/06/07/09 | 부분 산출물 격리, 저널·접근·영수증·진단 확인<br>회귀·확인: 강제 종료·readonly·권한·변조 | Claude 복합 검토, 운영 미적용 | REWORK | 운영 적격성<br>운영 우선순위별 처리 |
| **DR-4** · G3 | C02→C03 / 운영 SHA 미확인 | 중간/— | Codex / Claude | [#6][i6] | 운영 DuckDB 동시성 | OPS-QA-02 | 모든 writer 상호 배타<br>회귀·확인: OPS-QA-02 참조 | SQLite 드릴만 완료 | REWORK | 운영 DB 사용<br>OPS-QA-02와 동일 |
| **DR-5** · G3 | C02→C03 / 운영 SHA 미확인 | 중간/— | Codex / Claude | [#6][i6] | 엔진 버전 간 복원 | OPS-QA-06/09 | 버전과 스키마 지문 표기·복구<br>회귀·확인: 다른 승인 환경 복원 | 운영 이식성 증빙 없음 | UNKNOWN | 교차 환경 복원<br>버전 정책 승인 |
| **DR-6** · G3 | C02→C03 / 운영 SHA 미확인 | 중간/— | Owner·Codex / Claude | [#6][i6] | RPO/RTO 기준 부재 | OPS-QA-10 | 손실 범위·복구 시간 공식 승인 및 측정<br>회귀·확인: 장애 복구 시간·시점 측정 | 기준 미정 | BLOCKED | 복구 승인<br>RPO/RTO 행 참조 |
| **DR-7** · G4/G6 | C02→C03 / 운영 SHA 미확인 | 중간/— | Codex·Wilson / Claude | [#5][i5] · [#7][i7] | 재수집 데이터의 신호 적격성 | REC-02·시점 계약 | 과거 관측값 미생성, 연구 목적별 입력 구분<br>회귀·확인: available_at 부재 입력 차단 | 재구축 계획과 공개 거래 0건 | BLOCKED | 신호 연구 활용<br>동시점 영수증만 증거 |
| **DR-8** · G3 | C02→C03 / 운영 SHA 미확인 | 중간/— | Codex / Claude | [#6][i6] | 실제 스냅샷 복원 검증 부재 | OPS-QA-06 | 복원 후 snapshot verify와 ID 일치<br>회귀·확인: 합성 운영 스냅샷 복원 | 합성 드릴만 | REWORK | 운영 복원<br>OPS-QA-06 참조 |
| **DR-9** · G3 | C02→C03 / 운영 SHA 미확인 | 중간/— | Codex·Owner / Claude | [#6][i6] · [#7][i7] | 대상 볼륨 오류의 차단 부재 | OPS-QA-01/09 | 대상 지문 불일치에서 수집 중단<br>회귀·확인: 볼륨 누락·오연결 | Windows 기준 경로 존재, 운영 지문 미확인 | REWORK | 수집 전환<br>Owner 영속 위치 |
| **DR-10** · G3 | C02→C03 / 운영 SHA 미확인 | 중간/— | Codex / Claude | [#6][i6] | 규모 대비 시험 부족 | OPS-QA-05/10 | 대표 규모와 복원 시간 측정<br>회귀·확인: 대용량 합성 리허설 | 3행 드릴만 | UNKNOWN | 100종목 확대<br>OPS-QA-05 참조 |
| **독립 백업** · G3 | WIN·OPS / 운영 SHA 미확인 | —/— | Owner·Codex / Claude | [#6][i6] | 별도 장애 영역 승인 및 복원 | OPS-QA-01/04/07 | 독립 위치 복원 후 SHA·manifest 일치<br>회귀·확인: 독립 복원과 권한 거절 | 외장 위치 미확보, 같은 D: 로컬 백업 확인 | BLOCKED | 운영 전환<br>Owner 위치 지정 필요 |
| **공식 Windows 배포 검증** · G3 | WIN·P07 / 360fb39 기준, 설치 SHA 미확인 | —/— | Codex·Owner / Claude | [#6][i6] | 승인 SHA와 잠금 설치 | 배포 범위 승인 | Windows Unicode 경로에서 승인 SHA·lock 확인 및 smoke<br>회귀·확인: 체크아웃, uv sync --locked, 재부팅 smoke | Python·DuckDB 합성 실행 통과, 공식 배포 미수행 | BLOCKED | Windows 운영<br>Owner 배포 승인 |
| **RPO/RTO 목표** · G3 | OPS·C02 / 운영 SHA 미확인 | —/— | Owner·Codex / PM·Claude | [#6][i6] | 허용 손실 지점·복구 시간 | 운영 규모·수집 불가 자료 판단 | 수치·측정 절차·이탈 조치 승인<br>회귀·확인: 복구 지점 및 지속 시간 시험 | 목표 미정 | BLOCKED | 운영 복구 승인<br>Owner 결정 |
| **무인 운영 및 실패 알림** · G3 | WIN·OPS / 운영 SHA 미확인 | —/— | Codex·Owner / Claude | [#6][i6] | 로그아웃 상태 반복 스케줄 및 경보 | OPS-QA-08 | 놓친 작업·실패 알림·영수증, 실제 운영 계정 설정<br>회귀·확인: 로그아웃·미실행·재부팅 후 동작 | 일회성 로그인 예약 확인 | CONDITIONAL PASS | 무인 운영 승인<br>Owner 알림 수신·계정 |
| **REC-01** · G4 | P03–P07·OPS / 기존 환경 SHA 미확인 | —/P0 | Owner·Codex / Claude | [#6][i6] · [#7][i7] | 기존 데이터 복구 | 플랫폼 지원 또는 승인 외부 백업 증거 | 원본 DB·영수증·manifest 해시 대조<br>회귀·확인: 읽기 전용 접근 및 복원 | 접근 실패 확인, 실제 유실 UNKNOWN | BLOCKED | 기존 데이터 사용<br>외부 백업 존재 UNKNOWN, 같은 경로 검색 반복 중단 |
| **REC-02** · G4 | P04–P07·OPS / 신규 실행 SHA 미확인 | —/— | Codex·Muse / Claude | [#7][i7] | 단계별 재구축 | G3·API 인증·Owner 승인 | 1×1→4×1→4×20→4×승인기간→20→100. 단계별 신규 Dataset ID·커버리지·복원<br>회귀·확인: 각 단계 manifest·SHA·실제 영수증 검증 | 재구축 계획 확인, 수집 보류 | BLOCKED | 모든 신규 실데이터 확대<br>Owner 범위 승인, 소급 생성·기존 ID 재사용 금지 |
| **AUTH-01** · G4 | P02–P04 / 인증 실행 SHA 미확인 | —/P0 | Owner·Codex / Claude | [#4][i4] · [#7][i7] | API 인증 적격성 | 승인 설정·발신 정책 확인 | 공급처별 최소 승인 조회 및 증거 비노출<br>회귀·확인: 오류 분류·표본 및 비노출 회귀 | KIS·KRX 표본 성공, 키움 OAuth 실패·DART 미주입 | BLOCKED | 키움·DART 실측<br>Owner 설정 확인, 승인 없는 인증 재시도 금지 |

## 전략 연구와 공통 품질 관리

| 관리 ID · 대상 Gate | 발견 출처 · 기준 SHA | Claude / PM | 담당 / 독립 검증 | Issue | 결함 또는 요구사항 | 선행 조건 | 수용 기준 / 필수 회귀 | 확보 증빙 | 상태 | 다음 작업 차단 / 잔여 위험·Owner 승인 |
|---|---|---|---|---|---|---|---|---|---|---|
| **RES-01** · G6 | P02·WILSON / 원본 SHA UNKNOWN | —/— | Wilson / Claude·PM | [#3][i3] | 탐색 연구 수정 및 독립 재현 | 연구 소스·승인 원천/동결 입력 | 9개 파일·28개 원천 지문·45개 집계 대조 후 독립 재현<br>회귀·확인: 고정 실행 및 아래 RES-QA 검증 | PM의 숫자·해시 확인 보고, 원본 미확보 | REWORK | 독립 성과·공식 활용<br>재현은 BLOCKED, 원천 비공개 접근 승인 |
| **RES-QA / 미래 보유 기간 거래 제외** · G6 | P02 / Wilson 원본 SHA UNKNOWN | —/P0 | Wilson / Claude·PM | [#3][i3] | 미래 거래 가능성으로 과거 진입 제외 | RES-01 소스 | 보유 기간 변경에도 과거 진입 불변<br>회귀·확인: 미래 봉·거래정지 변경 시험 | PM 보고, 독립 재현 자료 미확보 | REWORK | 연구 성과<br>공식 엔진 결함과 별도 |
| **RES-QA / 공식 KRX 캘린더** · G6 | P02 / Wilson 원본 SHA UNKNOWN | —/P0 | Wilson·Muse / Claude | [#3][i3] · [#4][i4] · [#5][i5] | 연구에 공식 거래일 미사용 | QA02-003 | 근거·버전을 고정한 공식/특별 거래일 사용<br>회귀·확인: 시장 휴장·특별장 회귀 | PM 소견, 원본 미확보 | REWORK | 독립 성과<br>추정 휴장일 금지 |
| **RES-QA / 관심종목 소급** · G6 | P02 / Wilson 원본 SHA UNKNOWN | —/P0 | Wilson·Muse / Claude | [#3][i3] · [#4][i4] | 현 관심종목을 과거에 적용 | ENG-R07·동결 입력 | 당시 명부·ISIN·컷오프 추적<br>회귀·확인: 신규상장·상폐·정정 명부 | PM 소견, 원본 미확보 | REWORK | 모집단 편향 검증<br>사후 명부 금지 |
| **RES-QA / available_at** · G6 | P02 / Wilson 원본 SHA UNKNOWN | —/P0 | Wilson·Codex / Claude | [#3][i3] · [#5][i5] · [#7][i7] | 신호 가용 시각 검증 부족 | ENG-R08/09·DR-7 | 실제 관측 및 정정 영수증 기반 입력<br>회귀·확인: 지연 수신·무증거 봉 제외 | PM 소견, 원본 미확보 | REWORK | 신호 연구 평가<br>소급 금지 |
| **RES-QA / 원주가·수정주가** · G6 | P02 / Wilson 원본 SHA UNKNOWN | —/P0 | Wilson·Muse / Claude | [#3][i3] · [#4][i4] · [#5][i5] | 가격 기준 미확정 | 승인 price_basis 규격 | 특징·성과·기업행위 가격 기준 고정<br>회귀·확인: 분할·배당·원주가 체결 확인 | PM 소견, 원본 미확보 | REWORK | 가격 해석 승인<br>가격 기준 합의 |
| **RES-QA / 비용 전후 출력** · G6 | P02 / Wilson 원본 SHA UNKNOWN | —/P1 | Wilson·Codex / Claude | [#3][i3] · [#5][i5] | gross/net 분리 부족 | MISSING-B1·R10/R11 | 성과 및 거래에서 두 수익률 재현<br>회귀·확인: 비용·슬리피지 분리 | PM 소견, 원본 미확보 | REWORK | 비용 후 성과<br>정책 사전 등록 |
| **RES-QA / 기간별 검사 정합성** · G6 | P02 / Wilson 원본 SHA UNKNOWN | —/P1 | Wilson / Claude | [#3][i3] · [#5][i5] | 기간별 데이터 체크 차이 | 고정 Dataset ID·정책 | 동일 유니버스·결측·정합성 규칙 적용<br>회귀·확인: 기간별 동일 fixture | PM 소견, 원본 미확보 | REWORK | 기간 비교<br>예외 명시 |
| **RES-QA / 공통 자본 검증** · G6 | P02 / Wilson 원본 SHA UNKNOWN | —/P1 | Wilson·Codex / Claude | [#3][i3] | 공용 자본 전략 미검증 | MISSING-B2 | 동일 자본·랭킹·충돌 및 집계 기록<br>회귀·확인: 동시 신호·자금 부족 | PM 소견, 원본 미확보 | REWORK | 포트폴리오 연구<br>엔진 평가와 분리 |
| **RES-QA / 체결과 거래비용** · G6 | P02 / Wilson 원본 SHA UNKNOWN | —/P1 | Wilson·Codex / Claude | [#3][i3] · [#5][i5] | 체결 가능성·비용 모델 검증 부족 | ENG-R02/03/05/11 | 미체결·호가·정지·비용 시나리오와 한계 검증<br>회귀·확인: 정지·상하한·거래비용 감도 | PM 소견, 원본 미확보 | REWORK | 공식 연구 성과<br>실제 체결 주장 제한 |
| **RES-QA / 최소 표본 근거** · G6 | P02 / Wilson 원본 SHA UNKNOWN | —/P1 | Wilson / Claude·PM | [#3][i3] | 최소 표본과 의존성 검정 부족 | 사전 등록 설계 | 중첩·종목 의존·다중 비교와 표본 근거 기록<br>회귀·확인: 고정 holdout 및 통계 민감도 | PM 소견, 원본 미확보 | REWORK | 성과 승인<br>표본 수만으로 성과 승인 불가 |
| **RES-QA 원본 ID·완전성** · G6 | P02·P08 / Wilson 원본 SHA UNKNOWN | —/— | Wilson / PM | [#3][i3] | 보고된 10개 외 원본 ID와 추가 소견 대조 | 독립 QA 원본 및 제출 SHA | 공식 ID, 원본 위치와 전체 항목 매핑<br>회귀·확인: 원본과 등록 행 대조 | 현재 P02 요약만 확보 | UNKNOWN | RES-QA 전체 대조<br>PM 또는 Wilson 원본 제공 필요 |
| **RES-02** · G6 | P02–P05 / 연구 실행 SHA UNKNOWN | —/— | Wilson / Claude·PM | [#3][i3] | 사전 등록 보완·후속 전략 승인 | RES-01 및 동결 입력, PM 승인 | 후보·대조군·비용·평가 기간 사전 확정<br>회귀·확인: 설정 지문 및 누출 검증 | 사전 등록 보완만 허용 | BLOCKED | 신규 연구 구현·최적화<br>별도 승인 |
| **독립 Holdout 및 Walk-forward** · G6 | P02–P05 / 독립 실행 SHA UNKNOWN | —/— | Wilson / Claude·PM | [#3][i3] · [#5][i5] | 독립 성과 검증 | RES-01/02·동결 Dataset 및 시점 품질 | 분리 환경에서 입력·비용·구간 재현과 변조 차단<br>회귀·확인: 고정 holdout·walk-forward·벤치마크 | 동시점 실측·독립 실행 증빙 없음 | BLOCKED | 공식 성과<br>Owner 비공개 읽기 승인 |
| **Claude 전체 잠금 의존성 재현** · 공통 | C03 / 5864b18·bff886d·be4da4a | —/— | Claude / PM | [#1][i1] · [#3][i3] | 전체 환경에서 독립 CI 재현 | Python 3.12·uv lock·DuckDB·pykrx·Gitleaks·Chromium | source별 수집·실행 결과와 버전 일치<br>회귀·확인: 전체 pytest·합성 Gitleaks·E2E | ID 일치, 스텁 사용 및 일부 스킵, Codex 129/142는 별도 증빙 | BLOCKED | 완전한 독립 재현 판정<br>승인된 설치·배포 자료 |
| **Claude 미검토 소스** · 공통 | C03 §12 / be4da4a·bff886d | —/— | Claude / PM | [#1][i1] · [#3][i3] · [#4][i4] · [#5][i5] | 미검토 소스의 독립 검증 | 시점·데이터·대시보드 범위 지정 | 파일 목록·정적/실행 범위·이슈를 보고<br>회귀·확인: 비검토 adapter·연구·관측·감사·대시보드 테스트 | C03 소스 일부 검토, 전체는 UNKNOWN | UNKNOWN | 전체 소스 독립 QA 판정<br>C03 §12 범위 기준, 원본 패키지 사용 |
| **Claude Review 01 원본** · 공통 | C01 요약 / 원본 SHA UNKNOWN | —/— | Claude / PM | [#1][i1] | 초기 검토의 정확한 원본 대조 | 보고서 원본 및 검토 SHA | QA01-001~006 원본 매핑과 누락 여부 확인<br>회귀·확인: 초기·후속 판정 대조 | C02·C03의 전재만 확인 | UNKNOWN | 초기 응답 전체 완전성 주장<br>PM·Claude 제출 필요 |
| **ENV-DATA-01** · G3 | MUSE·P02 Addenda / 운영 SHA UNKNOWN | —/— | Muse·Owner / PM | [#6][i6] | Muse 운영 적합성과 개발 환경 구분 | 별도 운영 환경 증빙 | 개발 환경과 단독 수집·장기 저장을 별도 판정<br>회귀·확인: 지속성·인증·복원 검증 | PM 보고 개발 PASS, 단독 수집 FAIL, 장기 보존 BLOCKED | CONDITIONAL PASS | Muse를 장기 운영으로 채택<br>현 단기 역할 유지 |
| **OPS-MON-01** · 공통 | DUET·P05 / 실행 소스 SHA UNKNOWN | —/— | Duet / PM | [#1][i1] · [#6][i6] | 읽기 전용 감시 초기 도입 | Owner 승인 Routine·권한 | 정기 비교·전체 지문·실패 범위를 재현<br>회귀·확인: 수동 대비 첫 정기 실행 대조 | 활성·수동 실행 성공 보고, 상태 파일 실패 | CONDITIONAL PASS | 정기 감시 적격성<br>감시 설정 변경은 승인 범위에서 |
| **Duet 정기 실행** · 공통 | DUET·P05 / 실행 SHA UNKNOWN | —/— | Duet / PM | [#1][i1] · [#6][i6] | 매일 09:00 KST 정기 실행 증거 | 활성 Routine | 예정과 실제 실행 시각·결과·누락 기록<br>회귀·확인: 첫 정기 및 이후 반복 실행 대조 | 수동 성공 보고, 첫 정기 원본 없음 | UNKNOWN | 정기 PASS<br>실행 영수증 제출 |
| **Duet 직전 게시물 비교** · 공통 | DUET·P05 / 실행 SHA UNKNOWN | —/— | Duet / PM | [#1][i1] · [#6][i6] | 이전 보고의 SHA와 비교 | 직전 유효 게시물의 접근 권한 | 변경·무변경·이전 게시물 없음의 처리 확인<br>회귀·확인: 정기 실행 연속 두 건 대조 | 상태 파일 방식 실패, 후속 방식 미입증 | UNKNOWN | 감시 정확도 판정<br>비교 게시물 두 건 확보 |
| **Duet 전체 SHA 기록** · 공통 | DUET·P05 / 실행 SHA UNKNOWN | —/— | Duet / PM | [#1][i1] · [#6][i6] | main·develop·PR의 전체 지문 | 정기 보고 출력 계약 | 대상 ref·전체 SHA·관측 시각을 GitHub 값과 대조<br>회귀·확인: 축약/누락·ref 이동 검증 | 감시 범위 보고만 확인 | UNKNOWN | 변경 증명<br>공개 메타데이터만 기록 |
| **Duet CI·Issue 감시 제한** · 공통 | DUET·P05 / 실행 SHA UNKNOWN | —/— | Duet·PM / Owner | [#1][i1] · [#6][i6] | CI·Issue·보호 상세의 확인 경계 | PM 별도 공식 조회 | Duet 보고의 범위와 PM 확인 주체 기록<br>회귀·확인: 표본 보고와 PM API 결과 대조 | PM 지시에서 별도 담당 확인, 실제 정기 보고 미확보 | CONDITIONAL PASS | 자동 CI·Issue 감시 주장<br>권한 변경 별도 승인 |

## 등록 집계

등록 행 112개, PASS 11개, 미종결 101개. 등록 본표의 관리 표기 112개는 모두 고유하며, 그중 검사기 자체 변경 통제 1행은 QA03-A01의 명시적 별칭이다. 기존 업무 ID 대응표는 등록 행 수에 포함하지 않는다. 미종결은 관리 행 기준이다. 고유 코드 결함 수와 프로젝트 완료율은 이 집계 범위 밖이다.

| CONDITIONAL PASS | REWORK | BLOCKED | UNKNOWN | MISSING |
|---:|---:|---:|---:|---:|
| 30 | 38 | 16 | 10 | 7 |

## G1 세부 단계 및 선행 조건

| 단계 | 시작 조건 | 산출물 및 통과 기준 |
|---|---|---|
| G1-A 보안 통제 설계 | G0 통과와 #1의 설계 범위 승인 | QA03-A01·MISSING-A1·A05부터 보호된 기준 SHA의 검사기, PR 변경본과의 실행 분리, 읽기 전용 권한, 기준 확인 실패 시 차단을 설계한다. CODEOWNERS 정확 경로, 기준 브랜치에서의 동작, 동일 Owner 체계에서의 승인 실효성 및 Claude 독립 증빙을 기록한다. |
| G1-B 보안 통제 구현 및 회귀 검증 | G1-A 설계 통과 및 구현 승인 | 승인된 합성 입력으로 검사기 변경 통제와 실패 경로(A02), 위장 문서·파일 크기(A03), 전체·증분 diff 출력(A04), 파일 허용 범위(A05), 합성 마커 생성(A06)을 검증한다. 공급처별 합성 패턴은 MISSING-A1 P2 범위로 오탐·누락 근거와 함께 검증한다. |
| G1-C 독립 기술 QA 및 PM 검토 | G1-B 완료와 동일 SHA의 CI·증빙 확보 | Claude가 동일 SHA에서 방어·예외 경계와 회귀를 검증하고 PM이 잔여 위험과 승인 범위를 기록한다. |
| G1-D Feature Archive 통합 준비 | G1-C 완료 후 PM의 준비 범위 승인 | 보존 SHA·패치 정합성, GOV-02 코드 제출·충돌 매핑, 생산자·소비자 계약, 기존 5분 호환 및 3분 합성 E2E를 대조한다. G2·G5 오프라인 결과를 다음 통합 PR의 증빙으로 정리한다. |
| G1-E Feature Archive 공식 통합 | G1-D 완료와 관련 데이터·체결·계약 선행 조건 충족 또는 범위를 명시한 위험 수용 | QA02-003~005, QA03-B01/B02, GOV-QA-07 등 영향 범위를 별도 기능 PR에 추적한다. 독립 QA와 PM 검토, Owner 승인, 통합 CI 및 결과 SHA를 확보한다. |

G1-A~C 완료 후 **PM이 승인한 범위에서 G2·G5 오프라인 코드 작업과 합성 검증을 시작할 수 있다.** 해당 검증 결과는 G1-D 준비와 G1-E 판단에 사용한다. G1-D/E 또는 전체 G1 종결은 오프라인 작업의 선행 조건에서 제외한다. 실데이터 수집, 공식 성과 판정 및 실제 운영 승인은 각각 기존 Gate와 별도 승인 조건을 적용한다.

## 기존 업무 ID 대응

아래 표는 이미 등록된 증빙과 검증 항목을 연결한다. 행 집계에는 기존 등록부 본표만 포함한다. [기존 업무 배분](WORK_ALLOCATION.md)

| 기존 업무 ID | 등록부 대응 | 남은 조건 또는 범위 |
|---|---|---|
| GOV-02 | Feature Archive 통합 검증 · G1-D | Muse·Wilson의 기준 SHA, 코드 전용 diff, 검증 증빙을 받고 기존 Archive·공식 기준과 충돌을 매핑한다. 기존 BLOCKED 상태 유지. |
| DATA-04 | MISSING-B3 · ENG-R08/09 · G7 | 3분봉 관측 영수증, cutoff 및 정정 replay의 계약·검증을 연결한다. 관측 시각을 소급 생성하지 않는다. |
| ENGINE-01 | Feature Archive 통합 검증 · DATA-02 · ENG-R04 | 3분 엔진 통합 경계, 기존 5분 호환 및 청산 방어를 G1-D에서 검증하고 G1-E의 별도 통합 승인으로 연결한다. |
| RESEARCH-01 | RES-01 · RES-QA | 같은 연구 제출 ID의 별칭이다. 수정 제출·독립 재현과 공식 성과의 승인 상태를 따로 기록한다. |
| RESEARCH-02 | RES-02 · 독립 Holdout 및 Walk-forward | 같은 후속 연구 ID의 별칭이다. 사전 등록 보완 범위와 신규 연구·독립 성과 검증의 승인 보류를 구분한다. |

## 확보 대기 자료

- Claude Review 01 원본·검토 SHA. Review 02·03의 QA01 인용은 확보했다.
- Wilson RES-01 최종 수정본, 전체 독립 검토 원본과 원래 QA ID, 코드 SHA, manifest, 승인된 원천 또는 독립 재현용 스냅샷. PM Review 02에 열거된 탐색 연구 결함 열 건은 모두 등록했다.
- Muse ENV-DATA-01 세부 영수증 및 ENV-DATA-02 제출물. PM 판정과 1차 현황 보고는 확보했다.
- Duet 첫 정기 실행과 후속 유효 게시물 두 건, 전체 ref SHA, 실제 비교 결과. 활성화 및 수동 시험은 PM 보고 근거다.
- Claude의 전체 잠금 실행 결과와 미검토 소스, Windows 승인 SHA 설치·독립 복원·무인 실행, 운영 DB 및 REC-01 외부 백업 근거. 관련 원본은 권한이 확인된 위치에서 확인한다.

[i1]: https://github.com/Stockrec85/krx-alpha-engine/issues/1
[i3]: https://github.com/Stockrec85/krx-alpha-engine/issues/3
[i4]: https://github.com/Stockrec85/krx-alpha-engine/issues/4
[i5]: https://github.com/Stockrec85/krx-alpha-engine/issues/5
[i6]: https://github.com/Stockrec85/krx-alpha-engine/issues/6
[i7]: https://github.com/Stockrec85/krx-alpha-engine/issues/7
