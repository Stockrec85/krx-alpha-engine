# Phase 3 오프라인 백테스트 엔진

`scripts/run_backtest.py`는 검증된 Phase 2 Parquet 스냅샷과 비공개 공식 종목 명부 DB를 읽는다. `--cached-only`가 기본값이다. 종목마다 초기 현금 1천만 원을 따로 부여하고, 정수 수량으로 종목별 한 포지션만 보유한다. 용도는 단타·스윙 참조 규칙의 연구 검증이다.

## 재생과 체결

1. 기존 `pilot_snapshot.py`로 매니페스트의 SHA-256, 파일별 SHA-256 및 논리 행 해시를 검증한다. 데이터 일자와 종목 범위, 가격 주기, 거래일별 원주가 커버리지와 공식 명부를 확인한다. `historical_universe.py`의 기준일별 코스피·코스닥 공식 명부와 ISIN으로 상장·이전·상폐를 적용한다. ISIN이 바뀌면 특징 이력을 초기화하고 다른 ISIN으로 체결하지 않는다. 명부의 최초 공개 시각은 확인하지 못했으므로 명부는 유효일에 따른 종목 식별과 체결 검증에 사용한다.
2. `engine.py`는 시가 체결, 봉 가용, 일별 평가 이벤트를 시각순으로 재생한다. 시각이 같으면 이미 예약한 시가 체결을 공개 이벤트보다 먼저 처리한다. 전략에는 `max(봉 종료 시각, available_at)`까지 확인된 관측만 들어간다. 가용 시각이 없는 봉은 특징과 종가 평가에서 제외한다. 정정 봉은 해당 버전이 수집된 시각보다 앞서 전략에 제공하지 않는다.
3. 단타는 신호 시각보다 엄격히 뒤의 첫 예정 분봉 시가에 진입하고 장 종료 동시호가 전 마지막 완전한 연속매매 봉의 시가에서 당일 청산한다. 스윙은 신호가 다음 거래일 시가 전에 확인되면 그 시가에 진입하고, 기본 보유 5거래일 뒤 시가에 청산한다. 설정 가능 보유 기간은 2~20거래일이다. 예정 시가가 없거나 해당 봉 거래량이 0이면 미체결로 집계한다. 미청산 포지션은 미완결로 표시하고 사후 가격으로 대체하지 않는다.
4. `costs.py`는 매수 시가에 0.05%를 더하고 매도 시가에서 0.05%를 뺀다. 매수·매도 각각 슬리피지 반영 체결 대금의 0.015%를 수수료로 차감한다. `portfolio.py`는 현금, 수량, 평가액, 비용 후 순손익을 계산한다. 일별 자산은 장 마감 시각에 기록한다. 그때 가용한 마지막 가격으로 보유 포지션을 평가한다.

## 참조 전략과 판정

| 전략 | 신호 | 최소 준비 관측 |
| --- | --- | --- |
| 단타 `day_vwap_rvol_v1` | 당일 키움 5분봉의 전형가격 `(고가+저가+종가)/3`을 거래량으로 가중한 VWAP을 종가가 돌파하고, 해당 시각 거래량이 이전 5거래일 같은 구간의 중앙값의 1.5배 이상 | 직전 5일의 동일 시간대 관측과 당일 개장부터 신호 봉까지 연속 관측 |
| 스윙 `swing_trend_pullback_v1` | 20일 SMA 상승, 종가가 SMA 위 3% 이내, 직전 5일 고점 대비 2~8% 하락 후 전일 종가보다 반등 | 연속 25거래일의 거래량이 양수인 일봉 |

새 전략은 `strategy/base.py`의 `Strategy` 인터페이스로 신호 시점과 입력을 선언하고 `should_enter`를 구현한다. 단타는 신호가 없는 날 현금을 유지한다.

- 수익률은 기말 자산의 초기 자산 대비 변화율이다. MDD는 초기 자산을 포함한 일별 자산곡선에서 고점 대비 최대 하락률의 크기다. 승률은 순손익이 양수인 완료 거래 비율이며, PF는 순이익 합계 ÷ 순손실 절댓값 합계다. 손실 표본이 없는 PF는 `no_losses` 상태와 함께 `null`로 저장한다.
- 완료 거래가 30건 미만이면 점수를 산출하지 않고 `not_run`으로 판정한다. 30건 이상이고 미해결 청산이 있으면 `blocked`다. 나머지는 점수 60점 미만 또는 PF 1.3 미만이면 `terminated`다. 손실이 없고 순이익이 있는 표본은 PF 요건을 충족한 것으로 집계한다.
- 점수 공식은 이번 참조 구현에서 정했다. PF 1.3에 선형으로 도달할 때 최대 40점, MDD 0%에서 30점이며 30%까지 선형 감소, 승률 50%까지 최대 20점, 완료 거래 100건까지 최대 10점이다. 네 항목을 합산해 소수 둘째 자리까지 기록한다.

## 실행과 출력

```bash
python -m pip install -e '.[pilot,test]'
python scripts/snapshot_phase2.py --private-dir "$KRX_PRIVATE_DIR"
python scripts/run_backtest.py --private-dir "$KRX_PRIVATE_DIR" --snapshot-id "$DATASET_ID" \
  --universe-db "$KRX_UNIVERSE_DB" --cached-only --universe pilot4 --strategy day
python scripts/run_backtest.py --private-dir "$KRX_PRIVATE_DIR" --snapshot-id "$DATASET_ID" \
  --universe-db "$KRX_UNIVERSE_DB" --cached-only --universe pilot4 --strategy swing
```

`--universe pilot4`는 삼성전자(005930), 셀트리온(068270), 테크윙(089030), 퓨쳐켐(220100)의 키움 5분봉·KIS 일봉을 사용한다. 기존 비공개 `market.duckdb`는 위 명령으로 해시 검증용 스냅샷을 생성할 수 있다. `repo-pilot4`는 동일한 파일럿을 가리키는 호환 별칭이다. 스냅샷이 하나면 ID를 생략할 수 있다. 공식 명부 기본 경로는 비공개 디렉터리의 `universe.duckdb`다.

`backtest-runs/<run_id>/` 아래 `trades.json`, `equity_curve.json`, `summary.json`을 기록한다. `summary.json`에는 스냅샷 ID, 개별 파일 해시, 공식 명부 스냅샷 ID, 코드 해시, 런타임 버전, 비용과 전략 설정을 저장한다. 분석 보류는 종료 코드 `2`, 입력 검증을 마친 실행은 표본 미달 결과를 포함해 종료 코드 `0`으로 구분한다. 저장소의 `data/backtest_summary.json`은 공개 가능한 집계만 담는다.

## 검증 한계

- 분봉 범위는 KIS 당일 사용과 키움 약 12개월로 둔다. 단타 입력은 키움 원주가 5분봉이다. 연속매매 구간에서 5분 격자와 맞지 않는 타임스탬프를 거부하고, 빈 시간대는 보간 없이 유지한다.
- 시가는 OHLCV 기반 체결 대용값이며, 양수 거래량은 해당 봉에 거래가 있었음을 뜻한다. 첫 호가·변동성완화장치·가격제한·체결 가능 수량·부분 체결·시장충격과 호가 단위는 재현하지 못한다. 거래량 0과 가격 결손은 모두 체결 불가이며 제공된 시세만으로 거래정지와 무체결의 원인을 확정할 수 없다.
- 세금과 기업행위에 따른 수량·현금 조정, 비용 민감도, 통계적 신뢰구간, 워크포워드·독립 홀드아웃은 추가 데이터와 검증이 필요한 항목이다. 현재 진단 파일럿의 가용 시각과 상장 경계 실거래 재현 한계는 별도 보고서에 기록했다.

[Phase 3 검증 보고서](PHASE3_REPORT.md) · [백테스트 기준](BACKTEST_RULES.md)

## Phase 4 관측 봉 재생

`observe_pilot_bars.py`의 `--collect`는 실행 당일 KST의 파일럿 4종목을 관측한다. 이전 거래일의 공식 KRX 대조가 늦어졌다면 `--verify-pending`으로 당시 보관한 KIS 응답을 확인한다. 아래에서 `KRX_SESSION_FILE`은 공식 출처를 `basis`에 기록하고 `sessions`에 날짜별 `date`, `status`, `open`, `close`를 넣은 거래일 파일이다.

```bash
python scripts/observe_pilot_bars.py --private-dir "$KRX_PRIVATE_DIR"   --date "$KRX_TRADE_DATE" --session-file "$KRX_SESSION_FILE" --collect
python scripts/observe_pilot_bars.py --private-dir "$KRX_PRIVATE_DIR"   --date "$KRX_TRADE_DATE" --as-of "$CUTOFF_WITH_OFFSET"
python scripts/export_pilot_replay.py --private-dir "$KRX_PRIVATE_DIR"   --session-file "$KRX_SESSION_FILE" --universe-db "$KRX_UNIVERSE_DB"   --from "$FIRST_DAY" --to "$LAST_DAY" --as-of "$CUTOFF_WITH_OFFSET"
python scripts/run_backtest.py --private-dir "$KRX_PRIVATE_DIR"   --replay-input "$REPLAY_INPUT" --strategy day
```

내보내기가 출력한 `input` 경로를 `REPLAY_INPUT`으로 사용한다. 스윙은 `--strategy swing`으로 바꾼다. 입력은 비공개 경로의 SHA-256으로 고정한다. 정정본은 각 검증 시각에 전략 이력을 갱신하며, 모의 체결 대용가는 처음 검증된 버전의 시가를 사용한다. 최초 검증이 없거나 공식 명부가 기준 시각까지 확보되지 않은 구간은 성과를 산출할 수 없다. [Phase 4 보고서](PHASE4_REPORT.md)
