# 브랜치와 Pull Request 운영

| 브랜치 | 용도 |
|---|---|
| `main` | 검증·승인된 공식 기준. 직접 푸시 금지 |
| `develop` | 각 기능 PR의 통합 검증 |
| `feature/data-*` | Meta Muse 데이터 |
| `feature/research-*` | GPT Dot 연구 |
| `feature/engine-*` | Codex Cloud 엔진 및 통합 |
| `fix/*` | 담당 범위 오류 수정 |
| `release/*` | main 승격 전 배포 검증 |
| `archive/*` | 기존 작업 보존. 공개 원격 업로드 전에 내용·권한을 검토한다 |

승인된 Issue에서 범위·소유자·완료 기준을 정한다. 최신 `develop`에서 브랜치를 생성하고 작업별 PR을 `develop`에 연다. 계약 변경은 별도 Issue에서 producer와 consumer가 함께 검토한다. 통합 결과는 release 브랜치로 묶고 검증된 PR을 `main`에 올린다. 두 대상 브랜치에서 CI 통과와 담당 리뷰를 확인한다. 문서·계약·변경 이력은 관련 PR과 함께 갱신한다.

## 브랜치 보호 및 공식 승인

`main`과 `develop`에 Ruleset 29395042가 활성화되어 있다. PR, 유효한 GitHub 승인 1건, 최신 기준 브랜치와 필수 검사 `Python and regression checks`의 통과가 필요하다. 신규 변경 시 기존 승인을 무효화하며 강제 푸시와 브랜치 삭제를 차단한다. 보호 규칙은 Owner 관리 범위다. [Ruleset](https://github.com/Stockrec85/krx-alpha-engine/rules/29395042) · [GitHub 보호 브랜치 안내](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)

Stockrec85와 playage85는 같은 Project Owner가 관리한다. 공식 검증과 승인 순서는 아래와 같다.

1. Codex 개발 및 자체 테스트
2. Claude 독립 기술 QA
3. GPT PM 검토
4. 승인 대상 HEAD의 GitHub Actions 필수 CI
5. Project Owner의 공식 GitHub 승인
6. Project Owner의 별도 최종 병합 승인

공식 GitHub 승인은 Owner 결정으로 기록하고, 독립 기술 검증은 Claude의 검토 증빙으로 기록한다. 병합 직전에 검토한 HEAD, 대상 브랜치, 승인, 필수 CI 및 보호 상태를 대조한다. 변경된 HEAD는 증분 재검토와 유효 승인이 필요하다. 코드 소유자 승인과 신뢰 기준 검사기는 별도 G1 설계 대상이다. [Quality Gate Register](QUALITY_GATE_REGISTER.md)

모든 PR에는 Issue 링크, 변경 파일과 테스트, 실데이터 결과, 데이터셋 ID 또는 미검증 이유, 의존성 및 다음 작업을 기록한다. [제출 양식](HANDOFF.md)

## 품질 종결 프로세스

1. **No Lost Findings**. 발견 시 고유 ID, 원본과 대상 SHA를 [Quality Gate Register](QUALITY_GATE_REGISTER.md)에 기록한다. 중복은 원래 ID에 연결하고 관찰과 확정 결함을 구분한다.
2. **No Silent Closure**. 상태 전이, 범위, 변경 사유, 증빙 및 판정자를 남긴다. 요구사항 폐기·적용 제외는 원본 ID와 근거를 남기고 별도 Owner 승인을 기록한다. PASS 항목에서 실패나 회귀가 확인되면 재개방한다.
3. **No Unassigned Issues**. 미종결 항목의 개선 담당자, 개선 Gate, 독립 검토자를 지정한다. 장애를 제거할 권한이 다른 주체에게 있으면 그 책임자와 필요한 결정·환경·재개 조건을 연결한다.
4. **No Gate Bypass**. 병합, 개별 결함 PASS, Gate 완료 및 운영 활성화의 승인 범위를 분리한다. 한정 위험 수용은 적용 범위·승인자·재검토 조건을 기록하며 PASS 전환의 증빙으로 사용하지 않는다.
5. **Regression Protection**. 수정·장애 해소 전 수용 기준과 필수 회귀 범위를 확정하고, 영향받는 기존 회귀를 보존한다. 자체 시험과 필수 CI의 HEAD·환경·결과 및 실패·건너뜀 사유를 기록한다.
6. **Evidence-Based Closure**. 수행 담당자가 증빙을 제출하고 관리 행에 지정된 검토자가 해당 범위를 독립 검증한다. 기본 독립 기술 검토자는 Claude다. Claude가 수행 담당이면 별도의 적격 기술 검토자를 지정하고 기술 재검증을 확보한다. GPT PM은 수용 기준과 증빙을 대조하고 Owner는 범위·위험 및 운영 권한을 승인한다. PM·Owner의 거버넌스 검토와 필요한 독립 기술 검증을 각각 기록한 뒤 관리대장을 갱신한다. 미충족 항목은 실제 상태로 유지한다.
7. **Final Reconciliation**. 병합 전에 등록 누락, 담당자, 회귀·독립 검증, 미해결 차단 사항과 최신 HEAD 승인을 대조한다. SHA-256이 64자리 16진수인지 확인하고 원본에서 계산한 출력 또는 검증된 계산 증빙을 사용해 문서 지문과 정확히 대조한다. 대상 Commit과 Tree도 확인한다. 지문이 불일치하면 해당 종결 및 병합을 보류한다. 실전 승인 전에는 전체 관리대장의 필수 요건과 종료 근거를 다시 대조한다.

처리 순서는 발견 등록 → 담당자·Gate 지정 → 수용 기준 확정 → 수정 또는 장애 해소 → 자체 회귀·CI → 독립 QA → GPT PM 검토 → 해당 범위의 Owner 승인 → 공식 관리대장 갱신이다. 코드 병합은 각각의 운영 승인과 별도로 기록한다.

G8에서는 미해결 필수 운영 차단 항목이 하나라도 있으면 실전 운영을 보류한다. 실제 Gitleaks 독립 검증 없이는 관련 보안을 활성화하지 않는다. 공식 데이터 신뢰가 미확보면 공식 성과 승인을 보류하고, 독립 수익성 검증과 Forward Test가 미충족이면 실전을 승인하지 않는다. G8 실전 실행은 해당 증빙·잔여 위험을 최종 대조한 후 Owner의 별도 승인을 요구한다.


## 공개 Push와 신뢰 검사기 최초 도입

작업 브랜치를 공개하기 전에 검토한 보호 기준 SHA의 검사기로 대상 커밋 및 새로 공개되는 전체 이력을 검사하고 파일의 출처를 확인한다. 보안 증빙에는 기준 SHA, 후보 HEAD·Tree, 검사 결과 및 검증 주체를 기록한다.

G1-B1의 최초 도입 PR은 이전 보호 기준 검사, 신규 검사기의 격리 회귀, 기존 필수 GitHub CI, Claude 독립 QA, PM 검토, Owner 공식 승인 및 별도 병합 승인 순서를 따른다. 새 검사 결과로 기준이 자동 전환되지 않으며 병합 후 CI와 실제 Tree를 확인한 뒤 승인된 기준 전환만 적용한다. 실행 증빙과 외부 결정은 구분한다. [보안 검사 절차](../SECURITY.md)

별도 검사기 결과의 `official_metadata_verified=false`는 로컬 객체와 제출된 후보 정보만 확인했음을 뜻한다. Owner 승인과 공식 PR·HEAD·기준 및 실제 병합 대상 Tree를 검토 기록에서 별도로 대조한다. 승인 모드 성공(exit 0)과 진단 모드 성공(exit 3)을 구분하고 JSON의 모드·검사 상태·바인딩과 외부 승인까지 확인한다.

## 코드 소유권 도입과 변경 승인

B2-1은 `.github/CODEOWNERS`의 정확 경로를 허용한다. B2-2 후보는 이 경로에만 코드 소유권 파일을 도입한다. GitHub는 PR의 **대상 브랜치**에서 `.github/CODEOWNERS`, 루트 `CODEOWNERS`, `docs/CODEOWNERS` 순으로 첫 파일을 적용한다. 경로 매칭은 대소문자를 구분하며 같은 파일에 일치하는 규칙이 여럿이면 마지막 규칙이 적용된다. 대체 파일이 남아 있으면 기본 위치를 삭제할 때 통제가 바뀔 수 있다. 도입·변경·삭제에서 세 위치와 일치 규칙을 함께 검토한다. [GitHub CODEOWNERS 안내](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)

| 후속 보호 대상 | 현재 기준과 검토 범위 |
|---|---|
| `/.github/CODEOWNERS`, `/CODEOWNERS`, `/docs/CODEOWNERS` | 후보는 첫 경로에만 파일을 추가한다. 세 경로의 추가·수정·삭제를 리뷰 요청 대상으로 지정한다. |
| `/.github/workflows/`, `/.github/actions/` | `ci.yml`은 기존 파일. 로컬 액션 디렉터리는 후속 변경을 대비한 보호 범위다. |
| `/scripts/run_trusted_security.py`, `/scripts/check_public_paths.py`, `/scripts/check_repository_security.py` | 기존 런처, 허용 목록, 이력 검사기. 별도 탐지 설정이나 경로 정책은 승인된 정확한 경로만 후속 규칙으로 지정한다. |
| `/SECURITY.md`, `/docs/GIT_WORKFLOW.md`, `/pyproject.toml`, `/uv.lock` | 기존 보안 절차·의존성 파일. 실행 환경, 정책 변경 권한과 잠금 변경의 영향을 함께 검토한다. |
| `/docs/QUALITY_GATE_REGISTER.md`, `/AGENTS.md`, `/.gitignore`, `/.github/pull_request_template.md` | QA06-003. B2-2 기본 보호 후보. 제외 시 사유·위험·PM 승인을 기록한다. |
| `/tests/test_repository_security.py`, `/tests/test_public_paths.py`, `/tests/fixtures/synthetic/` | 두 기존 회귀 파일 및 승인된 합성 fixture의 후속 보호 범위. fixture 공개 허용은 개별 정확 경로로 별도 검토한다. |

B2-3에서 `develop`과 `main` 각각의 기준 파일, 코드 소유자의 명시적 쓰기 권한, 자기 PR 승인 제한과 실제 리뷰 요청을 확인한다. `playage85` 작성 PR에서 `Stockrec85`의 일반 Owner 승인은 PR #9에서 확인됐다. 코드 소유자 승인은 기준 브랜치에 파일이 생긴 뒤 별도로 검증한다. `Stockrec85` 작성 PR에도 유효한 승인자를 확보한 뒤 B2-4에서 Owner가 강제 여부를 결정한다. 같은 Owner의 두 계정 간 승인은 공식 Owner 결정으로만 기록한다.

B2-3에서는 Owner가 승인한 대상 ref에서 GitHub 오류 API, 3 MB 미만 크기, 소유자의 명시적 쓰기 권한과 실제 리뷰 요청을 확인한다. 문법 오류·무시 규칙, 존재하지 않거나 권한 없는 소유자, 대소문자, 중복 및 마지막 일치, 기본 파일 삭제 후 대체 위치, 보호 경로 변경의 리뷰 누락을 각각 점검한다. 대상 브랜치에 파일이 없는 도입 PR 자체의 리뷰 요청 유무는 채택 후 동작의 검증으로 사용하지 않는다(QA06-001). [오류 API](https://docs.github.com/en/rest/repos/repos#list-codeowners-errors)

단일 지정 소유자 `Stockrec85`는 `playage85` 또는 기타 작성자의 검토 경로 후보다. `Stockrec85` 작성 PR은 본인이 승인할 수 없으므로 별도 승인된 적격 코드 소유자를 확보하거나 소유자 본인 작성 시 안전한 승인 흐름을 먼저 합의한다. 기타 작성자의 실제 권한과 대상 브랜치의 소유자를 확인한다. 여러 소유자를 한 규칙에 지정하면 그중 한 사람의 승인이 충족 조건이므로 각각의 승인 경로를 검증한다. 교착을 해소할 경로가 미확정이면 B2-3·B2-4 완료를 보류한다.

B2-4 강제 전 복구안(QA06-002). 유효한 승인자 부재, 승인 계정 접근 불가·권한 상실, 잘못된 규칙으로 인한 교착 또는 긴급 보안 정책 수정에서 정상 리뷰를 완료할 수 없는지 먼저 기록한다. 사전에 지정·승인된 복구 담당자만 Owner의 별도 사건별 승인 후 진행할 수 있다. 저장소·브랜치·대상 SHA, 최소 적용 범위, 시작 시각·근거와 종료 조건을 기록하고 종료 후 독립 검토를 받는다. 기존 보호를 복원하고 Ruleset, 필수 CI, 정상 리뷰 요청과 차단 동작까지 대조한다. 복구 시험과 권한 부여는 후속 승인 범위다.

이번 후보의 CODEOWNERS는 Git 모드 `100644`다. 일반 공개 파일 검사는 UTF-8·NUL 및 객체 유형을 검사하며 기존 정책에서 `100644`와 `100755`를 모두 허용한다. GitHub 코드 소유권은 해당 파일을 규칙 정의로 읽는 동작이며, 모드 `100755`만으로 통제 실패를 확인한 증빙은 없다. 향후 해당 파일에만 `100644`를 강제하는 정책이 필요하면 별도 승인과 정확 경로 회귀를 추가한다(QA06-O-1).

이번 단계의 Ruleset은 기존 `Python and regression checks`를 강제하며 코드 소유자 승인과 별도 신뢰 검사 결과는 아직 강제하지 않는다. B2-5에서 설치된 검사 제공자의 자격, 필수 검사 출처·대상 SHA 및 실패 시 병합 차단을 검증한다. Owner는 **Settings → Rules → Rulesets → 29395042**에서 대상 브랜치, Active, Require review from Code Owners, 승인 수와 필수 검사·제공자를 확인하고 **Settings → Collaborators**에서 두 계정의 역할을 확인할 수 있다. 설정 변경은 별도 승인 후 진행한다. [GitHub Ruleset 안내](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)

### B2-3A 실행 의존 경로와 승인 통제

QA07-001의 보완 범위는 `/scripts/`, 루트·하위의 `conftest.py`, pytest 진입점·설정 후보 및 Gitleaks 설정·제외 파일의 정확 경로다. 기존 세 보안 스크립트는 상위 규칙 뒤에 기존 소유자로 명시한다. 일반 기능 파일 전체에는 규칙을 추가하지 않는다. 이 범위는 소유자 리뷰 지정이다. 공개 파일 허용 정책과 후보 검사기의 독립 실행 경계는 별도 통제다. 실행기와 모듈 탐색 환경 격리는 QA03-A01·G1-B3/G1-C에서 다룬다.

`develop`에는 PR #11의 CODEOWNERS가 적용된다. `main`에는 해당 파일과 B2-1 정확 경로 예외가 없어 별도 승인된 통합에서 기준 경로 검사와 파일 도입 순서를 확인해야 한다. 공통 Ruleset을 강제하기 전에 양쪽 기준 브랜치의 파일·오류·리뷰 요청·유효 승인 경로와 복구를 각각 검증한다.

### B2-3B 플랫폼 시험과 B2-3C 복구 판단

개선 규칙이 대상 브랜치에 통합된 뒤 시험계획과 합성 변경의 범위를 PM·Owner가 승인한다. playage85 작성 후보와 Stockrec85 작성 후보를 각각 검증해 자동 리뷰 요청, 지정 소유자, 공식 리뷰 제출 기록, 일반 승인 효력과 코드 소유자 강제 충족 가능성을 별개로 기록한다. 현재 강제는 비활성이며 병합 차단 효력은 후속 검증 대상이다. 시험 PR 생성·계정 사용·리뷰·종료는 별도 승인 범위다.

교착 시 정상 승인 경로를 먼저 복구한다. 이 경로가 불가능하면 사전 승인된 제한 복구 주체 또는 사건별 별도 승인을 거친 정책 복구를 검토한다. 저장소 admin과 Ruleset 우회 권한은 따로 확인한다. 우회 주체가 조회되지 않으면 Owner가 실제 Ruleset 목록과 권한을 읽기 전용으로 확인한다. 복구 종료 후 독립 검토, 보호 설정 복원, 정상 승인과 필수 CI를 대조한다. 실패 시 강제 설정과 관련 운영을 보류한다.

### PM Review 15 후속 실행 경계

루트의 Python 파일에 대한 `/*.py`를 추가했다. 루트 후보 파일은 소유자 검토에 포함하며 `src/`의 일반 기능 모듈에는 이 규칙이 적용되지 않는다. 기존 `/pytest/` 패키지와 디렉터리·초기화·정확 규칙을 보존한다. 추가 루트 패키지는 실제 진입점 영향과 범위를 검토하고, 임의의 패키지까지 포괄하는 규칙은 현재 범위에서 사용하지 않는다. 로컬 시험은 명시적인 대소문자 구분을 적용한다. Windows 경로 충돌의 영향은 G3에서 실측한다.

QA08-001의 신뢰된 보안 실행·회귀 증빙과 QA08-002의 Windows 검증은 후속 설계·승인 항목이다. 보호 기준의 검사 도구·시험 목록과 후보 입력을 분리하고 검증된 환경·실행 SHA·실제 시험 결과를 각각 확인한다. 기존 필수 CI와 G1-B1 신뢰 런처는 현행 경계를 유지한다. 설계 이행과 B2-3B의 실제 플랫폼 리뷰 시험은 별도 승인 후 진행한다.

## 공식 GitHub 대조 기록

검토자는 GitHub의 공식 저장소와 PR 번호, 대상 브랜치, 현재 기준 SHA, 후보 HEAD와 Tree, 검토한 병합 대상 Tree를 대조한다. 병합 후보의 부모가 해당 기준과 후보이며 Tree가 승인 범위와 일치하는지 확인한다. 검토 기록에는 검사 증빙 SHA-256, 필수 CI Run·Job ID 및 성공한 SHA, 검토 주체, 최신 HEAD의 Owner 승인 리뷰 ID, Owner의 별도 최종 병합 승인 참조, UTC 확인 시각과 적용 범위를 남긴다.

병합 직전에 다시 대조한다. 기준·후보·Tree·검사 지문·승인 범위가 달라지거나 공식 대조를 완료할 수 없으면 기존 기록으로 병합을 승인하지 않는다. 변경된 범위를 다시 검사하고 필요한 리뷰와 승인을 받는다. 로컬 검사기의 `official_metadata_verified=false` 계약은 유지한다. 외부 기록은 별도로 작성하며 이 단계의 검사기는 상태 게시나 GitHub 인증을 수행하지 않는다.
