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


## 공개 Push와 신뢰 검사기 최초 도입

작업 브랜치를 공개하기 전에 검토한 보호 기준 SHA의 검사기로 대상 커밋 및 새로 공개되는 전체 이력을 검사하고 파일의 출처를 확인한다. 보안 증빙에는 기준 SHA, 후보 HEAD·Tree, 검사 결과 및 검증 주체를 기록한다.

G1-B1의 최초 도입 PR은 이전 보호 기준 검사, 신규 검사기의 격리 회귀, 기존 필수 GitHub CI, Claude 독립 QA, PM 검토, Owner 공식 승인 및 별도 병합 승인 순서를 따른다. 새 검사 결과로 기준이 자동 전환되지 않으며 병합 후 CI와 실제 Tree를 확인한 뒤 승인된 기준 전환만 적용한다. 실행 증빙과 외부 결정은 구분한다. [보안 검사 절차](../SECURITY.md)

별도 검사기 결과의 `official_metadata_verified=false`는 로컬 객체와 제출된 후보 정보만 확인했음을 뜻한다. Owner 승인과 공식 PR·HEAD·기준 및 실제 병합 대상 Tree를 검토 기록에서 별도로 대조한다. 승인 모드 성공(exit 0)과 진단 모드 성공(exit 3)을 구분하고 JSON의 모드·검사 상태·바인딩과 외부 승인까지 확인한다.
