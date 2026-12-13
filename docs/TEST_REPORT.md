# 자동 테스트와 실데이터 검증 보고

| 검증 | 증거 |
|---|---|
| 기존 Codex 작업본 재검증 | 2026-12-12 전체 테스트 **95건 통과**. Python 3.12.14, DuckDB, 시스템 Chromium |
| 공식 기준 + 운영 브랜치 | PM Review 05 기준 잠금 의존성, Python 3.12.14, 시스템 Chromium, Gitleaks 8.28.0으로 **129건 통과** |
| 통합 호환성 | 기존 보존 소스와 운영 변경을 격리 작업본에서 조합해 같은 의존성으로 **142건 통과**. 로컬 3분봉과 P0/P1 회귀 포함 |
| 실데이터 5분봉 | 기존 Phase 2 보고서의 실측 및 SHA 검증 기록 |
| 새 파생 3분봉 | 모의 HTTP E2E. 실전 인증 `kiwoom_3`으로 BLOCKED |
| 100종목·forward 독립 성과 | 새 실측 결과 미확보, BLOCKED |

```sh
uv sync --locked --extra pilot --extra test
uv run --no-sync playwright install chromium
uv run --no-sync python -m pytest -q
python scripts/check_public_paths.py
python scripts/check_repository_security.py  # Gitleaks 필요. HEAD와 모든 로컬 참조의 접근 가능 이력 검사
git diff --check
```

## CI 검증 범위

| 검증 | 근거 |
|---|---|
| Python과 패키지 재현성 | Python 3.12.14, uv 버전과 `uv.lock` 검사 |
| 데이터·전략 계약과 스키마 | `tests/test_interface_contracts.py`, 저장·스냅샷·명부 테스트 |
| 시점·모집단 방어 | 백테스트·historical universe·관측 replay·forward 테스트 |
| 백테스트 재현성과 기존 기능 | 스냅샷 해시, 전략 실행, 대시보드와 회귀 테스트 |
| 미해결 청산·특별 거래일 | 엔진과 지표, 세션 캘린더, 가격 감사 테스트. 보존 브랜치에 P0/P1 강화 및 3분봉 E2E가 추가돼 있다 |
| 비밀·비공개 파일 검사 | 확인된 기준 이후 이력을 검사하고 기준을 확인할 수 없으면 전체 접근 가능 이력을 검사한다. Gitleaks redaction, 경로·객체 검사, `.env.example` 허용값 검사를 사용한다. `tests/test_public_paths.py`가 다른 참조의 중간 커밋, 위장 파일, 얕은 체크아웃, 중간 커밋에만 남은 합성 토큰을 검증한다. CI는 실제 인증정보와 공급처에 접근하지 않는다. [정책과 탐지 한계](../SECURITY.md) |

모든 pytest 테스트에는 합성 또는 모의 입력을 사용한다. 실제 데이터 검증의 결과와 증빙은 별도 보고서에 기록한다. [Phase 2 실측](PHASE2_PILOT.md) · [Phase 4 증빙 범위](PHASE4_REPORT.md)
