# KRX Alpha Engine 공동 개발 규칙

공식 코드와 상태는 [Stockrec85/krx-alpha-engine](https://github.com/Stockrec85/krx-alpha-engine)의 승인된 `main`이 기준이다. `develop`에서 통합을 검증한다.

## 시작과 종료

1. [현황](docs/PROJECT_STATUS.md), [로드맵](docs/ROADMAP.md), [아키텍처와 소유권](docs/ARCHITECTURE.md), [인수인계](docs/HANDOFF.md), 승인된 Issue를 확인한다.
2. 실제 원격 기준과 로컬 HEAD, 미커밋 변경, 테스트 기준을 비교한다. 기존 작업은 보존하고 작업별 기능 브랜치를 사용한다.
3. 역할을 넘는 변경과 인터페이스 변경은 별도 Issue와 공동 리뷰를 거친다. 데이터·전략 계약을 버전 관리한다. [데이터 계약](docs/DATA_CONTRACT.md) · [전략 계약](docs/STRATEGY_CONTRACT.md)
4. [검증 절차](docs/TEST_REPORT.md)를 실행한다. 모의 데이터와 실측 결과를 구분하고 제출 양식으로 PR에 기록한다. `main` 직접 수정·푸시, 강제 푸시, 사용자 변경 삭제를 금지한다.
5. 비공개 데이터·인증정보와 실주문 제한을 준수한다. [보안 정책](SECURITY.md)

Meta Muse는 데이터 코드와 합성 테스트, GPT Dot은 연구와 독립 성과 검증을 담당한다. Codex Cloud는 엔진·통합과 승인된 환경의 실제 API 인증·수집·비공개 DB 및 실데이터 검증을 담당한다. 브랜치 및 리뷰 절차는 [형상관리](docs/GIT_WORKFLOW.md)를 따른다.
