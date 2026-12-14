# Quality Gate Register

기준일 2026-12-14 KST. PM은 Review 07 병합 결과를 검토한 뒤 G0을 최종 승인했다. Review 08은 해당 승인과 기준을 공식 문서에 반영한다. 공식 `main`은 `5864b18c37145d640016b62bbb08351a43ab25a1`, PM Review 15의 공식 개발·통합 기준 `develop`은 `06d64eb74f08b8099624cbcd747aebe5d345f639`, 별도 Feature Archive는 `bff886dc829319bdb9cc4cc74736e84635c8d7c3`이다. 양쪽 공식 브랜치는 활성 Ruleset 29395042로 보호된다. [PR #2](https://github.com/Stockrec85/krx-alpha-engine/pull/2) · [병합 후 CI](https://github.com/Stockrec85/krx-alpha-engine/actions/runs/49070318557)

PR #9는 2026-12-13 21:27:19 KST에 merge commit으로 통합됐다. 병합 Tree `d97caf92688b289150b533b15fe0227eadfd76a1`과 병합 후 CI 166건을 확인했다. **G1-B1은 CONDITIONAL PASS**이며 운영 신뢰 기준 설치·활성화는 BLOCKED다. 이 갱신안은 PM Review 15의 B2-3A 후속 보완 범위이며 G0 PASS를 유지한다. [PR #9](https://github.com/Stockrec85/krx-alpha-engine/pull/9) · [병합 후 CI](https://github.com/Stockrec85/krx-alpha-engine/actions/runs/49109443465)

| Gate | 개발·검증 판정 | 실제 운영·성과 승인 | 다음 통과 조건 |
|---|---|---|---|
| G0 개발 거버넌스·CI | PASS | 승인 범위 외 | 병합 관계·보호·129건 CI 통과를 기준선으로 보존 |
| G1 보안 강화·기존 코드 통합 | 보안 CONDITIONAL PASS · Archive 공식 통합 BLOCKED | BLOCKED · 후속 통합 미승인 | 보안 통제 G1-A~C와 Archive 준비·통합 G1-D~E의 조건을 각각 검증 |
| G2 데이터 엔지니어링 | CONDITIONAL PASS | BLOCKED | 공식 거래 세션, 원천 1분봉, 커버리지·라벨 계약을 확인 |
| G3 Windows 운영 환경·영속성 | CONDITIONAL PASS | BLOCKED | 승인 버전 설치, 독립 백업 및 무인 운영 시험 |
| G4 API 인증·단계별 재구축 | BLOCKED | BLOCKED | G3 저장·복원, 공급처 인증, Owner의 수집 범위 승인 |
| G5 백테스트·포트폴리오 | 기존 백테스트 CONDITIONAL PASS · 공용 자본 포트폴리오 MISSING | BLOCKED | 가용성·체결·비용·공용 자본 계약과 전용 회귀 |
| G6 전략 연구·독립 성과 검증 | BLOCKED | BLOCKED | RES-01 원본·동결 입력·사전 등록 및 독립 재현 |
| G7 Forward Test·모의투자 | CONDITIONAL PASS · 기존 관측·동결 테스트 범위 | BLOCKED | 동시점 영수증, 결정 동결, 운영 실행과 모의투자 범위 승인 |
| G8 실전 운영 승인 | BLOCKED | BLOCKED | 선행 운영·성과·Forward Gate 충족 및 Owner의 별도 서면 승인 |
| 공통 · Claude QA / Duet 감시 | CONDITIONAL PASS | BLOCKED · 전체 재현 및 정기 감시 적격성 | Duet의 제한된 읽기 전용 감시 도입과 전체 운영 감시 적격성을 구분. 잠금 환경과 정기 실행 증빙 필요 |

G1~G8과 공통 항목은 기존 증빙을 바탕으로 등록한 현재 판단이다. 공식 Gate 종료와 운영 승인은 PM과 Owner가 해당 범위별로 기록한다.

## 관리 원칙

- **PASS**는 해당 행의 수용 기준 및 증빙 확보, **CONDITIONAL PASS**는 실증 범위가 제한된 통과, **REWORK**는 수정·재검증 필요, **BLOCKED**는 필수 선행 조건 미충족, **UNKNOWN**은 증빙 부족, **MISSING**은 요구 기능 미구현이다. Gate 판정과 개별 행의 코드·합성 증거, 독립 QA, 실측, 운영 승인을 따로 기록한다.
- Claude 열은 원문 심각도 또는 설계 위험 등급과 재평가 이력을 표시한다. PM 열의 확정 우선순위는 등급으로 표시하고 범위 설명은 별도 문단에 기록한다. PM 우선순위는 기존 승인값만 싣는다. `—`는 미지정 또는 해당 없음이다. 표의 차단은 특정 다음 작업에만 적용한다. 동일 결함의 별칭 행에는 원본 행의 PM 운영 우선순위를 적용한다. 아래 교차 참조는 기존 업무와 검증 항목을 연결한다. 등록 행 집계와 고유 코드 결함 수를 구분한다.
- PASS 전환 시 PR/Commit SHA, 실행 환경, 테스트 로그·Run ID, 해당하는 경우 Dataset ID·해시·관측 및 복원 영수증을 확보한다. 독립 검증 주체와 검증 범위를 명시한다. 실측 증거의 공개본은 민감 원문을 제외한 요약과 지문을 사용한다.
- Risk acceptance는 별도 승인 사건으로 관리한다. PM 검토자, Owner 승인자, 날짜, 적용 Gate·SHA·범위, 만료 또는 재검토 조건을 적고 결함 상태와 수용을 함께 보존한다. 기존 승인 증거는 아래 위험 수용 기록에 연결한다.
- Stockrec85와 playage85는 동일 Owner가 관리한다. 공식 절차는 Codex 개발·자체 테스트 → Claude 독립 기술 QA → GPT PM 검토 → 필수 GitHub Actions → Owner 공식 GitHub 승인 → Owner 최종 병합 승인이다. Owner GitHub 승인은 Owner 결정으로 기록한다. [브랜치 보호 및 승인 절차](GIT_WORKFLOW.md)

## 품질 종결과 재개방

기존 행의 **발견 출처**는 원본·기준 SHA, **담당 / 독립 검증**은 개선 책임과 독립 판정 주체, **필수 선행 조건**은 작업 재개 조건, **수용 기준 / 필수 회귀**는 완료 기준과 확인 방법을 기록한다. 수정 또는 해소 방법은 이 필드·연결 Issue·아래 장애 해소 경로에 기록한다. 원본 등급이나 증빙이 미확정이면 그 상태와 확보 책임자를 명시한다. **확보 증빙**은 완료 시 최종 종결 근거와 승인 기록을 연결한다. **다음 작업 차단**은 차단되는 PR·Gate·활성화 범위를 식별하며 별개 범위로 자동 승계하지 않는다. [운영 절차](GIT_WORKFLOW.md#품질-종결-프로세스)

| 상태 | 전환에 필요한 기록 |
|---|---|
| CONDITIONAL PASS | 이미 검증된 범위, 잔여 수용 조건과 필요한 증빙을 각각 지정한다. |
| REWORK | 승인된 수정 또는 개선과 지정 회귀·독립 재검증 결과를 기록한다. |
| BLOCKED | 장애 원인, 해결 책임, 승인·환경·증빙 요건과 검증 재개 조건을 기록한다. |
| UNKNOWN | 누락된 원본·측정·증빙과 확보 책임, 확인 방법을 기록한다. |
| MISSING | 승인된 설계·구현·회귀·독립 검증을 연결한다. |
| PASS | PM이 해당 범위의 수용 기준 충족 및 증빙을 확인하고 필요한 Owner 승인과 함께 기록한다. 실패·회귀 발견 시 행을 재개방한다. |

### BLOCKED 장애 해소 경로

| 담당 및 대상 ID | 장애 제거 및 검증 재개 조건 |
|---|---|
| Codex·Muse — Feature Archive 통합 검증 | G1-D와 데이터·체결·계약 선행을 확인한다. 범위 한정 위험 수용을 사용하는 경우 PM·Owner 승인과 재검토 조건을 먼저 기록하고, 별도 G1-E PR의 5분 호환·3분 E2E·전체 회귀를 재개한다. |
| Owner·Codex — OPS-QA-01, QA02-007, 독립 백업 | Owner가 별도 장애 영역과 접근 정책을 승인한다. Codex가 새 세션에서 원본 영수증을 대조하고 승인 위치에 복원해 manifest·해시와 볼륨·환경 독립성을 확인한다. |
| Owner·Codex — DR-6, RPO/RTO 목표, OPS-QA-10 | Owner가 유실 허용 시점·복구 시간과 대표 규모를 정한다. DR-10·OPS-QA-05 리허설과 운영 권한 확보 후 장애 복구 시간 및 데이터 복구 지점 측정을 재개한다. |
| Codex·Owner — 공식 Windows 배포 검증 | Owner가 승인 SHA·배포 환경·범위를 지정한다. 잠금 의존성으로 설치하고 Unicode 경로·재부팅 smoke와 실행 영수증을 검증한다. |
| Owner·Codex — REC-01 | 원본·외부 백업이 확보되면 읽기 전용 복구와 무결성 검증을 재개한다. 접근 불가가 지속되면 BLOCKED를 유지한다. Owner가 복구 시도 종료를 승인하면 결정·시각·근거와 복구 불가 상태를 기록하고 원본 발견 시 재개한다. 실제 유실은 증거 확보 전 UNKNOWN이다. 신규 재구축은 별도 Owner 승인 후 REC-02로 진행한다. 기존 Dataset ID 재사용·관측 시각 소급 생성을 금지한다. |
| Owner·Codex — AUTH-01 | Owner가 승인 설정과 발신 정책을 확인한다. Codex는 승인 범위에서 키움과 DART의 최소 읽기 조회 및 비노출 로그 검증을 재개한다. |
| Codex·Muse — REC-02 | G3 복구·백업과 공급처별 인증을 확인하고 Owner가 수집 범위를 승인하면 신규 Dataset ID로 단계별 수집·manifest·복원 검증을 재개한다. |
| Codex·Wilson — DR-7 | REC-02와 시점 계약이 충족되고 동시점 수신 영수증을 확보하면 신호 입력 적격성, available_at 누락 차단과 소급 생성 방지를 검증한다. |
| Wilson — RES-02, 독립 Holdout 및 Walk-forward | RES-01 원본과 동결 입력을 확보한다. Owner의 읽기 범위 승인 및 PM의 사전 등록 승인 뒤 분리 환경에서 구간·비용·누출 방어와 성과 재현을 확인한다. |
| Owner·GPT PM·Codex·Claude — Claude 전체 잠금 의존성 재현 및 QA04-008 | Owner가 독립 실행 환경·권한을 승인한다. GPT PM이 환경 선정, 검증 계획과 증빙·결과를 대조한다. Codex가 승인된 잠금 의존성과 재현 자료를 준비하고 Claude가 독립 실행·기술 감사·결과 판정을 수행한다. 실제 가용성을 확인한 뒤 설치가 허용된 독립 환경, 검증된 Gitleaks 및 잠금 패키지 오프라인 제공, 별도 승인 독립 환경 중 가능한 방식을 적용한다. 독립 실행이 불가능하면 BLOCKED를 유지한다. |
| Owner·Codex — 실전 운영 승인 | 운영·데이터·성과·Forward의 필수 요구사항을 최종 대조하고 중단·복구 및 위험 한도를 검증한다. Owner가 실전 실행 범위를 별도 승인한 뒤 G8을 판단한다. |

## 출처와 증빙 등급

- **P02**는 PM Review 02 및 Codex 응답의 공식 엔진 추적표와 윌슨 탐색 연구 검토다. 공식 엔진 기준 `5864b18`, Archive 관련 근거 `bff886d`. Wilson 원본 제출물의 SHA는 미확인이다.
- **P03–P04**는 PM Review 03·04 및 REC-01 후속 지시다. PR 기준 `ea7a5a5 → 3af8ce6`, Archive `bff886d`. 현재 운영 환경과 구분되는 역사적 기록이다.
- **P05–P06**은 PM Review 05·06과 결과 보고서다. PR `3af8ce6 → be4da4a`, Archive `bff886d`. 코드 및 합성 검증의 SHA 범위다.
- **P07–P08**은 Review 07 결과 검토의 G0 최종 승인과 Review 08의 공식 문서 반영을 뜻한다. **P08-A01**은 PM 운영 우선순위와 G1 단계·업무 ID 연결의 근거다. PR `be4da4a`, 병합 `360fb39`. 브랜치·Ruleset·CI는 GitHub 직접 확인 대상이다.
- **C01**은 PM이 원본 SHA-256을 대조한 Claude Review 01이다. 검토 대상 PR #2 SHA는 `3af8ce606bb7dd880061effa8f03bd17d1aa1405`다. 당시 소스·패치 접근 차단으로 코드 판정은 BLOCKED였으며 공식 기준과 Archive는 당시 UNKNOWN이었다. **C02**는 Claude Review 02의 정적·합성 검토이며 `ea7a5a5` 및 `bff886d`가 대상이다. **C03**는 이전에 접수·검증한 Claude Review 03 및 재현 자료다. `be4da4a`, `bff886d`와 기준 `5864b18` 대조가 있다. 목록 대조·부분 실행·정적 검증과 Codex CI 증빙을 구분한다. **C04 / P08-A02**는 `abdddf0` 등록부의 독립 문서 QA와 PM 후속 지시를 뜻한다.
- **C05 / C05-A01 / P11-A01 / P12-A01**은 Claude Review 05 원본 및 Addendum 01, Codex 자체 수정 검증, PM의 범위 한정 종결을 가리킨다. C05-A01은 PR #9 수정 HEAD `1e42a79049900339744af7c68c201dd2eab65b32`, Tree `d97caf92688b289150b533b15fe0227eadfd76a1` 대상이다. 원본 지문과 검증 범위는 아래 증빙 기록에 연결한다.
- **WIN**은 Owner의 Windows 합성 검증 영수증 요약이다. 운영 Git SHA 기반 설치는 미검증이다. **OPS**는 REC-01 합성 드릴 및 PM 운영 백로그, **MUSE**는 Muse 현황 제출 및 PM의 ENV-DATA-01 판정, **WILSON**은 초기 현황 및 PM이 인용한 RES-01 결과, **DUET**은 PM Review 05의 운영 감시 도입 보고다. 각 별도 환경의 실행 SHA가 확보되지 않은 경우 공란을 추정하지 않고 UNKNOWN으로 둔다.
- 이 문서에는 비공개 원본을 포함하지 않는다. 출처 집합이 필요한 경우 각 행의 제출물과 접근 조건을 확인한다. [PM 관리 #1][i1] · [엔진 #3][i3] · [데이터 #4][i4] · [계약 #5][i5] · [운영 #6][i6] · [재구축 #7][i7]

## 거버넌스·보안 및 보존

| 관리 ID · 대상 Gate | 발견 출처 · 기준 SHA | Claude 원문 → 최신 / PM 등급 | 담당 / 독립 검증 | Issue | 결함 또는 요구사항 | 필수 선행 조건 | 수용 기준 / 필수 회귀 | 확보 증빙 | 상태 | 다음 작업 차단 / 잔여 위험·Owner 승인 |
|---|---|---|---|---|---|---|---|---|---|---|
| **GOV-QA-01** · G0 | P04·P07 / 3af8ce6→360fb39 | —/— | Codex / PM | [#1][i1] | 역할과 범위 정합성 | 조직 승인 | 문서와 역할 경계 대조<br>회귀·확인: Muse 코드·Codex 실측·Wilson 연구 역할 유지 확인 | PM이 PR #2 역할 문서 및 승인 범위를 검토. PASS 범위는 역할·업무 경계 | PASS | 없음<br>역할 변경 시 PM 검토 |
| **GOV-QA-02** · G0 | P04·P07 / 3af8ce6→360fb39 | —/— | Codex / PM | [#1][i1] · [#4][i4] | DATA 코드와 실측 상태 분리 | GOV-QA-01 | 세 작업에 코드·실측 별도 상태<br>회귀·확인: 상태표 필드 대조 | PM이 PR #2 상태표의 코드·실측 분리를 검토. PASS 범위는 문서 | PASS | 없음<br>운영 권한 별도 |
| **GOV-QA-03** · G0 | P04·P07 / 3af8ce6→360fb39 | —/— | Codex / PM | [#1][i1] · [#4][i4] · [#6][i6] | API 표본과 기존 데이터 복구 상태를 구분 | 표본 영수증 요약 | KIS·KRX 표본, 키움·DART, REC-01 각각 표시<br>회귀·확인: 문서·운영 상태 대조 | Codex P02의 제한된 표본과 PM의 상태 분리 대조. PASS 범위는 기록 | PASS | 없음<br>API 운영은 G4 |
| **GOV-QA-04** · G0 | P04·P07 / 3af8ce6→360fb39 | —/— | Codex / PM | [#1][i1] · [#3][i3] · [#4][i4] | Issue 및 연구 작업 관계 | 공식 작업 ID | RES-01과 RESEARCH-01 연결 및 Issue 대조<br>회귀·확인: 문서 링크 점검 | PM이 PR #2의 기존 Issue 및 연구 ID 대응을 검토. PASS 범위는 문서 | PASS | 없음<br>연구 실성과 별도 |
| **GOV-QA-05** · G0 | P04–P07 / be4da4a | —/— | Codex / Claude 정적·합성, GitHub CI 실제 실행 | [#1][i1] | 경로·예시 환경값·이력 비밀 검사 | 승인된 공개 파일·이력 검사 정책 | 허용 범위만 통과하고 삭제된 중간 커밋 검출<br>회귀·확인: test_public_paths.py, 중간 비밀 탐지 | Claude C03 정적·합성 검사 검토. Gitleaks 실제 실행·129건 회귀는 Codex/GitHub CI 증빙. Claude 독립 Gitleaks 미재현 | PASS | 없음<br>QA02-001/002는 완료 근거. 허용 내용 잔여 QA03-A03 |
| **GOV-QA-06** · G0 | P07–P08 / 360fb39 | —/— | Owner / PM | [#1][i1] | 보호 브랜치 강제 | Owner 관리자 권한 | 양쪽 Active, PR·승인 1·CI·최신 기준·승인 무효화<br>회귀·확인: 규칙·필수 검사 API 대조 | Owner 적용, Codex 및 PM GitHub 대조. PASS 범위는 양쪽 보호·필수 검사 | PASS | 없음<br>Owner 규칙 유지 |
| **GOV-QA-07** · G2/G5 | P04–P06 / be4da4a | —/P1 | Codex·Muse / Claude | [#5][i5] | 데이터·전략 의미 호환 | 생산자·소비자 계약 합의 | 자료형·NULL·시간대·의미별 호환<br>회귀·확인: 계약 매트릭스 및 소비자 회귀 | 기존 스키마 중심 3건, 의미 범위 미검증 | CONDITIONAL PASS | 의미 변경·운영 판정<br>공통 계약 승인 |
| **QA01-001** · G0 | C01·P07 / 360fb39 · C01 검토 SHA 3af8ce6 | P1/— | Owner / PM | [#1][i1] | 브랜치 보호 이력 | Owner 보호 적용 및 GitHub 증빙 대조 | 두 대상 보호와 필수 검사<br>회귀·확인: GitHub 규칙 조회 | QA01 원판정 REPORTED. Owner 적용과 Codex/PM API 대조로 보호 범위 PASS | PASS | 없음<br>GOV-QA-06의 별칭. 보호 검증 증거 공유 |
| **QA01-002** · G1 | C01·C02 / bff886d · C01 검토 SHA 3af8ce6 | P1 → P2 → P3/— | Codex / Claude | [#1][i1] | 기능 보존본 영속화 | Archive 보존 | 승인된 별도 위치 파일의 해시와 복원<br>회귀·확인: 독립 위치에서 패치 복원 | 코드 전용 ZIP과 Tree 검증, 장기 보존 확인 대기 | CONDITIONAL PASS | 영속 보존 선언<br>Owner 저장 위치 |
| **QA01-003** · G1 | C01·C03 / be4da4a · C01 검토 SHA 3af8ce6 | P2 → 잔여 P3/— | Codex / Claude | [#1][i1] | 공개 저장소 기준선 스캔 | QA02-001/002 | 검사 대상 ref·접근 불가 ref·참조 밖 객체·인코딩·공급처 형식을 각각 명시<br>회귀·확인: 전체 참조 및 증분 점검 | PM05 접근 가능 23커밋 및 QA03-A03 잔여 | CONDITIONAL PASS | 공개 무결성 확대 주장<br>참조 밖 객체와 공급처 패턴 |
| **QA01-004** · 공통 | C01·C03 / 5864b18·bff886d·be4da4a · C01 검토 SHA 3af8ce6 | P2/— | Codex / Claude | [#1][i1] | 테스트 수 차이 추적 | 소스별 고정 SHA | 수집 ID와 실행 결과를 범위별로 분리<br>회귀·확인: collect-only와 ID 차이 비교 | Claude C03은 82/95/116/129/142 테스트 ID 집합을 대조. 실행 통과 건수는 Codex/GitHub CI 증빙 | PASS | 없음<br>Claude 전체 실행은 별도 |
| **QA01-005** · G3 | C01·C02 / 드릴 SHA 미확인 · C01 검토 SHA 3af8ce6 | P2/— | Codex·Owner / Claude | [#6][i6] | 영속성 운영 기준 | OPS-01 | 운영 검증 공백과 합성 증빙 분리<br>회귀·확인: 독립 복원과 운영 장애 시험 | CP 범위: 기준 수립·합성 드릴. 합성 드릴, QA02-006~008로 세분 | CONDITIONAL PASS | 운영 PASS<br>독립 백업 별도 |
| **QA01-006** · G1 | C01·C02 / ea7a5a5 · C01 검토 SHA 3af8ce6 | P3/— | Codex / PM | [#1][i1] | PR의 요구사항 추적성 | GOV 절차 | Issue·증빙·잔여 항목을 PR에서 대조<br>회귀·확인: PR 본문과 체크리스트 비교 | P05 추적표 확보, 후속 PR 강제 여부 미검증 | CONDITIONAL PASS | 없음<br>표준화 후속 |
| **QA02-001** · G0 | C02→C03 / ea7a5a5→be4da4a | P2/P1 | Codex / Claude 정적·합성, GitHub CI 실제 실행 | [#1][i1] | 비공개 파일 경로 탐지 공백 | 공개 자료 형식 및 기존 fixture 승인 목록 | 18개 기존 이름 및 위장 객체 차단<br>회귀·확인: 파일 경로·바이너리·링크 회귀 | Claude C03에서 경로 18종 및 객체 검사 확인. 회귀 실행 결과는 Codex CI | PASS | 없음<br>GOV-QA-05의 완료 근거, 내용 분류 QA03-A03 |
| **QA02-002** · G0 | C02→C03 / ea7a5a5→be4da4a | P2/P1 | Codex / Claude 정적·합성, GitHub CI 실제 실행 | [#1][i1] | 새 브랜치 다중 커밋 검사 범위 | 이벤트 기준 SHA 및 검사 가능한 Git 이력 | 공백·0·확인 불가 기준은 전체 접근 가능 이력 검사<br>회귀·확인: 중간 커밋 합성 마커·삭제 경로·얕은 clone | Claude C03에서 합성 이력 범위·실패 처리 확인. 실제 Gitleaks는 Codex CI 실행이며 Claude 독립 실행 미재현 | PASS | 없음<br>GOV-QA-05의 완료 근거, 후속 QA03-A02/A04 |
| **QA03-A01** · G1 | C03·P06 / be4da4a | P2/P1 | Codex·Owner / Claude | [#1][i1] | PR이 자기 검사기·워크플로를 약화 가능 | Owner 보호 및 기준 검사기 설계 | PR 변경과 독립된 신뢰 실행이 통제 파일을 검증<br>회귀·확인: 무해한 로컬 변경 방어 시나리오, 승인 조건 검증 | G1-B1 실행 경계 코드는 PR #9 통합. CODEOWNERS·운영 권한·플랫폼 강제 범위 미검증 | REWORK | 보안 통제 강화 완료<br>Owner 통제 경로 승인 |
| **QA03-A02** · G1 | C03 / be4da4a | P3/P2 | Codex / Claude | [#1][i1] | 검사 도구 오류·이력 토폴로지 회귀 공백 | A01 설계 및 현 상태 표기 | 병합 부모 이력 및 스캐너 오류에서 실패 처리<br>회귀·확인: 도구 부재·오류 상태·merge ref | C03 재현 일부, 저장소 자동 회귀 공백 | REWORK | G1 방어 검증<br>기존 129건을 확대 해석하지 않음 |
| **QA03-A03** · G1 | C03·P06 / be4da4a | P3/P2 | Codex·PM / Claude | [#1][i1] | 허용 UTF-8 파일의 위장 데이터·크기 | 내용·출처 검토 프로토콜 | 승인된 합성 위장 목록과 탐지·비탐 기대값, 파일 크기 기준 및 오탐 판정 규칙을 고정해 일치 확인<br>회귀·확인: 합성 문서와 경계값. 크기·오탐 기준 미승인 동안 PASS 보류 | SECURITY.md에 탐지 한계, 범용 탐지는 미입증 | REWORK | 공개 안전성 확대 판정<br>잔여 위험은 Owner 별도 수용 |
| **QA03-A04** · G1 | C03·P06 / be4da4a | P3/P3 | Codex / Claude | [#1][i1] | 전체 대체에서 diff 공백 검사 범위 표시 부정확 | 현행 증분 계약 | 0 SHA·검증된 기준·분기 없는 이력에서 실제 diff 범위와 출력/종료 코드 일치<br>회귀·확인: 전체 대체와 정상 증분 비교 | C03 및 Codex 정적 확인 | REWORK | 일반 PR 병합은 아님<br>전체 이력 비밀 검사와 구분 |
| **QA03-A05** · G1 | C03·P06 / be4da4a | P3/P2 | Codex / Claude | [#1][i1] | 정당한 인프라·소스 파일 허용 절차 | 공개 경로 예외 정책의 설계 범위 승인 | 승인된 정확 경로만 추가하고 비공개 파일 차단 유지<br>회귀·확인: CODEOWNERS 예시와 기본 차단 회귀 | B2-1 정확 경로 정책 병합. B2-2 후보 파일 추가. 후보 독립 확인 및 대상 브랜치의 플랫폼 검증 대기 | REWORK | CODEOWNERS 도입<br>MISSING-A1 및 QA03-A01과 공동 설계. 정확 경로 예외는 Owner 승인 |
| **QA03-A06** · G1 | C03·P06 / f73db43→be4da4a | P3/P3 | Codex / Claude | [#1][i1] | 테스트 마커의 합성 출처와 생성 방식 | 로컬 합성 입력만 | 출처가 명백한 생성법에서도 같은 탐지·비출력<br>회귀·확인: Gitleaks 중간 커밋 테스트 | PM이 작성 이력·AST·합성 입력 및 로컬 1건 통과를 근거로 합성 출처 확인을 인정. 생성 방식 개선 미완료 | CONDITIONAL PASS | 없음<br>출처 확인은 잔여 위험 수용과 별개. 외부 전송·인증 없이 관리 |
| **MISSING-A1** · G1 | C03 / be4da4a | —/P1 · P2 | Codex·Owner / Claude | [#1][i1] | CODEOWNERS와 공급처 전용 탐지 규칙 | 보호된 기준 검사기 설계와 합성 규칙 범위 승인 | 정확 경로 승인·오탐/누락 근거와 Owner 역할 검토<br>회귀·확인: 공급처별 양성·음성 합성 입력과 승인 경로 | 기본 Gitleaks만, 구성 미구현 | MISSING | G1 해당 통제 승인<br>QA03-A01/A05와 공동 설계. P1 코드 소유자·검사기 통제, P2 공급처별 탐지 규칙. 동일 Owner 계정 간 인적 독립성 없음 |
| **QA02-009d** · G1 | C02·C03 / ea7a5a5→be4da4a | P3/— | Codex·PM / Claude | [#1][i1] | 공개 감사 문서 운영 메타데이터 | 공개 범위 심사 | PM이 승인한 비공개 경로·운영 메타데이터 패턴의 미승인 노출 0건<br>회귀·확인: 공개 콘텐츠 목록과 수동 diff 검토 | C03 정적 소견 | REWORK | 없음<br>PM/Owner 공개 범위 결정 |
| **QA02-009e** · G1 | C02·C03 / be4da4a | P3/— | Codex / Claude | [#1][i1] | CI 도구·테스트 범위의 재현성 공백 | 고정 의존성과 기존 테스트 기준 | 테스트 수 하한, 린트·타입 도입 여부, 브라우저 설치 및 Actions 런타임 고정 정책을 각각 결정하고 재현<br>회귀·확인: 실제 러너 경고와 잠금 환경 대조 | CI 성공. Run 49075176842에서 Node.js 20 대상 액션의 Node.js 24 전환 경고 | CONDITIONAL PASS | 없음<br>추가 도구 별도 승인 |
| **공개 내용 및 출처 검증** · G1 | P05–P06 / be4da4a | —/P2 | PM·Codex / Claude | [#1][i1] | 경로 검사와 자료 출처 리뷰 연결 | 공개 콘텐츠의 표본 선정 및 검토 범위 승인 | 승인된 파일 모집단·선정 규칙과 표본 크기를 고정하고 권리·내용·출처 조건을 대조<br>회귀·확인: 합성·공개 집계 샘플. 표본 기준 미승인 시 PASS 보류 | SECURITY.md와 PM06 확인 조건 | CONDITIONAL PASS | 공개 예외 승인<br>QA03-A03과 관련. Owner 위험 수용 별도 |
| **검사기 자체 변경 통제** · G1 | C03·P06 / be4da4a | P2/P1 | Codex·Owner / Claude | [#1][i1] | 보호 규칙을 검증 소스와 연결 | 보호된 기준 검사기 설계 승인 | 판정 기준을 PR 작성본과 분리하고 위반 시 실패<br>회귀·확인: 신뢰 기준 보호·판정 우회 방어 회귀 | 현재 Ruleset 유지. G1-B1 실행 경계 통합, 활성화 차단 및 B2 승인 경로 검증 대기 | REWORK | G1 보안 강화<br>QA03-A01의 별칭. MISSING-A1은 공동 설계. 우선순위·종결 판단은 원본 행을 따른다. |
| **Feature Archive 보존** · G1 | P02·P07 / bff886d | —/— | Codex / Claude 패치·Tree, PM·Codex 커밋 대응 | [#1][i1] | 기능 작업 원본과 패치 보존 | 보존 원본 및 검증용 패치 | Tree와 SHA-256으로 원본과 복원 일치<br>회귀·확인: 독립 작업본에 패치 적용 후 Tree 대조 | Codex/PM이 로컬 Git 객체에서 bff886d↔Tree 707bdb78182dceff4e2ba83733c842d65a1640e1 대조. C03은 패치 적용 및 Tree를 대조했고 원본 커밋 객체 연결은 미확인 | PASS | 없음<br>PASS는 코드·패치 정합성 범위다. 장기 독립 보존은 QA01-002의 별도 조건 |
| **Feature Archive 통합 검증** · G1/G2/G5 | P05·C03 / bff886d+be4da4a | —/— | Codex·Muse / Claude | [#1][i1] · [#3][i3] · [#4][i4] | 보존 기능을 승인된 기준에 통합 | 공식 통합 G1-E는 G1-D 및 관련 데이터·체결·계약 조건 충족 또는 범위를 명시한 위험 수용·PM/Owner 승인 | 5분 호환, 3분 E2E, 명부·가용시각 회귀와 통합 SHA<br>회귀·확인: 합성 3분 E2E 및 전체 회귀 | 격리 조합 142건, 공식 통합 미수행 | BLOCKED | 기능 통합 PR<br>실데이터 승인 별도 |

| **QA05-001** · G1-B1/G1-C | C05-A01·P12-A01 / 1e42a79 | P3/P2 | Codex / Claude | [#1][i1] | 중첩 JSON 입력 실패 증빙 누락 | 합성 후보·prior 기록 | C20/C26 중첩 JSON 및 C23 잘못된 UTF-8에서 exit 1, 구조화 JSON, input_record_invalid, stderr 무출력 및 승인 불가 | C05-A01 C20/C26/C23 독립 재현 | PASS | 병합·활성화 비차단. 과대 정수 분류는 QA05-AD01-001에서 추적 |
| **QA05-002** · G1-B1/G1-C | C05-A01·P12-A01 / 1e42a79 | P3/P2 | Codex / Claude | [#1][i1] | 승인과 진단 성공 종료코드 동일 | 합성 승인·진단 실행 | 승인 성공 0, 진단 성공 3, 진단 실패 1 및 JSON 승인 필드 대조 | C05-A01 C01/C02/C38 및 기존 CLI 차분 40/40 일치 | PASS | 병합·활성화 비차단. 종료코드만으로 병합 승인하지 않음 |
| **QA05-003** · G1-B1/G1-C | C05-A01·P12-A01 / 1e42a79 | P3/P2 | Codex / Claude | [#1][i1] | 사유 코드·실제 권한 경계 회귀 부족 | 합성 fixture와 비특권·root 재실행 | 정확 사유, Python -I -S, 소유권·심볼릭 링크·쓰기 권한 시험 및 의도된 root skip 확인 | C05-A01 §3.1·§4 두 환경 실패 0건. skip은 아래 증빙 기록 참조 | PASS | 시험 범위 종결. 운영 권한 경계와 전체 독립 회귀는 G1-C 별도 검증 |
| **QA05-004** · G1-B1/G1-C | C05-A01·P12-A01 / 1e42a79 | P3/P3 | Codex·Owner / Claude | [#1][i1] | 모듈 지문 확인 뒤 재읽기 | 보호된 합성 신뢰 루트 | 같은 모듈 바이트로 지문 검증 및 실행. pin 불일치 시 실패 | C05-A01 단일 읽기 검토와 C40 모듈 pin 불일치 및 C39 도구 부재 확인 | PASS | 모듈 범위 종결. 운영 도구·정책·상위 경로 root 소유와 비특권 쓰기 금지는 G1-C 및 활성화 전에 검증 |
| **QA05-005** · G1-B1/G1-C | C05·P11-A01·P12 / 2f8449f→674a7d9 | P3/P2 | Codex·PM / Claude | [#1][i1] | 후보 입력과 실행의 자원 상한 | 승인 Linux에서 대상 규모·실행 자원 측정 및 PM 상한 승인 | bundle·blob·객체 수·시간·RSS 한계, 초과 사유와 자식 종료·정리 시험. batch 처리 결과 정합성 검토 | C05 합성 측정만 확인. 운영 상한 미승인 | REWORK | 운영 활성화 차단<br>코드 통합 한정 위험 수용 |
| **QA05-006** · G1-B1/G1-B2 | C05-A01·P12-A01 / 1e42a79 | P3/P2 | Codex·PM·Owner / Claude | [#1][i1] | 공식 PR 메타데이터 미대조 표시 누락 | 공식 대조가 없는 합성 실행과 조작된 prior | official_metadata_verified=false, approval_granted=false, external_review=null 고정 | C05-A01 C37 및 회귀. B2-1 외부 기록 계약은 GIT_WORKFLOW.md 참조 | PASS | 미검증 표시 범위 종결. 공식 GitHub 외부 대조와 승인 경로는 G1-B2 및 G1-C 별도 검증 |
| **QA05-AD01-001** · G1-B3/G1-C | C05-A01·P12-A01 / 1e42a79 | P3/P3 | Codex·PM / Claude | [#1][i1] | 원본 AD01-001. 과도한 정수 자릿수의 ValueError가 trusted_input_or_tool_unavailable로 분류됨 | G1-B3 또는 활성화 전 승인된 구현 | C36 합성 회귀에서 input_record_invalid로 분류하고 exit 1, 구조화 JSON, stderr 무출력, 승인 없음 유지 | C05-A01 C36에서 기존 fail-closed 유지 및 사유 코드 불일치 확인 | REWORK | 운영 활성화 차단. PR 병합 비차단<br>QA05-001·B1-QA-07 관련. Review 04 문서 AD01-001과 별개 |
| **QA05-O-1** · G1-C | C05-A01·P12-A01 / 1e42a79 | 관찰/P3 | Codex / Claude | [#1][i1] | 원본 O-1. 실제 launcher 시험 후 scripts/__pycache__/에 bytecode 캐시 생성 | 하위 프로세스 시험 정비 범위 승인 | -B 적용 가능성을 검토해 시험 동작 유지와 캐시 미생성 확인 | C05-A01 §5에서 root 시험의 캐시 관찰 확인. pin된 검사 모듈 실행 경계에 영향 없음 | REWORK | 테스트 환경 개선 후보<br>병합·운영 활성화 비차단 |

| **QA06-001** · G1-B2-2/B2-3 | P12-A02·C06 원본 / 6c1c854 | P3/P2 | Codex / Claude | [#1][i1] | CODEOWNERS 문법 오류·크기 제한·권한 부족 시 통제 실패 가능성 | B2-2 승인 및 대상 브랜치 코드 소유자 설정 | GitHub 오류 목록·파일 크기·각 소유자 쓰기 권한 및 보호 경로 리뷰 요청 대조<br>회귀·확인: 승인된 합성 문법·권한 음성 사례와 실제 대상 브랜치 리뷰 요청 확인 | C06 원본 및 PM 판정 대조. 후속 검증 대기 | REWORK | B2-3 완료 전 필수. PR #10 병합 비차단 |
| **QA06-002** · G1-B2-4 | P12-A02·C06 원본 / 6c1c854 | P3/P1 | Codex·Owner / Claude·PM | [#1][i1] | 승인 교착 시 긴급 복구 절차 부재 | B2-3 유효 승인 경로와 Owner의 별도 복구 정책 승인 | 유효 승인 경로·긴급 권한 주체·사용 조건 및 대상 SHA·시각·사유 기록, 사후 검토와 보호 복원 확인<br>회귀·확인: 승인된 모의 교착·복원 시나리오 | PM 판정 및 Owner 승인 기록. 복구 검증 미수행 | REWORK | 강제 설정 이전 필수. PR #10 병합 비차단 |
| **QA06-003** · G1-B2-2 | P12-A02·C06 원본 / 6c1c854 | P3/P2 | Codex / Claude·PM | [#1][i1] | 관리대장, AGENTS.md, .gitignore 및 .github/pull_request_template.md 보호 범위 점검 | B2-2 승인 및 보호 경로 초안 | 네 경로를 보호 후보에 포함하고 제외 시 사유·위험·PM 승인 기록<br>회귀·확인: 기준 브랜치 일치 규칙과 리뷰 요청 범위 대조 | B2-2 후보의 .github/CODEOWNERS에 네 경로 포함. 실제 플랫폼 리뷰 요청 검증은 후속 | REWORK | B2-2 검토. PR #10 병합 비차단 |
| **QA06-004** · G1-C | P12-A02·C06 원본 / 6c1c854 · C05 원본 2f8449f | P3/P3 | Codex·PM / Claude | [#1][i1] | Claude Review 05 보고서·재현 ZIP 지문과 대상 Tree를 공식 대장에 기록 | 보존 원본 및 PM 제공 지문 확보 | 원본 SHA-256 두 값·대상 Tree 및 ZIP CRC 대조 후 Claude 증분 확인과 PM 종결 판정<br>회귀·확인: 로컬 git Tree 및 원본 해시 재계산 | C06-A02 독립 문서 PASS·PM13-07 종결·Owner 리뷰 6323324424 및 PR #10 병합. 아래 종결 근거 참조 | PASS | C05 증빙 전사 범위 종결. 실제 독립 실행 조건은 QA04-008과 G1-C 참조 |
| **QA06-O-1** · G1-B2-2 | P12-A02·C06 원본 / 6c1c854 | 관찰/P3 | Codex / Claude·PM | [#1][i1] | 정확 경로의 CODEOWNERS Git 모드 100755 허용 | B2-2 구현 범위 승인 | 100644 제한 필요성·호환성 판단 및 채택 여부 기록<br>회귀·확인: 결정된 파일 모드 계약의 양성·음성 사례 | C06 관찰 및 C07 Git 객체 모드 시험. PM14-08의 기존 일반 Blob 모드 유지 결정 | PASS | 정책 결정 범위 한정. 후보 CODEOWNERS는 100644 |
| **QA06-O-2** · G1-B3 | P12-A02·C06 원본 / 6c1c854 | 관찰/P3 | Codex / Claude·PM | [#1][i1] | Git 저장소를 사용하는 자동 통합 회귀 보강 후보 | B3 범위 승인 | 실제 로컬 Git 저장소 양성·음성 자동 시험의 추가 여부 및 근거 기록<br>회귀·확인: 승인된 경로와 차단 경로의 저장소 검사 결과 대조 | C06 원본에서 관찰 확인. 독립 재검증 대기 | REWORK | 개선 후보. PR 병합·운영 활성화 비차단 |

| **QA06-A01-001** · G1-B2-1 | C06 Addendum 01·P12-A03 / eeff0c1 | P3/P2 | Codex / Claude·PM | [#1][i1] | C05 보고서 SHA-256 전사 누락 | C05 원본과 실제 계산 출력 확보 | 64자리 형식, 실제 일치, Commit·Tree 및 부정확한 지문에서 병합 보류 확인<br>회귀·확인: 원본 계산값과 관리대장 지문 정확 일치 | C06-A02 독립 문서 PASS·PM13-07 종결·Owner 리뷰 6323324424 및 PR #10 병합. 아래 종결 근거 참조 | PASS | C05 지문 문서 정정 종결. 후속 지문 불일치 시 종결·병합 보류 |
| **QA06-A01-002** · G1-C | C06 Addendum 01·P12-A03 / eeff0c1 | P2/P1 | Owner·GPT PM·Codex·Claude / 지정 독립 검토자·PM | [#1][i1] | 독립 실행 환경의 해소 책임 오지정 | Owner 권한 및 독립 실행 가용성 판단 | 환경 승인·선정·자료 준비·독립 실행을 분리한다<br>회귀·확인: 관련 행·G1-C·활성화 기준에서 담당과 재개 조건 대조 | C06-A02 독립 문서 PASS·PM13-07 종결·Owner 리뷰 6323324424 및 PR #10 병합. 아래 종결 근거 참조 | PASS | 책임·환경 재개 경로 문서 종결. 실제 독립 Gitleaks와 전체 잠금 회귀 및 활성화는 BLOCKED |
| **QA06-A01-003** · G4 | C06 Addendum 01·P12-A03 / eeff0c1 | P3/P2 | Owner·Codex / Claude·PM | [#6][i6] · [#7][i7] | REC-01 복구 시도 종료·재개 경로 공백 | 원본 증빙 또는 Owner 복구 시도 종료 승인 | BLOCKED·복구 불가·유실 UNKNOWN·별도 REC-02·원본 발견 후 재개 구분<br>회귀·확인: 처분 경로와 기존 Dataset ID·시각 제약 대조 | C06-A02 독립 문서 PASS·PM13-07 종결·Owner 리뷰 6323324424 및 PR #10 병합. 아래 종결 근거 참조 | PASS | 복구 종료·재개 정책의 문서 종결. REC-01 복구는 BLOCKED, REC-02는 별도 승인 |
| **QA06-A01-004** · G0/G1 | C06 Addendum 01·P12-A03 / eeff0c1 | P3/P3 | Codex / Claude·PM | [#1][i1] | 종결 절차가 독립 검증 주체를 Claude로 고정 | 기존 행의 수행·검토 범위 대조 | 행별 주체를 적용하고 기술 항목의 자기 검증·Owner 단독 승인 방지<br>회귀·확인: Claude 수행 행과 PM·Owner 검토 행 역할 확인 | C06-A02 독립 문서 PASS·PM13-07 종결·Owner 리뷰 6323324424 및 PR #10 병합. 아래 종결 근거 참조 | PASS | 독립 검증 원칙의 문서 종결. Claude 미검토 소스는 QA06-A02-002, 실제 적격 검토는 별도 |
| **QA06-A01-005** · G1-C | C06 Addendum 01·P12-A03 / eeff0c1 | P3/P3 | Codex·PM / Claude | [#1][i1] | C06 및 C06 Addendum 01 원본 지문 미등록 | 전달된 원본 4개 및 공식 후보 Commit 확보 | 원본 SHA-256·ZIP CRC·Commit·Tree 대조<br>회귀·확인: 계산 출력과 등록값 일치 | C06-A02 독립 문서 PASS·PM13-07 종결·Owner 리뷰 6323324424 및 PR #10 병합. 아래 종결 근거 참조 | PASS | C06 원본 증빙 등록의 문서 종결. 실제 Gitleaks 독립 실행 및 운영 활성화는 BLOCKED |

| **QA06-A02-001** · G1-C | C06-A02·PM13-08 / 87db630 | P3/P2 | Owner·GPT PM·Codex·Claude / 별도 적격 기술 검토자·PM 증빙 대조 | [#1][i1] | 전체 잠금 독립 재현의 버전 일치 기준 누락 | 승인된 독립 환경·잠금 자료 및 필요한 별도 검토자 확보 | 원행의 후보 SHA·Python·uv.lock, 설치 목록·Gitleaks 버전·해시·Chromium 등 도구 증빙 및 소스별 수집·실행 일치 확인<br>회귀·확인: 전체 시험·실제 Gitleaks·E2E 및 적격 검토자 재검증 | 문서 기준 복원. 독립 전체 실행 미확보 | REWORK | 운영 활성화 선행. 전체 잠금 독립 재현 BLOCKED |
| **QA06-A02-002** · 공통/G1-C | C06-A02·PM13-09 / 87db630 | P3/P3 | Claude·GPT PM / 별도 적격 기술 검토자·PM 증빙 대조 | [#1][i1] · [#3][i3] | 미검토 소스의 기술 감사와 검증 주체 불명확 | PM 범위 선정, 필요한 Owner 접근 승인 및 독립 기술 재검증 전 적격 검토자 지정 | Claude 기술 감사, PM 거버넌스·증빙 대조 및 별도 재검증 결과의 분리<br>회귀·확인: 대상 목록·동일 SHA 실행·재검증 증빙 | 역할 정정. 실행 증빙 대기 | REWORK | 전체 소스 독립 QA UNKNOWN 유지 |

| **QA07-001** · G1-B2-3A/B/G1-C | C07·PM14 / 8e53de5 | P2/P1 | Codex / Claude | [#1][i1] | CI 실행과 시험 초기화에 영향을 주는 로컬 경로의 코드 소유권 누락 | 승인된 보호 범위, GPT PM 범위 검토 및 Owner의 별도 운영 권한 승인 | 기존 19개·추가 실행 경로·시험 초기화의 리뷰 범위 보존. 별도 실행 경계는 QA03-A01과 G1-B3/G1-C에서 추적<br>회귀·확인: 합성 경로 매핑·정책 불변·B2-3B GitHub 실제 리뷰 요청 | C07 잠재 위험. B2-3A 규칙 보완 및 합성 검증 범위이며 독립 검토·플랫폼 확인 대기 | REWORK | B2-4 강제 전 해소. QA03-A01·검사기 자체 변경 통제·MISSING-A1·QA06-001·QA04-008 관련 범위와 연결 |

| **QA08-001** · G1-B2-3A/G1-B3/G1-C | C08·PM15 / e43fb34 | P2/P1 | Codex / Claude | [#1][i1] | 회귀 시험 실행 경로와 실행 증빙의 신뢰 공백 | GPT PM 설계 승인, 승인된 독립 실행 경계 및 기준 시험 목록 | 보호 경로 보완 외에 실행기·후보 분리, 필수 시험 ID 및 실제 실행·허용 SKIP·환경·SHA·증빙 일치 확인<br>회귀·확인: 합성 경로 매핑, 누락·오류·증빙 불일치 실패, 독립 전체 회귀 | C08 독립 발견. 루트 Python 경로 보완과 실행 격리 설계를 제출한다. 실제 구조 검증은 후속 | REWORK | B2-4·관련 운영 활성화 전 해소. QA07-001 하위 위험이며 QA03-A01·검사기 자체 변경 통제·MISSING-A1·QA04-008 관련 |
| **QA08-002** · G1-B2-3A/G3 | C08·PM15 / e43fb34 | P3/P2 | Codex·Owner / Claude | [#1][i1] · [#6][i6] | 대소문자 계약과 로컬 매칭 환경 차이, Windows 작업 사본 경로 충돌 가능성 | GitHub 문법 및 Linux 하네스 대조, Windows 실측은 Owner의 G3 환경 승인 | 명시적 대소문자 설정의 양성·음성 시험 및 Git Tree·작업 사본 충돌 정책 검증<br>회귀·확인: Linux 설정 두 경우, 승인된 Windows 배포 전 충돌 검증 | 하네스 보강과 방어 설계 범위. Windows 실측 영향 UNKNOWN | REWORK | Windows 운영 적격성은 G3. 실제 공개 경로 정책 변경은 별도 승인 |

## 데이터·백테스트와 Forward

| 관리 ID · 대상 Gate | 발견 출처 · 기준 SHA | Claude 원문 → 최신 / PM 등급 | 담당 / 독립 검증 | Issue | 결함 또는 요구사항 | 필수 선행 조건 | 수용 기준 / 필수 회귀 | 확보 증빙 | 상태 | 다음 작업 차단 / 잔여 위험·Owner 승인 |
|---|---|---|---|---|---|---|---|---|---|---|
| **QA02-003** · G2 | C02·C03 / bff886d | P2/P1 | Muse / Claude | [#4][i4] · [#5][i5] | 표준 세션과 날짜별 공식 근거 혼용 | 공식 KRX 근거 수집 | 근거·적용일·특별장 구분, 미확인 차단<br>회귀·확인: 일반·특별·미확인일 가용성 회귀 | Archive 정적 확인, 개별 공식 증빙 부족 | REWORK | Archive 코드 통합은 G1-E 범위에 한해 판단, 실제 조회·수집은 G4 별도 승인<br>코드 위험 수용으로 공식 달력 신뢰 승인을 대체할 수 없음 |
| **QA02-004** · G2 | C02·C03 / bff886d | P2/P1 | Muse / Claude | [#4][i4] · [#7][i7] | 파생 전 원천 1분봉 보존 불명 | 소스·가격 단위 계약 | 원천 지문·기간·checkpoint와 파생 소스를 분리한다. 집계 규칙 변경 시 source version도 변경한다<br>회귀·확인: 원천 재집계와 규칙 변경 전후 소스 버전·checkpoint 분리 | Archive는 1분 입력 후 파생 반환, 별도 원천 보존 미확인 | REWORK | 재구축 확대<br>Private 저장 승인 |
| **QA02-005** · G2 | C02·C03 / bff886d | P2/P1 | Muse / Claude | [#4][i4] · [#5][i5] · [#7][i7] | 분봉 존재 기반 완전성 | QA02-003/004 | 예상·유효·누락·중복·무거래를 세션별 구분<br>회귀·확인: 결측·특별일·불완전 집계 | 합성 및 과거 간격 보고, 완전성 계약 공백 | REWORK | 스냅샷·실데이터 확대<br>품질 한계 기록 |
| **QA03-B01** · G5 | C03·P06 / 5864b18·bff886d | P2/P1 | Codex / Claude | [#3][i3] · [#5][i5] · [#7][i7] | 가용성 미확인 시가가 체결 프록시로 사용 | 공식 체결 프록시 및 시점 계약 승인 | 허용 여부·출처·사용 집계와 성과 차단 결정<br>회귀·확인: 가용·미확인·정정 입력 혼합 | Codex 합성 재현, 캐시 전부 미확인 시 거래 0건 | REWORK | 공식 체결·성과<br>DR-3은 같은 결함의 별칭, 소급 생성 금지 |
| **QA03-B02** · G2 | C03·P06 / 5864b18·bff886d | P2/P1 | Muse·Codex / Claude | [#4][i4] · [#5][i5] | 키움 봉 시작·종료 라벨 규약 | 라벨 검증 계약 및 Owner 표본 승인 | 오표기 차단, 복수 종목·시장·특별일 근거<br>회귀·확인: 종료 라벨·특별 세션·1→5분 교차 대조 | 문서의 한 종목·하루 표본, 합성 오표기 재현 | REWORK | 신규 종목·특별일 실측<br>DR-1은 같은 결함의 별칭. 승인 전 실제 호출 보류 |
| **QA03-B03** · G5 | C03 / bff886d | P3/P2 | Codex·Wilson / Claude | [#3][i3] · [#5][i5] | 3/5분 식별과 전략 의미 | 봉 단위 계약 | 간격·파라미터가 실행 식별자에 반영<br>회귀·확인: 3/5분 분 기준 경계 및 지문 차이 | C03 의미 확인, 동일 식별자 잔여 | REWORK | 전략 간 직접 비교<br>전략 변경은 별도 승인 |
| **QA03-B04** · G5 | C03·P06 / bff886d | P3/P1 | Codex / Claude | [#3][i3] · [#5][i5] | 미실행 성과가 0%처럼 표시 | 성과 출력 계약 | not_run과 0% 성과 구별 및 소비자 호환<br>회귀·확인: JSON·대시보드·구버전 입력 | C03 정적·실행 근거 | REWORK | 공식 성과 표시<br>ENG-R04 미해결 성과 억제와 관련. QA02-009a 미확인 소비자 포함 |
| **QA03-B05** · G5 | C03·P06 / 5864b18 | P3/P1 | Codex / Claude | [#3][i3] | 다종목 회귀 부족 | 승인된 동시 신호·현금 부족 정책의 실행 경로 | 동시 신호·현금 부족·공용 자본 보존<br>회귀·확인: 다종목 동일 시각 주문 | 저수준 경로 존재, 저장소 전용 회귀 공백 | REWORK | 포트폴리오 승인<br>ENG-R12/R13, MISSING-B2 개발 후 다종목 회귀 |
| **QA03-B06** · G2/G5 | C03·P06 / bff886d | P3/P1 | Muse·Codex / Claude | [#3][i3] · [#4][i4] · [#5][i5] | 캐시 명부 cutoff 및 충돌 검사 | Historical Universe 계약 | 지연 정정·충돌·누락일·ISIN 처리 명시<br>회귀·확인: cutoff/명부 두 건/누락일 회귀 | C03 정적 확인, replay는 cutoff 적용 | REWORK | 과거 전략의 공식 평가<br>사후 입력 사용 제한 |
| **MISSING-B1** · G5 | C03 / 5864b18 | —/P1 | Codex·Wilson / Claude | [#3][i3] · [#5][i5] | 세금·호가 단위·최소 수수료 | 비용 정책·시장 규정 | 비용 전후 수익과 수수료·세금·슬리피지 구분<br>회귀·확인: 비용 경계·평탄 왕복·시장별 모델 | 기존 rate 기반 비용만 | MISSING | 비용 후 성과<br>Owner 실운영 승인 별도 |
| **MISSING-B2** · G5 | C03 / 5864b18 | —/P1 | Codex / Claude | [#3][i3] | 공용 자본 포트폴리오 경로 | 공용 자본과 주문 우선순위의 설계 승인 | 현금·동시 보유·랭킹·비용·성과 집계<br>회귀·확인: 공용 자본 및 다중 신호 E2E | 개별 종목 드라이버, 저수준 모델 일부 | MISSING | 포트폴리오 성과<br>공용 경로 구현 단계. ENG-R12는 요구사항 연결, ENG-R13·QA03-B05는 이후 검증 |
| **MISSING-B3** · G7 | C03 / bff886d | —/P1 | Muse·Codex / Claude | [#3][i3] · [#4][i4] · [#5][i5] · [#7][i7] | 파생 3분봉 관측 replay | DATA-02·G2·실제 관측 증거 | 동시점 cutoff, 영수증, 소스·Dataset ID의 3분 경로<br>회귀·확인: 정상·지연·정정·동결 replay | 기존 5분 관측 경로, 3분 replay 미구현 | MISSING | 3분 Forward·성과<br>과거 증거 소급 금지 |
| **DR-1** · G2 | C02→C03 / 5864b18·bff886d | 높음 → P2(QA03-B02)/P1 | Muse / Claude | [#4][i4] · [#5][i5] | 응답 봉 라벨 위험 | 라벨 검증 계약 및 Owner 표본 승인 | 봉 레이블 검증과 근거 확보<br>회귀·확인: QA03-B02 참조 | 부분 공급처 표본 및 합성 | REWORK | 실측 확대<br>QA03-B02의 별칭. 기존 공급처 표본 증거 공유 |
| **DR-2** · G5 | C02→C03 / bff886d | 높음 → P3(QA03-B03)/P2 | Codex / Claude | [#3][i3] · [#5][i5] | 3/5분 파라미터 의미 | 봉 단위 계약 승인 | 분·세션 의미 및 출력을 구분<br>회귀·확인: QA03-B03 참조 | C03 의미 확인 | REWORK | 전략 비교<br>QA03-B03의 별칭. 기존 분 기준 의미 확인은 증빙으로 유지 |
| **DR-3** · G5 | C02→C03 / 5864b18 | 높음 → P2(QA03-B01)/P1 | Codex / Claude | [#3][i3] · [#5][i5] · [#7][i7] | 가용성 없는 시가 사용 위험 | 공식 체결 프록시 및 시점 계약 승인 | 프록시 출처 정책 고정<br>회귀·확인: QA03-B01 참조 | C03·Codex 합성 확인 | REWORK | 공식 성과<br>QA03-B01의 별칭. 소급 생성 금지 |
| **ENG-R01** · G5 | P02·C03 / 5864b18·bff886d | —/— | Codex / Claude | [#3][i3] | 미래 정보 없이 순차 처리 | 동일 시점의 입력 계약 | 미래 삭제·수정에도 과거 결정 유지<br>회귀·확인: 가용 시간·미래 변경 속성 시험 | 기존 엔진 회귀 및 C03 1000 시드 합성 | CONDITIONAL PASS | 실측 성과<br>속성 시험 검출력 한계 |
| **ENG-R02** · G5 | P02 / 5864b18 | —/— | Codex / Claude | [#3][i3] | 다음 거래일 미체결 | ENG-R06 | 봉 없음·거래량 0·호가 제한을 구분<br>회귀·확인: 다음 개장 개별 거절 시험 | 기존 다음 거래일과 일부 거절 경로 구현 | CONDITIONAL PASS | 실제 체결 승인<br>호가 제한 모델 별도 |
| **ENG-R03** · G5 | P02 / 5864b18 | —/— | Codex·Muse / Claude | [#3][i3] · [#5][i5] | 거래정지·결측의 구분 | QA02-005 | 정지·무체결·공급처 결측 사유 분리<br>회귀·확인: 정지·결측·무거래 이력 | CP 범위: 봉 없음·0 거래량 프록시와 기존 회귀. 0 거래량과 봉 없음만 프록시 처리 | CONDITIONAL PASS | 운영 체결 검증<br>공식 정지 증거 필요 |
| **ENG-R04** · G5 | P02·C03 / 5864b18·bff886d | —/— | Codex / Claude | [#3][i3] · [#5][i5] | 미해결 청산과 성과 억제 | 출력 계약 | 미해결 포지션 보존, 성과 차단 표시<br>회귀·확인: 0·29·30건, 예정 청산 결측 | CP 범위: 미해결 보존 및 Archive 성과 null 회귀. Archive 지표 null 회귀, 공식 반영 대기 | CONDITIONAL PASS | 공식 완전 성과<br>QA03-B04 미실행 출력은 관련 개선, Archive 반영 승인 필요 |
| **ENG-R05** · G5 | P02–P03 / 5864b18 | —/— | Codex / Claude | [#3][i3] | 상하한가·상장폐지 체결 | 시장 규정·거래 사건 데이터 | 시장 규정에 근거한 가격 제한·정리매매의 모형과 보수 가정 승인 후 시나리오 일치<br>회귀·확인: 한도·정지·상폐. 허용 체결 가정 미정이면 PASS 보류 | 명부 사건은 존재, 체결 모델 없음 | MISSING | 운영 체결<br>비용·체결 정책 승인 |
| **ENG-R06** · G2/G5 | P02·C03 / bff886d | —/P1 | Muse·Codex / Claude | [#3][i3] · [#4][i4] · [#5][i5] | 공식 거래일 적용 | QA02-003 | 일자별 근거와 미확인 차단<br>회귀·확인: 특별일·캘린더 범위 밖 | 코드 및 합성 회귀, C03 근거 개별성 지적 | CONDITIONAL PASS | 실제 거래 세션<br>공식 달력 확보 |
| **ENG-R07** · G2/G5 | P02·C03 / bff886d | —/P1 | Muse·Codex / Claude | [#3][i3] · [#4][i4] · [#5][i5] | Historical Universe와 ISIN | QA03-B06 | 날짜·cutoff·식별자 일관성<br>회귀·확인: ticker 변경·중복·정정 명부 | CP 범위: 날짜별 명부·ticker/ISIN 및 기존 회귀. ID 변경 회귀와 Archive 중복 검사, 캐시 cutoff 미충족 | CONDITIONAL PASS | 실데이터 성과<br>정정 시 새 입력 지문 |
| **ENG-R08** · G5/G7 | P02 / 5864b18 | —/— | Codex / Claude | [#3][i3] · [#5][i5] | Point-in-time 입력 | 영수증·Dataset | cutoff 전 수신·정정만 사용<br>회귀·확인: 지연 명부·정정 봉 제외 | 관측 replay 회귀 통과, 전체 영수증 미확보 | CONDITIONAL PASS | 성과·Forward 승인<br>소급 금지 |
| **ENG-R09** · G5/G7 | P02·C03 / 5864b18 | —/P1 | Codex·Muse / Claude | [#3][i3] · [#5][i5] · [#7][i7] | available_at 검증 | QA03-B01·MISSING-B3 | 신호·체결 출처·실제 관측 시각 검증<br>회귀·확인: 가용성 미확인과 관측/정정 replay | CP 범위: 신호의 available_at 필터·기존 회귀. 기존 신호 가용성 필터, 체결 프록시 공백 | CONDITIONAL PASS | 공식 성과<br>과거 관측값 추정 금지 |
| **ENG-R10** · G5 | P02–P03 / 5864b18 | —/P1 | Codex / Claude | [#3][i3] · [#5][i5] | 총수익률과 순수익률 출력 분리 | MISSING-B1 | 거래·전략 모두 비용 전후 수익 표시<br>회귀·확인: 평탄 왕복·비용 분리 | 연구 라벨 일부 존재, 공식 성과 쌍 없음 | MISSING | 비용 후 성과<br>계약 버전 검토 |
| **ENG-R11** · G5 | P02 / 5864b18 | —/P1 | Codex / Claude | [#3][i3] · [#5][i5] | 수수료·슬리피지 분리 | 실제 시장 비용 근거 | 별도 가정과 체결별 비용 보존<br>회귀·확인: 매수·매도 adverse slippage | 기존 분리 회귀, 실제 세금·유동성 검증 없음 | CONDITIONAL PASS | 운영 비용 평가<br>MISSING-B1 추가 |
| **ENG-R12** · G5 | P02–P03·C03 / 5864b18 | —/P1 | Codex / Claude | [#3][i3] | 공통 자본 포트폴리오 | 공용 자본과 주문 우선순위 설계 승인 | 현금 제약과 공용 리스크 포함<br>회귀·확인: TOP-N 자본 보존 | 저수준 캐시 구조만, 공식 드라이버 없음 | MISSING | 포트폴리오 성과<br>MISSING-B2와 동일 실행 경로를 추적. 별도 구현 승인은 유지 |
| **ENG-R13** · G5 | P02–P03·C03 / 5864b18 | —/P1 | Codex / Claude | [#3][i3] | 동시 신호·자본 부족 정책 | 공용 자본 실행 경로의 최소 기능 완료 | 우선순위·거절·현금 보존 증명<br>회귀·확인: 동시 주문·부족 자본 회귀 | 저수준 ticker 정렬, 전용 회귀 부족 | REWORK | 공유 자본 운영<br>QA03-B05는 이 정책 구현 이후의 다종목 회귀 |
| **DATA-01** · G2/G4 | P02·P04·MUSE / 5864b18 | —/P0 | Muse·Codex / Claude | [#4][i4] · [#7][i7] | 인증 adapter 및 오류 분류 | 승인된 환경과 AUTH-01 | 성공·거절·일시 오류·비노출 구분<br>회귀·확인: 모의 HTTP·redaction, 승인 표본 | 모의 준비 가능, KIS·KRX 표본, 키움·DART 차단 | CONDITIONAL PASS | 키움·DART 실측<br>Secret 이동은 별도 승인 |
| **DATA-02** · G2 | P02·C03 / bff886d | —/P0 | Muse·Codex / Claude | [#4][i4] · [#5][i5] · [#7][i7] | 파생 3분봉·5분 호환 | QA02-003~005·B02 | 저장·소스 분리·동시점 품질 검증<br>회귀·확인: 모의 collector→DB→snapshot→backtest | Archive E2E 합성 통과, 실측 차단 | CONDITIONAL PASS | 실측 확대<br>Owner 인증·수집 승인 |
| **DATA-03** · G2 | P02·P04·MUSE / bff886d | —/P1 | Muse·Codex / Claude | [#4][i4] · [#7][i7] | 100종목 명부·가격·감사 | REC-01 또는 승인 신규 Dataset | 종목별 기간·분모·실패 분류와 manifest 검증<br>회귀·확인: 합성 누락·명부·checkpoint | 기존 확대 수치는 운영 증빙 미확보 | CONDITIONAL PASS | 100종목 실측<br>승인된 단계별 확대 |
| **Forward 동결과 모의투자** · G7 | P02·P05 / 5864b18·bff886d | —/— | Codex·Wilson / Claude | [#3][i3] · [#5][i5] · [#7][i7] | 검증된 관측으로 진입 전 결정 동결 | G2–G6, MISSING-B3 | input cutoff·frozen_at·fingerprint 불변, 별도 모의 영수증<br>회귀·확인: 사후 입력·결정 변경 차단 | CP 범위: 기존 관측·결정 동결 합성 테스트. 기존 관측·동결 회귀, 운영 모의 증빙 없음 | CONDITIONAL PASS | 모의투자 운영<br>Owner 모의 범위 승인 |
| **실전 운영 승인** · G8 | P08 / 360fb39 | —/— | Owner·Codex / PM·Claude | [#3][i3] · [#6][i6] · [#7][i7] | 실전 전 종합 품질·위험 승인 | 운영·성과·Forward Gate 승인 | Owner 서면 승인과 중단·복구 증빙<br>회귀·확인: 승인된 모의 장애·위험 한도 검증 | 실행 증빙 없음 | BLOCKED | 실전 운영<br>Owner 별도 승인 |

## Windows 운영·복구와 재구축

| 관리 ID · 대상 Gate | 발견 출처 · 기준 SHA | Claude 원문 → 최신 / PM 등급 | 담당 / 독립 검증 | Issue | 결함 또는 요구사항 | 필수 선행 조건 | 수용 기준 / 필수 회귀 | 확보 증빙 | 상태 | 다음 작업 차단 / 잔여 위험·Owner 승인 |
|---|---|---|---|---|---|---|---|---|---|---|
| **OPS-01** · G3 | P04–P07·WIN / 운영 SHA 미확인 | —/— | Codex·Owner / Claude | [#6][i6] | 영속성 및 장애 복구 | 운영 대상·증빙 계획 | OPS-QA-01~10 및 전환 승인 충족<br>회귀·확인: 운영 스키마·재부팅·예약 복원 스위트 | CP 범위: 운영 기준 수립과 로컬 합성. 로컬 합성·재부팅·로그인 예약만 통과 | CONDITIONAL PASS | 운영·대규모 수집<br>Owner 운영 환경 승인 |
| **OPS-QA-01** · G3 | OPS·P05 / 드릴 SHA 미확인 | —/P1 | Codex·Owner / Claude | [#6][i6] | 볼륨 식별·장애 영역 분리 | 승인 독립 위치 | 새 세션 원본 검증과 별도 영역 복원<br>회귀·확인: 별도 장치 복구·동일 볼륨 구별 | 같은 D:의 격리 복원 증빙만 | BLOCKED | 독립 복원·REC-02<br>독립 백업과 QA02-007 관련. Owner 저장 위치 |
| **OPS-QA-02** · G3 | OPS·C02 / 운영 SHA 미확인 | —/— | Codex·Muse / Claude | [#6][i6] | 운영 DB 단일 writer | 운영 프로세스 목록 | 수집·관측·스냅샷 간 쓰기 충돌 차단<br>회귀·확인: 경합 프로세스 동시 실행 | 합성 SQLite 2번째 writer 거절, 운영 DuckDB 미검증 | REWORK | 운영 수집<br>DR-4 |
| **OPS-QA-03** · G3 | OPS·WIN / 운영 SHA 미확인 | —/— | Codex·Owner / Claude | [#6][i6] | 강제 종료·재부팅 복구 | 격리 운영 스키마 | checkpoint 재생에서 중복·누락 0<br>회귀·확인: 강제 종료 전후·재부팅 | CP 범위: 정상 재부팅 후 기존 합성 데이터 읽기만 확인. 강제 종료·checkpoint 복구 미검증. Windows 정상 재부팅 후 읽기만 확인 | CONDITIONAL PASS | 장애 복구 승인<br>운영 경로 승인 |
| **OPS-QA-04** · G3 | OPS·C02 / 드릴 SHA 미확인 | —/P1 | Codex / Claude | [#6][i6] | 백업 쓰기 내구성과 원자 확정 | 백업 경계·파일시스템 정의 | 확정 전후 강제 중단에서 완전한 백업만 노출<br>회귀·확인: 파일·manifest·디렉터리 flush 및 중단 시험 | 동일 이름 수준 원자성, 영속 flush 미확인 | REWORK | 운영 백업<br>QA02-006 |
| **OPS-QA-05** · G3 | OPS·C02 / 드릴 SHA 미확인 | —/— | Codex / Claude | [#6][i6] | 대용량 합성 부하 | 예상 규모·디스크·시간 예산 | 대표량의 시간·메모리·디스크 기준 통과<br>회귀·확인: 대량 적재·스냅샷·복원<br>목표·수치 미승인 상태에서는 PASS 보류 | 합성 3행 결과만 | UNKNOWN | 확대 운영 승인<br>Owner 용량·예산 확정 |
| **OPS-QA-06** · G3 | OPS·C02 / 운영 SHA 미확인 | —/— | Codex·Muse / Claude | [#6][i6] | 실제 운영 스키마형 복원 | 버전 고정 스키마와 합성 자료 | 복원 후 manifest·인덱스·원장·행 불변식, snapshot verify 통과<br>회귀·확인: 운영 스키마 합성 및 검증 명령 | 기존 합성 소형 DB만 | REWORK | 운영 복원<br>실데이터 접근 승인 별도 |
| **OPS-QA-07** · G3 | OPS / 운영 SHA 미확인 | —/— | Codex·Owner / Claude | [#6][i6] | 백업 암호화·접근 제어 | 승인 저장 위치·계정 | 최소 권한과 허용/거절 및 복구 권한 확인<br>회귀·확인: 읽기·복원 allow/deny 및 암호화 | 운영 대상 증빙 없음 | UNKNOWN | 운영 백업 사용<br>Owner ACL·키 관리 승인 |
| **OPS-QA-08** · G3 | OPS·WIN / 운영 SHA 미확인 | —/— | Codex·Owner / Claude | [#6][i6] | 무인 예약·영수증·실패 알림 | 운영 계정·저장 경로 | 로그아웃·재부팅·누락·실패·알림에 영수증 생성<br>회귀·확인: 일회성 대비 무인 반복 실패 시나리오 | CP 범위: 로그인 상태의 일회성 예약과 영수증만 검증. 무인 반복 및 경보 미검증. 로그인 일회성 성공, 무인과 경보 미확인 | CONDITIONAL PASS | 무인 운영<br>알림 채널 승인 |
| **OPS-QA-09** · G3 | OPS·C02 / 운영 SHA 미확인 | —/— | Codex / Claude | [#6][i6] | 코드·실행 환경 지문 연결 | 공식 배포 및 영수증 규격 | SHA·환경/볼륨·런타임 버전과 자료 지문 결합<br>회귀·확인: 합성 영수증 비교·변조 검증 | 합성 데이터 지문 있음, 환경 연결 부족 | REWORK | 운영 감사<br>식별정보는 민감값 제거 |
| **OPS-QA-10** · G3 | OPS·C02 / 운영 SHA 미확인 | —/— | Owner·Codex / Claude | [#6][i6] | 복구 시간·시점 관리 | Owner RPO/RTO 목표 승인 및 대표 규모 리허설 완료 | 복구 기준 이내 측정 및 영수증<br>회귀·확인: 중단 후 시간과 복구 데이터 지점 측정<br>목표·수치 미승인 상태에서는 PASS 보류 | 목표 및 측정 미확정 | BLOCKED | 복구 승인<br>DR-6 및 RPO/RTO 목표는 기준 확정 관련. DR-10·OPS-QA-05 리허설 후 복구 시간과 복구 시점 측정 |
| **QA02-006** · G3 | C02·P05 / 드릴 SHA 미확인 | P2/P1 | Codex / Claude | [#6][i6] | 백업 쓰기 내구성 | 백업 경계와 파일시스템 정의 | OS별 영속 기록과 원자 확정 입증<br>회귀·확인: 중단 후 불완전 백업 거부 | Claude의 정적·합성 근거 | REWORK | 운영 백업<br>OPS-QA-04의 별칭. 원자 확정과 쓰기 내구성 |
| **QA02-007** · G3 | C02·P05 / 드릴 SHA 미확인 | P2/P1 | Codex·Owner / Claude | [#6][i6] | 독립성·환경 식별 증거 공백 | OPS-QA-01/09 | 독립 복원과 볼륨·실행 영수증<br>회귀·확인: 같은 장치 및 잘못된 환경 판별 | 동일 드라이브만 검증 | BLOCKED | 독립 백업<br>OPS-QA-01/09 참조 |
| **QA02-008** · G3 | C02·P05 / 드릴 SHA 미확인 | P3/P2~P3 | Codex / Claude | [#6][i6] | 중단 잔여물·저널·권한·진단 보완 및 QA02-008a~i 처분표 연계 | OPS-QA-02/03/04/06/07/09 | 부분 산출물 격리, 저널·접근·영수증·진단 확인<br>회귀·확인: 강제 종료·readonly·권한·변조 | Claude 복합 검토, 운영 미적용 | REWORK | 운영 적격성<br>운영 우선순위별 처리 |
| **DR-4** · G3 | C02→C03 / 운영 SHA 미확인 | 중간/— | Codex / Claude | [#6][i6] | 운영 DuckDB 동시성 | 운영 writer 역할과 일정 파악 | 모든 writer 상호 배타<br>회귀·확인: OPS-QA-02 참조 | SQLite 드릴만 완료 | REWORK | 운영 DB 사용<br>OPS-QA-02의 별칭. 운영 DuckDB 시험 |
| **DR-5** · G3 | C02→C03 / 운영 SHA 미확인 | 중간/— | Codex / Claude | [#6][i6] | 엔진 버전 간 복원 | OPS-QA-06/09 | 버전과 스키마 지문 표기·복구<br>회귀·확인: 다른 승인 환경 복원 | 운영 이식성 증빙 없음 | UNKNOWN | 교차 환경 복원<br>버전 정책 승인 |
| **DR-6** · G3 | C02→C03 / 운영 SHA 미확인 | 중간/— | Owner·Codex / Claude | [#6][i6] | RPO/RTO 기준 부재 | Owner의 데이터 손실 한계·복구 시간 기준 결정 | 손실 범위·복구 시간 공식 승인 및 측정<br>회귀·확인: 장애 복구 시간·시점 측정 | 기준 미정 | BLOCKED | 복구 승인<br>RPO/RTO 목표와 같은 목표를 다루며 OPS-QA-10은 승인 뒤 측정 |
| **DR-7** · G4/G6 | C02→C03 / 운영 SHA 미확인 | 중간/— | Codex·Wilson / Claude | [#5][i5] · [#7][i7] | 재수집 데이터의 신호 적격성 | REC-02·시점 계약 | 과거 관측값 미생성, 연구 목적별 입력 구분<br>회귀·확인: available_at 부재 입력 차단 | 재구축 계획과 공개 거래 0건 | BLOCKED | 신호 연구 활용<br>동시점 영수증만 증거 |
| **DR-8** · G3 | C02→C03 / 운영 SHA 미확인 | 중간/— | Codex / Claude | [#6][i6] | 실제 스냅샷 복원 검증 부재 | OPS-QA-06 | 복원 후 snapshot verify와 ID 일치<br>회귀·확인: 합성 운영 스냅샷 복원 | 합성 드릴만 | REWORK | 운영 복원<br>OPS-QA-06 참조 |
| **DR-9** · G3 | C02→C03 / 운영 SHA 미확인 | 중간/— | Codex·Owner / Claude | [#6][i6] · [#7][i7] | 대상 볼륨 오류의 차단 부재 | OPS-QA-01/09 | 대상 지문 불일치에서 수집 중단<br>회귀·확인: 볼륨 누락·오연결 | Windows 기준 경로 존재, 운영 지문 미확인 | REWORK | 수집 전환<br>Owner 영속 위치 |
| **DR-10** · G3 | C02→C03 / 운영 SHA 미확인 | 중간/— | Codex / Claude | [#6][i6] | 규모 대비 시험 부족 | Owner 대표 규모·디스크·시간 시험 예산 승인 | 대표 규모와 복원 시간 측정<br>회귀·확인: 대용량 합성 리허설<br>목표·수치 미승인 상태에서는 PASS 보류 | 3행 드릴만 | UNKNOWN | 100종목 확대<br>OPS-QA-05 규모 리허설과 동일 범위. OPS-QA-10은 후속 복구 측정 |
| **독립 백업** · G3 | WIN·OPS / 운영 SHA 미확인 | —/P1 | Owner·Codex / Claude | [#6][i6] | 별도 장애 영역 승인 및 복원 | OPS-QA-01/04/07 | 독립 위치 복원 후 SHA·manifest 일치<br>회귀·확인: 독립 복원과 권한 거절 | 외장 위치 미확보, 같은 D: 로컬 백업 확인 | BLOCKED | 운영 전환<br>OPS-QA-01의 독립 복원 범위와 QA02-007을 참조. Owner 위치 지정 필요 |
| **공식 Windows 배포 검증** · G3 | WIN·P07 / 360fb39 기준, 설치 SHA 미확인 | —/— | Codex·Owner / Claude | [#6][i6] | 승인 SHA와 잠금 설치 | 배포 범위 승인 | Windows Unicode 경로에서 승인 SHA·lock 확인 및 smoke<br>회귀·확인: 체크아웃, uv sync --locked, 재부팅 smoke | Python·DuckDB 합성 실행 통과, 공식 배포 미수행 | BLOCKED | Windows 운영<br>Owner 배포 승인 |
| **RPO/RTO 목표** · G3 | OPS·C02 / 운영 SHA 미확인 | —/— | Owner·Codex / PM·Claude | [#6][i6] | 허용 손실 지점·복구 시간 | 운영 규모·수집 불가 자료 판단 | 수치·측정 절차·이탈 조치 승인<br>회귀·확인: 복구 지점 및 지속 시간 시험<br>목표·수치 미승인 상태에서는 PASS 보류 | 목표 미정 | BLOCKED | 운영 복구 승인<br>Owner 결정 |
| **무인 운영 및 실패 알림** · G3 | WIN·OPS / 운영 SHA 미확인 | —/— | Codex·Owner / Claude | [#6][i6] | 로그아웃 상태 반복 스케줄 및 경보 | 운영 계정·저장 경로 | 놓친 작업·실패 알림·영수증, 실제 운영 계정 설정<br>회귀·확인: 로그아웃·미실행·재부팅 후 동작 | CP 범위: OPS-QA-08의 제한된 일회성 예약 범위. 일회성 로그인 예약 확인 | CONDITIONAL PASS | 무인 운영 승인<br>OPS-QA-08의 별칭. Owner 알림 수신·계정 |
| **REC-01** · G4 | P03–P07·OPS / 기존 환경 SHA 미확인 | —/P0 | Owner·Codex / Claude | [#6][i6] · [#7][i7] | 기존 데이터 복구 | 원본 위치·백업 증빙 또는 Owner의 복구 시도 종료 결정. 위 장애 해소 경로 참조 | 원본 DB·영수증·manifest 해시 대조<br>회귀·확인: 읽기 전용 접근 및 복원 | 원본 접근 실패. 외부 백업 존재 UNKNOWN, 실제 데이터 유실 UNKNOWN | BLOCKED | 기존 데이터 사용 차단<br>새 증거 없이 같은 경로 검색 반복 금지. Owner 종료 승인 전 일정 미확정. 원본 발견 시 재개 및 REC-02 별도 승인 |
| **REC-02** · G4 | P04–P07·OPS / 신규 실행 SHA 미확인 | —/— | Codex·Muse / Claude | [#7][i7] | 단계별 재구축 | G3·API 인증·Owner 승인 | 1×1→4×1→4×20→4×승인기간→20→100. 단계별 신규 Dataset ID·커버리지·복원<br>회귀·확인: 각 단계 manifest·SHA·실제 영수증 검증 | 재구축 계획 확인, 수집 보류 | BLOCKED | 모든 신규 실데이터 확대<br>Owner 범위 승인, 소급 생성·기존 ID 재사용 금지 |
| **AUTH-01** · G4 | P02–P04 / 인증 실행 SHA 미확인 | —/P0 | Owner·Codex / Claude | [#4][i4] · [#7][i7] | API 인증 적격성 | 승인 설정·발신 정책 확인 | 공급처별 최소 승인 조회 및 증거 비노출<br>회귀·확인: 오류 분류·표본 및 비노출 회귀 | KIS·KRX 표본 성공, 키움 OAuth 실패·DART 미주입 | BLOCKED | 키움·DART 실측<br>Owner 설정 확인, 승인 없는 인증 재시도 금지 |

## 전략 연구와 공통 품질 관리

| 관리 ID · 대상 Gate | 발견 출처 · 기준 SHA | Claude 원문 → 최신 / PM 등급 | 담당 / 독립 검증 | Issue | 결함 또는 요구사항 | 필수 선행 조건 | 수용 기준 / 필수 회귀 | 확보 증빙 | 상태 | 다음 작업 차단 / 잔여 위험·Owner 승인 |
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
| **Claude 전체 잠금 의존성 재현** · 공통 | C03 / 5864b18·bff886d·be4da4a | —/— | Owner(환경·권한)·GPT PM(선정·검증 계획)·Codex(자료)·Claude(실행) / 공식 실행 증빙을 GPT PM 대조·지정 독립 기술 검토자 재검증 | [#1][i1] · [#3][i3] | 전체 환경에서 독립 CI 재현 | Owner 승인·PM 환경 선정·Codex 잠금 자료 준비, Claude 독립 환경 가용성과 별도 적격 기술 재검증 주체 확보. 미확보 시 재개 보류 | 동일 후보 SHA와 독립 환경 적격성, 승인 Python, uv.lock과 설치 패키지, 실제 Gitleaks 버전·검증 지문, Chromium과 요구 도구 버전·실행 증빙 일치<br>회귀·확인: 소스별 수집 ID·전체 실행 결과와 E2E 대조 및 별도 적격 기술 재검증 | ID 일치, 스텁 사용 및 일부 스킵, Codex 129/142는 별도 증빙 | BLOCKED | 전체 독립 재현 및 운영 신뢰 기준 활성화 BLOCKED<br>QA06-A02-001 및 QA04-008 참조 |
| **Claude 미검토 소스** · 공통 | C03 §12 / be4da4a·bff886d | —/— | Claude(기술 감사)·GPT PM(범위 선정) / GPT PM(증빙 대조)·별도 적격 기술 검토자(필요 시 독립 재검증) | [#1][i1] · [#3][i3] · [#4][i4] · [#5][i5] | 미검토 소스의 독립 검증 | PM 범위 선정 및 필요한 Owner 접근 승인. 독립 재검증이 필요한 기술 범위이면 실행 전에 별도 적격 검토자 지정 | 파일 목록·정적/실행 범위·이슈 기록, PM 증빙 대조 및 필요한 기술 재검증을 별도로 연결<br>회귀·확인: 미검토 adapter·연구·관측·감사·대시보드 테스트 | C03 소스 일부 검토, 전체는 UNKNOWN | UNKNOWN | 전체 소스 독립 QA 판정 대기<br>C03 §12와 QA06-A02-002 참조 |
| **Claude Review 01 원본** · 공통 | C01·C04·P08-A02 / 3af8ce6 | —/— | Claude / PM | [#1][i1] | 초기 검토의 정확한 원본 대조 | 원본 파일 식별과 PM 해시 대조 | QA01-001~006 원본 매핑과 누락 여부 확인<br>회귀·확인: 초기·후속 판정 대조 | Claude가 원본과 QA01-001~006을 대조. PM이 C04 기록과 원본 SHA-256 일치를 확인. 이 작업 공간에는 원본 미첨부 | PASS | 없음<br>PASS는 원본 식별과 검토 대상 범위. 당시 코드 QA는 BLOCKED |
| **ENV-DATA-01** · G3 | MUSE·P02 Addenda / 운영 SHA UNKNOWN | —/— | Muse·Owner / PM | [#6][i6] | Muse 운영 적합성과 개발 환경 구분 | 별도 운영 환경 증빙 | 개발 환경과 단독 수집·장기 저장을 별도 판정<br>회귀·확인: 지속성·인증·복원 검증 | CP 범위: 데이터 코드 개발 환경 판정만. PM 보고 개발 PASS, 단독 수집 FAIL, 장기 보존 BLOCKED | CONDITIONAL PASS | Muse를 장기 운영으로 채택<br>현 단기 역할 유지 |
| **OPS-MON-01** · 공통 | DUET·P05 / 실행 소스 SHA UNKNOWN | —/— | Duet / PM | [#1][i1] · [#6][i6] | 읽기 전용 감시 초기 도입 | Owner 승인 Routine·권한 | 정기 비교·전체 지문·실패 범위를 재현<br>회귀·확인: 수동 대비 첫 정기 실행 대조 | CP 범위: 초기 읽기 전용 도입과 수동 시험 보고. 활성·수동 실행 성공 보고, 상태 파일 실패 | CONDITIONAL PASS | 정기 감시 적격성<br>감시 설정 변경은 승인 범위에서 |
| **Duet 정기 실행** · 공통 | DUET·P05 / 실행 SHA UNKNOWN | —/— | Duet / PM | [#1][i1] · [#6][i6] | 매일 09:00 KST 정기 실행 증거 | 활성 Routine | 예정과 실제 실행 시각·결과·누락 기록<br>회귀·확인: 첫 정기 및 이후 반복 실행 대조 | 수동 성공 보고, 첫 정기 원본 없음 | UNKNOWN | 정기 PASS<br>실행 영수증 제출 |
| **Duet 직전 게시물 비교** · 공통 | DUET·P05 / 실행 SHA UNKNOWN | —/— | Duet / PM | [#1][i1] · [#6][i6] | 이전 보고의 SHA와 비교 | 직전 유효 게시물의 접근 권한 | 변경·무변경·이전 게시물 없음의 처리 확인<br>회귀·확인: 정기 실행 연속 두 건 대조 | 상태 파일 방식 실패, 후속 방식 미입증 | UNKNOWN | 감시 정확도 판정<br>비교 게시물 두 건 확보 |
| **Duet 전체 SHA 기록** · 공통 | DUET·P05 / 실행 SHA UNKNOWN | —/— | Duet / PM | [#1][i1] · [#6][i6] | main·develop·PR의 전체 지문 | 정기 보고 출력 계약 | 대상 ref·전체 SHA·관측 시각을 GitHub 값과 대조<br>회귀·확인: 축약/누락·ref 이동 검증 | 감시 범위 보고만 확인 | UNKNOWN | 변경 증명<br>공개 메타데이터만 기록 |
| **Duet CI·Issue 감시 제한** · 공통 | DUET·P05 / 실행 SHA UNKNOWN | —/— | Duet·PM / Owner | [#1][i1] · [#6][i6] | CI·Issue·보호 상세의 확인 경계 | PM 별도 공식 조회 | Duet 보고의 범위와 PM 확인 주체 기록<br>회귀·확인: 표본 보고와 PM API 결과 대조 | PM 지시에서 별도 담당 확인, 실제 정기 보고 미확보 | CONDITIONAL PASS | 자동 CI·Issue 감시 주장<br>권한 변경 별도 승인 |

## 추가 운영 요구사항

| 관리 ID · 대상 Gate | 발견 출처 · 기준 SHA | Claude 원문 → 최신 / PM 등급 | 담당 / 독립 검증 | Issue | 결함 또는 요구사항 | 필수 선행 조건 | 수용 기준 / 필수 회귀 | 확보 증빙 | 상태 | 다음 작업 차단 / 잔여 위험·Owner 승인 |
|---|---|---|---|---|---|---|---|---|---|---|
| **QA02-009b** · G2 | C02·C03·C04 / bff886d | P3/— | Muse·Codex / Claude | [#4][i4] · [#5][i5] | Phase 3 수집의 완료 거래 세션 검사 누락 | 날짜별 공식 거래일·시간 근거 | 진행 중 또는 미확인 세션을 수집 대상에서 제외하고 사유를 남긴다<br>회귀·확인: 장중·종료·특별장·미확인 fixture | C03에서 잠복 결함으로 판정. 수정·회귀 미수행 | REWORK | 신뢰할 수 있는 3분봉 입력<br>실제 데이터 수집 별도 승인 |
| **AUTH-REQ-01** · G4/G8 | C01 S-4·C04 / 3af8ce6 | —/— | Codex·Owner / Claude | [#4][i4] · [#7][i7] | 조회 API와 주문 API 권한 분리 | 공급처 권한·계정 모델 확인 | 운영 조회 계정의 주문 권한 부재 및 비밀 분리 검증<br>회귀·확인: 조회 설정에서 주문을 거부하는 합성 경계 시험 | 조회 우선 정책 존재, 공식 권한 분리 증빙 없음 | MISSING | 주문 기능의 운영 승인<br>권한 변경은 Owner 별도 승인 |
| **EXEC-REQ-01** · G7/G8 | C01 S-4·C04 / 3af8ce6 | —/— | Codex·Owner / Claude | [#3][i3] · [#6][i6] | 모의투자와 실전투자 실행 모드 분리 | 모드·계정·환경 분리 설계 승인 | 모드, 계정, 엔드포인트 혼용에서 실패<br>회귀·확인: 격리된 모의 설정과 환경 불일치 시험 | 실행 모드 분리 기능의 증거 없음 | MISSING | 모의·실전 운영<br>Owner 승인 전 실전 호출 금지 |
| **EXEC-REQ-02** · G7/G8 | C01 S-4·C04 / 3af8ce6 | —/— | Codex·Owner / Claude | [#3][i3] · [#6][i6] | 안전한 기본 실행 모드 및 주문 차단 | 승인 실행 모드·주문 권한 정책 | 빈 설정·오류·모드 불일치에서 주문 차단<br>회귀·확인: 기본값·재시작·권한 없음의 합성 시험 | 실거래 금지 정책 존재, 운영 차단 구현·검증 미확보 | MISSING | 자동 주문 접근<br>실전 활성화는 별도 승인 |
| **OPS-REQ-01** · G3/G4 | C01 P-6·C04 / 3af8ce6 | —/— | Codex·Owner / Claude | [#6][i6] · [#7][i7] | 독립 백업 미확보 시 신규 수집 시작 차단 | Owner 승인 독립 실패 영역, 검증된 복원 및 최신성 기준 | 독립 백업이 없거나 검증이 실패하면 수집 시작을 거부<br>회귀·확인: 누락·동일 드라이브·복원 실패·유효 백업 fixture | REC-02 정책상 선행 조건 존재, 실행 시 강제 차단 미구현 | MISSING | 신규 수집<br>OPS-QA-01 및 독립 백업 관련 |
| **DATA-REQ-01** · G3/G4 | C01 §4.2-5·C04 / 3af8ce6 | —/— | Muse·Owner / PM | [#4][i4] · [#6][i6] · [#7][i7] | 공급처 약관·보관·재배포 범위 검토 | 공급처 공식 약관과 계약 범위 확보 | 공급처별 허용 보관 기간·대상·재배포·증빙 경로를 승인<br>회귀·확인: 자료의 보관·공유 권한 매핑과 부적격 사례 대조 | 승인된 공급처별 조건표 미확보 | MISSING | 새로운 보관·재배포 승인<br>약관 원문 또는 계약 근거 및 Owner 승인 |
| **FILL-REQ-01** · G5 | C03 체결 현실성·C04 / 5864b18 | —/— | Codex·Wilson / Claude | [#3][i3] · [#5][i5] | 유동성 제약 | 유동성 근거와 정책 승인 | 가용 유동성을 넘는 주문의 제한·거절과 결과 근거<br>회귀·확인: 정지·무거래·저유동 합성 시험 | 가격 제한과 비용 일부 계약만, 유동성 모델 없음 | MISSING | 공식 체결·성과<br>시장별 기준 미승인 시 PASS 보류 |
| **FILL-REQ-02** · G5 | C03 체결 현실성·C04 / 5864b18 | —/— | Codex·Wilson / Claude | [#3][i3] · [#5][i5] | 거래량 대비 주문 참여율 | 관측량 사용 시점과 허용 비율 승인 | 시점 기준 거래량과 승인 참여율에 따라 주문을 제한<br>회귀·확인: 경계·관측 지연·0 거래량 fixture | 참여율 모델 없음 | MISSING | 실행 규모와 성과 신뢰<br>임의 기준을 채택하지 않음 |
| **FILL-REQ-03** · G5/G7 | C03 체결 현실성·C04 / 5864b18 | —/— | Codex / Claude | [#3][i3] · [#5][i5] | 부분 체결·미체결 모델 | 승인 체결 프록시·유동성 정책 | 수량·잔량·현금·비용·미체결 사유 보존<br>회귀·확인: 부분 체결·미체결·다중 신호 합성 회귀 | ENG-R02/03 일부 미체결 경로만, 부분 체결 미구현 | MISSING | 공식 체결·모의 운영<br>모델 가정 별도 승인 |

## 등록 집계

등록 행 145개, PASS 24개, 미종결 121개. PR #12의 143개 ID 및 상태를 유지하고 QA08-001과 QA08-002를 REWORK로 등록했다. QA06-O-1과 QA07-001의 PM14-08 처분을 보존한다. 기존 PM Review 13의 문서 종결 및 신규 발견 처분을 유지한다. 기존 ID 삭제는 없다. Addendum 02 신규 관찰은 별도 추적한다. P12-A01에서 코드 결함 5건은 CONDITIONAL PASS에서 PASS로, O-1은 확인된 비차단 개선으로 UNKNOWN에서 REWORK로 전환했다. 명시적 별칭과 증빙을 공유하는 관련 행은 관리 행에 포함한다. 세부 처분·기존 업무·QA04 대응표는 등록 행 수에서 제외한다. 이 집계는 고유 코드 결함 수나 프로젝트 완료율을 나타내지 않는다.

| CONDITIONAL PASS | REWORK | BLOCKED | UNKNOWN | MISSING |
|---:|---:|---:|---:|---:|
| 28 | 53 | 16 | 9 | 15 |

## G1 세부 단계 및 선행 조건

| 단계 | 시작 조건 | 산출물 및 통과 기준 |
|---|---|---|
| G1-A 보안 통제 설계 | G0 통과와 #1의 설계 범위 승인 | QA03-A01·MISSING-A1·A05부터 보호된 기준 SHA의 검사기, PR 변경본과의 실행 분리, 읽기 전용 권한, 기준 확인 실패 시 차단을 설계한다. CODEOWNERS 정확 경로, 기준 브랜치에서의 동작, 동일 Owner 체계에서의 승인 실효성 및 Claude 독립 증빙을 기록한다. |
| G1-B 보안 통제 구현 및 회귀 검증 | G1-A 설계 통과 및 구현 승인 | 승인된 합성 입력으로 검사기 변경 통제와 실패 경로(A02), 위장 문서·파일 크기(A03), 전체·증분 diff 출력(A04), 파일 허용 범위(A05), 합성 마커 생성(A06)을 검증한다. 공급처별 합성 패턴은 MISSING-A1 P2 범위로 오탐·누락 근거와 함께 검증한다. |
| G1-C 독립 기술 QA 및 PM 검토 | G1-B 완료와 동일 SHA의 CI·증빙 확보 | Owner가 환경·권한을 승인하고 GPT PM이 검증 계획을 선정·대조하며 Codex가 잠금 환경·재현 자료를 준비한다. Claude가 승인된 독립 환경에서 실제 도구와 전체 잠금 회귀를 실행한다. 사용 가능한 환경 또는 오프라인 제공 확인 전에는 둘 다 BLOCKED이며 관련 운영 활성화도 차단한다. Claude 정적·합성 검증과 Codex CI는 별도 기록한다. 독립 필수 실행이 빠지면 완전 독립 PASS를 보류하며 별도 환경 또는 제한적 승인을 PM·Owner가 결정한다. |
| G1-D Feature Archive 통합 준비 | G1-C 완료 후 PM의 준비 범위 승인 | 보존 SHA·패치 정합성, GOV-02 코드 제출·충돌 매핑, 생산자·소비자 계약, 기존 5분 호환 및 3분 합성 E2E를 대조한다. G2·G5 오프라인 결과를 다음 통합 PR의 증빙으로 정리한다. |
| G1-E Feature Archive 공식 통합 | G1-D 완료와 관련 데이터·체결·계약 선행 조건 충족 또는 범위를 명시한 위험 수용 | QA02-003~005, QA03-B01/B02, GOV-QA-07 등 영향 범위를 별도 기능 PR에 추적한다. 독립 QA·PM 검토·Owner 승인·통합 CI와 결과 SHA를 확보한다. 위험 수용은 승인자·날짜·SHA·코드 통합 범위·근거·만료·재검토 조건을 기록한다. 실데이터 수집, API 인증·호출, 공식 데이터 신뢰, 체결·성과, 모의·실전 운영은 각 승인 조건을 적용한다. |

G1-A~C 완료 후 **PM이 승인한 범위에서 G2·G5 오프라인 코드 작업과 합성 검증을 시작할 수 있다.** 해당 검증 결과는 G1-D 준비와 G1-E 판단에 사용한다. G1-D/E 또는 전체 G1 종결은 오프라인 작업의 선행 조건에서 제외한다. PM 승인에는 당시 공식 develop SHA, 필요 시 승인된 Archive 조합의 격리 브랜치와 기준 SHA, 파일·기능, 합성 및 보존 자료 사용 범위, 공식 거래일 공개 근거 조사 범위를 적는다. 공개 거래일 자료 조사는 증권 API 호출 및 시세 재수집과 별도다. 실데이터 수집, 공식 성과 판정 및 실제 운영은 기존 Gate와 별도 승인 조건을 적용한다.

## 기존 업무 ID 대응

아래 표는 이미 등록된 증빙과 검증 항목을 연결한다. 행 집계에는 기존 등록부 본표만 포함한다. [기존 업무 배분](WORK_ALLOCATION.md)

| 기존 업무 ID | 등록부 대응 | 남은 조건 또는 범위 |
|---|---|---|
| GOV-02 | Feature Archive 통합 검증 · G1-D | Muse·Wilson의 기준 SHA, 코드 전용 diff, 검증 증빙을 받고 기존 Archive·공식 기준과 충돌을 매핑한다. 기존 BLOCKED 상태 유지. |
| DATA-04 | MISSING-B3 · ENG-R08/09 · G7 | 3분봉 관측 영수증, cutoff 및 정정 replay의 계약·검증을 연결한다. 관측 시각을 소급 생성하지 않는다. |
| ENGINE-01 | Feature Archive 통합 검증 · DATA-02 · ENG-R04 | 3분 엔진 통합 경계, 기존 5분 호환 및 청산 방어를 G1-D에서 검증하고 G1-E의 별도 통합 승인으로 연결한다. |
| RESEARCH-01 | RES-01 · RES-QA | 같은 연구 제출 ID의 별칭이다. 수정 제출·독립 재현과 공식 성과의 승인 상태를 따로 기록한다. |
| RESEARCH-02 | RES-02 · 독립 Holdout 및 Walk-forward | 같은 후속 연구 ID의 별칭이다. 사전 등록 보완 범위와 신규 연구·독립 성과 검증의 승인 보류를 구분한다. |

## QA02-009 하위 처분과 QA02-008 검증

| 하위 ID | 처분 및 연결 |
|---|---|
| QA02-009a | C03에서 알려진 소비자(`run_backtest.py`, 공개 요약)의 null 직렬화를 확인했다. 외부·미확인 소비자 및 미실행 표시는 QA03-B04·ENG-R04에서 추적한다. |
| QA02-009b | 완료 거래 세션 검사 누락을 P3의 열린 REWORK 항목으로 등록했다. |
| QA02-009c | QA02-004에 연결했다. 집계 규칙 변경 시 source version과 checkpoint 경계를 함께 검증한다. |
| QA02-009d | 운영 메타데이터 공개 행을 유지한다. |
| QA02-009e | CI 재현성 행을 유지한다. Node.js 실행 환경 전환 경고를 증빙에 포함했다. |
| QA02-009f | C03의 기존 검토 범위에는 해소로 기록한다. 캐시 명부의 cutoff, 정정, 스냅샷 충돌 및 명부가 없는 날은 QA03-B06·ENG-R07에서 별도로 검증한다. |

QA02-008a~i 세부 처분표를 QA02-008의 수용 기준으로 사용한다. 운영 완료 판정과 구분한다.

| 하위 | 확인할 범위 |
|---|---|
| a | 강제 종료 시 임시 스테이징 잔여물 탐지·격리·정리. |
| b | SQLite 백업 파일의 WAL 모드와 읽기 전용 복원, 부속 파일과 해시 변화 확인. |
| c | 심볼릭 링크 거부 시 경로 오류와 해시 불일치 진단을 구분. |
| d | stdout과 공개 증빙에서 비공개 절대 경로를 제거하고 비노출 회귀. |
| e | 비공개 저장소의 소유자와 접근 권한 거부 경로를 점검. |
| f | 두 번째 writer 차단 영수증이 실제 프로브 결과에 연결되는지 확인. |
| g | 요구 Python 버전 검사를 수행하고 미지원 버전에서 제어된 오류를 확인. |
| h | 해시 검증과 실제 DB 열기 사이 같은 파일을 사용하는 조건과 로컬 위험을 명시하고 교체 시나리오 시험. |
| i | 기존 SQLite 잠금 프로브의 양성·음성 대조. SQLite 합성 범위와 운영 DuckDB 검증을 구분. |

## 실제 선행 조건과 관련 항목

- **공동 설계**는 QA03-A01·QA03-A05·MISSING-A1을 한 작업 범위에서 검토한다. 상호 품질 검토는 시작을 차단하는 선행으로 사용하지 않는다.
- **완료 근거**인 GOV-QA-05와 QA02-001/002는 상호 참조다. DR-1·DR-2·DR-3은 각각 QA03-B02·B03·B01의 재평가 범위와 연결하며, 원본 결함에 대한 역방향 요구는 없다.
- **복구 측정**은 Owner의 RPO/RTO 목표 승인 → 대표 규모 리허설(DR-10·OPS-QA-05) → OPS-QA-10 복구 시간·시점 측정 순이다. 대표 규모·복구 수치는 Owner 승인 대기다.
- **포트폴리오**는 공용 자본 및 주문 우선순위 설계 승인 → 공용 자본 실행 경로 구현(ENG-R12·MISSING-B2) → 동시 신호와 자본 부족 정책 구현(ENG-R13) → 다종목 자본 보존·체결 회귀(QA03-B05) → Claude 독립 검증 → PM 승인 순이다. 별칭과 관련 요구사항은 같은 산출물을 가리키며 다음 단계의 완성에 역으로 의존하지 않는다.
- 공통 운영 별칭은 QA01-001 → GOV-QA-06, 검사기 자체 변경 통제 → QA03-A01, QA02-006 → OPS-QA-04, 무인 운영 및 실패 알림 → OPS-QA-08이다. QA02-007·독립 백업·OPS-QA-01 및 DR-6·RPO/RTO·OPS-QA-10은 증거를 공유하는 연결 항목으로 관리한다.

PM P1의 적용 이유는 QA03-B04의 공식 성과 출력, QA03-B05의 공용 자본 보존, QA03-B06의 과거 모집단 편향에 대한 직접 영향이다. MISSING-A1의 P1은 코드 소유자·검사기 통제, P2는 공급처별 탐지 규칙이다. QA03-A03의 크기·오탐 기준, 공개 자료 표본 기준, ENG-R05 체결 가정, 대용량 예산·RPO/RTO·거래 참여율은 미확정이다. 해당 기준 승인과 재현 증빙 확보 전에는 관련 항목의 PASS를 보류한다.

## 원본 확인 및 위험 수용 기록

| 원본 | PM이 원본에서 대조한 SHA-256 | 검토 범위 |
|---|---|---|
| Claude Review 01 | `92cb6fee99e0c6ca0f00e5cd16911a4bb7619e53d24090d7eefc5b642719b4f2` | PR #2 `3af8ce6` 대상, 당시 소스 접근 BLOCKED 및 공식·Archive UNKNOWN 유지. |
| Claude Review 02 | `3097365855cf584a2676d552c73b6720f08850270b9fa7e4d137e78fdd4a7241` | PM·Codex 해시 일치. |
| Claude Review 03 | `deec57928b51a592a6fce842bc81886bf11654b4d4bf95dadb42c5240fed0933` | PM·Codex 해시 일치. |
| Claude Review 05 | 보고서 `f0a3901eec16de1fe8732fd74e2eeaee67443f9b96f371f522bd5c3528f3fa3d` · 재현 ZIP `fe849cbbff6f7616cf0f2e37769125954c8f5063d79c6260765cb8c938954dc5` | Codex 원본 64자리 SHA-256 계산 및 ZIP CRC 검사. PM 제공값 일치. 로컬 Git Commit `2f8449fff538e0b8004cdb5691cfafd9a7b2c51b`, Tree `6acba643aa3457f9e64bee2d0a09cc2acdaa34b4`와 원문 대상 대조. |
| Claude Review 06 | 보고서 `289908eb9ce31f94a3fd099930a04cf296623bed0c31560dc6aaf6793db1c776` · 재현 ZIP `0bcbe34da74e761945a8b63c6593d97b456b9d729e70efb453062d11d7c728d7` | Codex 원본 64자리 SHA-256 계산 및 ZIP CRC 검사. PM 제공값 일치. 로컬 Git Commit `6c1c8547996d8b815d81ca2e5cd9f26ba343c098`, Tree `0d1884a2e7d56dbfdda0b10e18ef0443bc346895`와 원문 대상 대조. |
| Claude Review 06 Addendum 01 | 보고서 `6be37a490c8a6d69afe0c32cc4b7f959804658242ee84fba8b3f6c2652a3f65e` · 재현 ZIP `c784e93e738f357abfcf03c82d0bd52c2e350863cece216055c420d5337efb7b` | Codex 원본 64자리 SHA-256 계산 및 ZIP CRC 검사. PM 제공값 일치. 로컬 Git Commit `eeff0c120d6394dc7311feb1b527a5bb269847d6`, Tree `9882458336ffaffd828d8233fa4c159b26c4574f`와 원문 대상 대조. |

**Claude Review 05 Addendum 01 (C05-A01).** 원본 보고서 SHA-256 `1ba58aba0af47a37a0de5c88b0471b175d62cc8e4b57bf7c9546d0af9881b36b` 및 재현 ZIP SHA-256 `2d6dc2c8b8b7d407ac18198ba42639b338435a93de2d911d12bcc5af6a5d287a`를 PM 제공값과 대조했다. ZIP CRC도 확인했다. 독립 재실행 결과는 비특권 79 PASS / 0 FAIL / 2 SKIP 및 root 77 PASS / 0 FAIL / 4 SKIP다. 공통 skip 2건은 실제 Gitleaks 부재, root 추가 2건은 의도된 launcher 성공 경로 제외다. namespace 44건 중 42건이 최초 기대와 일치했고 QA 측 구성 오류 2건은 수정 재시험에서 기대와 일치했다. 기존 CLI 차분 40/40 일치와 기존 결함 5건 해소를 확인했다. 실제 Gitleaks 독립 실행은 BLOCKED이고 전체 166건 독립 재현은 미확보다. Codex·CI의 실제 Gitleaks 및 166건 통과는 별도 실행 증빙이다.

Review 01 원문 심각도는 QA01-001~006 순서로 P1·P1·P2·P2·P2·P3이다. 최초 검토에서 확인한 결함과 후속 코드 접근 후 재평가를 분리한다.

**PR #2 잔여 위험 수용 기록.** Owner `Stockrec85`는 2026-12-13 13:25:48 KST에 검토 대상 `be4da4ae6c65f1967e61491c5a47d88aa24ca396`의 문서화된 잔여 위험을 거버넌스·CI 통합에 한해 승인했다. 근거는 Codex Review 05/06, Claude Review 03 조건부 통과, GPT PM 검토, Actions 및 보호 확인이다. 승인 메시지에는 만료일이 없다. 대상 SHA·범위가 달라지거나 후속 Gate에서 해당 위험을 다루는 시점에 재검토한다. Feature Archive·실데이터·성과·운영에 대한 새로운 수용 기록은 별도로 관리한다. [Owner 승인 기록](https://github.com/Stockrec85/krx-alpha-engine/pull/2#pullrequestreview-6317637874)

**PR #9 잔여 위험 수용 기록.** Owner `Stockrec85`는 2026-12-13 21:24:09 KST에 후보 `1e42a79049900339744af7c68c201dd2eab65b32`를 GitHub 리뷰 6319701449로 승인했다. 별도 최종 병합 승인은 PM이 확인했다. 2026-12-13 21:27:19 KST에 merge commit `674a7d952c1b803e8c87ea6ceb84f204bbeb2c99`로 통합됐다. Claude Review 05 및 Addendum 01의 CONDITIONAL PASS, PM 검토와 GitHub CI가 수용 근거다. 실제 Gitleaks 독립 재현 제한은 코드·문서 통합에 한해 수용했다. 운영 신뢰 기준 활성화, Feature Archive 통합 및 실데이터 승인은 각각 별도다. QA05-005 및 QA05-AD01-001을 활성화 전 해소하고 QA04-008과 수용 범위를 G1-C 및 활성화 전에 재검토한다. [Owner 승인 기록](https://github.com/Stockrec85/krx-alpha-engine/pull/9#pullrequestreview-6319701449)

**PR #10 Reviewed HEAD 기록 (P12-A02).** PR #10의 `6c1c8547996d8b815d81ca2e5cd9f26ba343c098`와 Tree `0d1884a2e7d56dbfdda0b10e18ef0443bc346895`을 Owner `Stockrec85`가 2026-12-13 22:52:36 KST에 공식 승인했다. Claude Review 06 CONDITIONAL PASS, 정확 경로·관리대장 PASS, 병합 차단 코드 결함 0건은 PM·Owner 제공 기록이다. 이후 확보한 C06 원본의 지문과 대상 Tree를 직접 대조했다. 이 역사적 리뷰는 이전 HEAD에 대한 승인이고 새 HEAD에는 Claude 증분 QA, PM 확인 및 Owner 재승인이 필요하다. [Owner 승인 기록](https://github.com/Stockrec85/krx-alpha-engine/pull/10#pullrequestreview-6320183953)

**PR #10 문서 범위 종결 근거.** Claude Review 06 Addendum 02는 HEAD `87db6301a7e1508c6c1b63944054270a4c45e127`, Tree `4c620198149fc4445e561229b3828295322d7219`의 문서 증분을 PASS로 독립 판정했다. GPT PM은 PM13-07에서 위 여섯 문서 행의 종결을 승인했다. Owner의 공식 리뷰 6323324424를 GitHub에서 대조했고 별도 최종 병합 승인은 PM이 확인했다. Merge `e1bb56e69e27baf82fc604f4092a036cda26165b`, 2026-12-14 10:30:38 KST. 병합 후 CI Run 49192176846 / Job 151329706623 SUCCESS다. O-A01-2의 PR #10 최신 HEAD 승인 절차는 완료됐다. 실제 독립 실행 환경 확보·전체 독립 회귀·실제 독립 Gitleaks·REC-01/02·플랫폼 강제·운영 활성화는 이 판정의 범위 밖이다. [Owner 공식 리뷰](https://github.com/Stockrec85/krx-alpha-engine/pull/10#pullrequestreview-6323324424) · [병합 후 CI](https://github.com/Stockrec85/krx-alpha-engine/actions/runs/49192176846)

| 원본 | Codex 직접 계산 SHA-256 | 대조 결과 |
|---|---|---|
| Claude Review 06 Addendum 02 보고서 | `1c6dc12666da3d3e1463c75be9bba1447f6630a447f768c685384ce2ba3a82be` | 원문 대상 HEAD·Tree를 로컬 Git과 대조. |
| Claude Review 06 Addendum 02 재현 ZIP | `257f44c8591498fdde61fb2876bd88012b45d5f23ea91c9667a3840445c61f3b` | ZIP CRC 통과. 재현 코드는 실행하지 않았다. |

**O-A02-1** (관찰, P3 후보). REC-01의 원본 접근, 외부 백업 존재, 실제 유실은 별도로 판단한다. 새 원본 증거가 발견되면 재개한다. REC-01 본표와 장애 해소 경로의 기록을 복원했으며 복구 시험은 수행하지 않았다.

**PR #11 공식 병합 및 C07 증빙 (PM Review 14).** Owner 공식 리뷰 6325736523은 후보 `8e53de5517883a19da0d384486546e93fc8407f9`, Tree `d016ebd9749c0806404232db190200443ed9a293`에 대한 APPROVED다. 별도 최종 병합 승인은 GPT PM이 확인했다. Merge `ddc2a8058c9305d2dd7aa98c5f8425ecb9eef514`, 2026-12-14 15:41:43 KST. 동일 Commit의 병합 후 CI 49229065203은 SUCCESS다. Claude Review 07은 CONDITIONAL PASS였고 GPT PM은 병합 후 B2-3A 착수를 승인했다. QA07-001은 C07 P2 잠재 위험·PM P1이며 운영 강제 판정은 별도다. [Owner 리뷰](https://github.com/Stockrec85/krx-alpha-engine/pull/11#pullrequestreview-6325736523) · [병합 후 CI](https://github.com/Stockrec85/krx-alpha-engine/actions/runs/49229065203)

| 원본 | Codex 직접 계산 SHA-256 | 확인 |
|---|---|---|
| Claude Review 07 보고서 | `13273246c82354f4b81a08f4c9c4b3a190173eab08f806ab573bb07a4a4194ad` | 원문의 HEAD·Tree를 GitHub·로컬 Git과 대조. |
| Claude Review 07 재현 ZIP | `d508586f5f40b777715aa168c10c93934d002cfdfde30efda80584e72c99bba7` | ZIP CRC 확인. 포함된 스크립트는 실행하지 않았다. |

O-A02-1은 REC-01의 외부 백업 존재 UNKNOWN·새 근거 없는 재검색 금지·원본 발견 시 재개 문서 반영을 확인했다. REC-01 복구 자체는 BLOCKED다.

**PR #12 공식 병합 및 C08 증빙 (PM Review 15).** Owner 공식 리뷰 6330080774를 후보 `e43fb34646787b6266c6fe5f4f5db231af047f65`, Tree `76cf8e0ebb534e10897f6d7fa348bfd463048b0b`에 대해 대조했다. Merge `06d64eb74f08b8099624cbcd747aebe5d345f639`, 2026-12-14 21:00:36 KST. 병합 후 CI 49281300578 SUCCESS, 기준 회귀 175개. C08은 후속 QA08-001·002를 발견했으며 운영 및 독립 실행 차단은 유지한다. [Owner 리뷰](https://github.com/Stockrec85/krx-alpha-engine/pull/12#pullrequestreview-6330080774) · [병합 후 CI](https://github.com/Stockrec85/krx-alpha-engine/actions/runs/49281300578)

| C08 원본 | Codex 직접 계산 SHA-256 | 확인 |
|---|---|---|
| Claude Review 08 보고서 | `bf16d8591ff028b7b44437c70615aee3e14e4ec849bf7f05c6d859cb2fa89710` | PM 값과 일치. 원문 대상 HEAD·Tree 대조. |
| Claude Review 08 재현 ZIP | `7f617f230947a99f2626ce83a2a56047ddb37559bce5173b3bfc142b5f3c7120` | PM 값 일치 및 ZIP CRC 확인. |

## G1 단계 배정과 승인 기록

| 구분 | 배정 행 | 종결 판단 |
|---|---|---|
| G1-A | QA03-A01 및 검사기 자체 변경 통제 별칭, QA03-A05, MISSING-A1 | 검사기 신뢰 경계와 코드 소유자 통제 설계. 공급처 규칙은 G1-B P2로 연결. |
| G1-B | QA03-A02/A03/A04/A06, 공개 내용 및 출처 검증, QA01-003, MISSING-A1의 구현·합성 검증 | 범위·수치·판정 근거 승인 후 회귀. 선택적 공급처 확대는 PM·Owner의 범위를 명시한 결정을 기록한다. |
| G1-B1/B2 | QA05-001~006, QA05-AD01-001, QA05-O-1, QA03-A01/A05, MISSING-A1 | B1 코드·문서 통합 CONDITIONAL PASS. B2-1 정확 경로·등록부 갱신안을 별도 검토하고 B2-2~5는 단계별 승인 후 진행한다. |
| G1-C | G1-A/B의 선택된 관리 행 전체 | 독립 실제 도구 실행과 검토 등급 확인. 제한적 승인은 PM·Owner가 범위를 명시한다. |
| G1-D | Feature Archive 보존, Feature Archive 통합 검증의 준비 범위, GOV-02 연계 | 기준 SHA·보존 증빙·G2/G5 오프라인 결과·통합 영향 확인. |
| G1-E | Feature Archive 통합 검증의 공식 통합 범위 | 별도 기능 PR의 코드 범위 승인·통합 CI. |
| 별도 후속 개선 | QA01-002 장기 독립 보존, QA01-006 PR 추적성, QA02-009d 공개 범위, QA02-009e CI 재현성 | 각 상태를 유지한다. G1 필수 종결 범위에 포함할지는 PM·Owner가 기록하며 보안·운영 통과로 자동 승격하지 않는다. |

## Claude Review 04 대응

Review 04 Addendum 01의 PR #8 문서 독립 QA는 완료됐으며 PM Review 09에서 PASS를 확인했다. 아래 표는 당시 정정 범위다. PR #10의 이전 후보는 C06 조건부 판정이 보고됐다. 이번 관리대장 개정의 Claude 증분 독립 QA는 대기 중이다. 각 코드·운영 개선은 본표의 상태를 따른다.

| 발견 ID | Claude / PM | 문서 정정 범위 |
|---|---|---|
| QA04-001 | P2 / P1 | QA02-009a~f를 처분표로 연결하고 b를 신규 REWORK 행으로 등록. 집계 규칙 변경 시 소스 버전 분리. |
| QA04-002 | P2 / P2 | QA01-002/003 및 DR-1~3의 원문 심각도·재평가 이력 보존. |
| QA04-003 | P2 / P2 | PASS 행별 주체·증거 범위, Gitleaks 실제 실행과 Claude 미재현, Archive 커밋·Tree 근거 명시. |
| QA04-004 | P2 / P2 | ENG-R13·DR-2를 REWORK로 조정하고 구현·의미 확인 근거를 유지. |
| QA04-005 | P2 / P3 | 관리 행 수와 고유 결함 수 분리, 명시 별칭 및 교차 참조 표시. |
| QA04-006 | P2 / P1 | 공동 설계·별칭·완료 증거와 필수 선행 분리. 포트폴리오·복구의 실제 순서 기록. |
| QA04-007 | P3 / P2 | 운영 별칭의 P1 및 상태 대조. ENG-R04↔QA03-B04 관련 범위 연결. |
| QA04-008 | P2 / P1 | 실제 독립 Gitleaks는 BLOCKED. C07 환경에는 바이너리가 없고 설치 네트워크가 차단되어 관련 시험을 건너뛰었다(R13-PM-07). Owner가 환경·권한을 승인하고 GPT PM이 환경·증빙을 확인하며 Codex가 잠금 자료를 준비하고 Claude가 독립 실행한다. Codex·CI 실실행은 별도 증빙이다. |
| QA04-009 | P2 / P1 | G1-E 위험 수용 기록 항목과 코드 통합 경계 명시. |
| QA04-010 | P2 / P1 | G2/G5 오프라인 승인 기록에 SHA·자료·공개 근거·검증 범위 추가. |
| QA04-011 | P3 / P2 | G1-A~E 및 별도 후속 행 배정. |
| QA04-012 | P2 / P2 | G1 보안과 통합, G5 기존 백테스트와 포트폴리오 상태 분리. |
| QA04-013 | P3 / P2 | OPS·엔진·Forward의 합성, 정상 재부팅, 일회성, 기준 수립 범위 명시. |
| QA04-014 | P3 / P2 | QA02-008a~i와 미확정 수용 기준·PASS 보류 명시. |
| QA04-015 | P3 / P2 | 합성 출처 확인과 PR #2 Owner 잔여 위험 수용 기록 분리. |
| QA04-016 | P3 / P3 | R01 검토 SHA 및 원본 상태, QA02-009 ID 표기, PM 우선순위의 범위 설명 정리. |
| QA04-017 | P3 / P1 | C01 S-4·P-6·약관, C03 체결 현실성에서 운영 요구사항 8개 등록. |

Review 04 Addendum 01 문서 후속 사항은 AD01-001(QA02-008 참조 보완), AD01-002(운영 우선순위 명확화), AD01-003(QA02-009b 관리 섹션), AD01-004(Review 01 원본 환경 표현)이다. Review 09의 비차단 P3 처분을 보존한다. Claude Review 05의 AD01-001은 `QA05-AD01-001`로 별도 추적한다.

## C06 Addendum 01 정정 이력 및 관찰 추적

- **QA06-A01-001 / QA06-004.** 이전 PM Review 12 Addendum 02 지시서, 그 결과 보고서 및 당시 등록부에 C05 보고서 SHA-256이 62자로 전사됐다. 이전 Codex 원본 계산 출력은 정확했으며 전사 과정에서 두 문자가 누락됐다. 과거 보고서와 감사 원본을 보존하고 이번 표에 실제 계산값을 반영했다. QA06-004는 당시 Claude·PM 확인 대기였으며 위 PR #10 문서 범위 종결 근거로 종료했다.
- **O-A01-1** (관찰, P3 후보). 아래 7개 행의 승인 범위를 확인했다. Codex가 매핑을 관리하고 Claude·PM이 증분 검토한다. 별도 기술 결함이나 관리 행으로 집계하지 않는다.

| 적용 행 | 승인 책임과 범위 |
|---|---|
| QA02-009e | GPT PM은 도구·테스트 검증 범위를 검토하고, Owner는 필요한 권한·추가 도구 범위를 승인한다. |
| QA06-001 | GPT PM은 B2-2~3 통제 검증을 검토하고, Owner는 대상 브랜치 및 설정 권한 범위를 승인한다. |
| QA03-B01 | GPT PM은 공식 체결 프록시와 시점 계약을 검토하고, Owner는 공식 운영·성과 적용 범위를 승인한다. |
| QA03-B05 | GPT PM은 동시 신호·현금 부족·공용 자본 정책을 검토하고, Owner는 포트폴리오 운영 적용 범위를 승인한다. |
| ENG-R01 | GPT PM은 동일 시점 입력 계약과 검증을 대조하고, Owner는 실측 성과 적용 범위를 승인한다. |
| ENG-R05 | GPT PM은 시장 규정·비용·체결 가정을 검토하고, Owner는 운영 체결 적용 범위를 승인한다. |
| DATA-01 | GPT PM은 인증 검증 범위를 검토하고, Owner는 AUTH-01 환경·권한·실측 및 Secret 이동 범위를 별도 승인한다. |

- **O-A01-2** (관찰, 승인 절차). 이전 Owner 리뷰 6320183953은 해당 승인 HEAD에만 귀속되며 GitHub에서 DISMISSED 확인됐다. Codex가 최신 HEAD·Tree·필수 CI·리뷰 상태를 대조하고 Claude 증분 QA와 GPT PM 검토 뒤 Owner가 그 HEAD를 공식 재승인한다. PR #10 최신 HEAD `87db630`의 리뷰 6323324424와 최종 병합을 확인했다. 후속 PR에서는 새 후보 승인에 같은 절차를 적용한다.

## 확보 대기 자료

- B2-2 신규 후보에 대한 Claude 독립 확인, GPT PM 검토 및 Owner 승인. C06 계열의 기존 문서 판정과 신규 후보를 구분한다.

- QA04-008 실제 Gitleaks 독립 실행과 현재 PR #12 기준 전체 175건 독립 재현. PR #11의 174건은 역사적 기준(R13-PM-06), 운영 root 권한·도구·정책 검증, 공식 메타데이터 외부 대조, CODEOWNERS 및 플랫폼 강제 검증. G1-B3~B6 후속 개선은 별도 승인하며 운영 신뢰 기준 활성화는 BLOCKED다.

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
