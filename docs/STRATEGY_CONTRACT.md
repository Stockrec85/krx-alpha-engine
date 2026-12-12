# 전략과 엔진 사이의 계약

기준 구현은 `src/krx_alpha/strategy/base.py`의 `Strategy`, `SignalContext`, `Bar`, `Session`이다.

- 전략은 `name`, `cadence`, `interval_minutes`, `hold_sessions`, `signal_clock`, `inputs`, `history_limit`과 `should_enter(context) -> bool`을 제공한다. 전략과 파라미터를 실행 provenance에 고정한다.
- `SignalContext`는 `as_of`, 이미 완료·가용한 봉 이력, 세션 목록과 세션 인덱스를 전달한다. 봉의 가용성이 미확인이거나 `max(ends, available_at)`이 평가 시점보다 늦으면 전략에서 읽을 수 없다.
- 전략은 신호만 반환한다. 체결, 비용, 수량, 강제 청산, 미해결 청산 처리, 명부·ISIN 확인은 엔진이 맡는다. `available_at`이 없는 봉이 체결 프록시로 사용될 수 있는 기존 경로의 적용 범위는 별도로 검토한다.
- Holdout과 forward 입력 컷오프, 동결 결정을 보존한다. 참조 전략의 변경과 스코어·평가 조건 변경은 승인된 Issue와 동일 조건의 재현 검증을 거친다.

[백테스트 규칙](BACKTEST_RULES.md) · [엔진 실행 방법](BACKTEST_ENGINE.md) · [검증 범위](TEST_REPORT.md)

계약 변경 시 필드 자료형과 의미, NULL, 시간대 및 정상 진입점의 하위 호환성 검증은 [후속 백로그 #5](https://github.com/Stockrec85/krx-alpha-engine/issues/5)에서 추적한다.
