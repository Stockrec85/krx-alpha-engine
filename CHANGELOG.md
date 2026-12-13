# 변경 이력

## Unreleased · Issue #1

- Quality Gate Register에 G0~G8, 공통 독립 QA·운영 감시, 남은 검증 조건 및 Owner 승인 절차를 기록한다. [Quality Gate Register](docs/QUALITY_GATE_REGISTER.md)

## 360fb39 · 개발 거버넌스 및 CI

- 3개 개발 환경의 브랜치·PR 운영, 소유권과 인수인계 양식, 데이터·전략 계약 및 자동 테스트 기준을 추가한다.
- PR #2 병합 후 CI 129건 통과와 브랜치 보호를 검증해 PM이 G0을 승인했다. 기존 Codex P0/P1과 파생 3분봉 작업은 소스 보존본을 확보했다. 해당 구현의 리뷰·통합은 별도 작업으로 추적한다. 보존 범위는 [현황 감사](docs/INTEGRATION_AUDIT.md)를 참조한다.

## 5864b18 · 기존 기준

- KRX·브로커 데이터, 4종목 5분봉 파일럿과 historical universe 계획, 오프라인 엔진 및 forward 가용성 관측이 포함돼 있다. [개발 경과](docs/PROJECT_STATUS.md)
