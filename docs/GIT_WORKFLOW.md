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

## GitHub 권한 및 대체 통제

공개 저장소는 GitHub Free에서도 보호 브랜치를 사용할 수 있다. 현재 연결의 관리자 권한이 없어 보호 적용은 **BLOCKED**다. 마지막 확인에서 `main`과 `develop`은 미보호였고 상세 조회는 HTTP 403이었다.

Owner 또는 관리자는 저장소 **Settings → Rules → Rulesets**에서 활성 브랜치 규칙을 만들고 `main`·`develop`을 대상으로 선택한다. **Require a pull request before merging**, 승인 1건 이상, 필수 상태 검사 **Python and regression checks**, force push 및 삭제 차단을 설정한다. 직접 변경이 가능한 bypass 권한도 검토한다. 적용 후 대상 브랜치와 필수 검사가 활성화됐는지 확인한다.

적용 전에는 작업자 브랜치만 쓰고, 통합 담당자가 CI 결과와 독립 리뷰를 확인한 뒤 GitHub PR로 병합한다. 이 절차는 운영 통제이며 GitHub의 직접 푸시를 기술적으로 차단하는 보호 규칙은 관리자 설정을 통해 활성화한다. [GitHub 보호 브랜치 안내](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)

모든 PR에는 Issue 링크, 변경 파일과 테스트, 실데이터 결과, 데이터셋 ID 또는 미검증 이유, 의존성 및 다음 작업을 기록한다. [제출 양식](HANDOFF.md)
