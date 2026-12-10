# 데이터 수집 항목 및 논리 스키마

Phase 0 설계안이다. 후보 저장 계층은 비공개 원천 응답, 정규화 Parquet, 조회용 DuckDB다. 원천 보존 기간과 재배포 범위는 제공처 계약을 따른다. 공개 저장소에는 코드, 스키마·진행 문서와 검증 가능한 비식별 요약을 보관한다.

## 원천에서 수집할 항목

| 데이터 | 필수 항목 | 비고 |
| --- | --- | --- |
| 종목과 달력 | 티커·ISIN·시장·시장 구간·업종·상장/폐지·거래정지·휴장·단축장 | 종목명·코드·업종 변경 이력과 거래소별 세션 포함 |
| 일봉·분봉·지수 | 시가·고가·저가·종가·거래량·거래대금·시장·구간·시각·수정 여부 | 단타는 1·5분봉, 스윙은 일봉 중심. 지수 항목이 원천에 없으면 NULL |
| 기업행위와 수급 | 분할·배당 등 발표·효력 시각과 비율, 투자자별 매수·매도 | 원주가와 조정 가격을 분리하고 공개 지연을 저장 |
| 공시·재무 | 법인코드·접수번호·일시의 정밀도·원문 식별자·정정 관계, 보고 기간·연결 구분·값·단위 | 공시 날짜만 확보한 경우 장중 신호에 사용하지 않음 |
| 선택 수집 | 실시간 체결·호가·거래 가능 상태, 과거 호가·틱 | 계약과 범위를 검증하고 원천별 공백과 시계 오차 기록 |

## 테이블 계약

가격·금액은 단위가 명확한 정밀 수치, 거래량은 정수, 코드는 선행 0을 보존하는 문자열이다. 시각은 UTC로 저장하고 거래일과 화면 표시는 Asia/Seoul 기준이다. 관측 테이블에 공통으로 `source_id`, `batch_id`, `available_at`, `ingested_at`, `revision`을 둔다. 제공 시각을 알 수 없는 행은 `available_at`을 NULL로 유지하고 시점 기반 특징에서는 제외한다. Phase 4 봉 관측은 공급처 공개 시각을 추정하지 않는다. 실제 수신 및 확정·검증 시각을 증빙할 수 있을 때 사용 가능 시각을 기록한다.

| 테이블 | 기본 키 또는 고유 키 | 주요 필드 |
| --- | --- | --- |
| `sources`, `ingest_batches` | `source_id`, `batch_id` | 제품·TR·버전, 요청 범위·페이지·결과·건수·해시·비공개 원천 위치, 재시도 및 제외 사유 |
| `instruments`, `instrument_history` | `instrument_id`, `(instrument_id, valid_from, source_id, revision)` | ISIN, 티커·시장·업종·법인코드·상장/폐지, 유효 구간 `[valid_from, valid_to)` |
| `trading_sessions` | `(venue, session_date, segment, source_id, revision)` | 개장·종료, 휴장 및 구간 상태 |
| `price_bars` | `(instrument_id, venue, segment, interval, bar_start, price_basis, source_id, revision)` | 종료 시각, OHLCV·거래대금·통화·품질, 파생봉의 부모 데이터 버전 |
| `instrument_events`, `corporate_actions` | `(source_id, event_key, revision)` | 종목, 사건 종류, 공개 및 효력 시각, 거래정지 구간 또는 조정 비율·현금배당 |
| `investor_flows` | `(subject_id, trade_date, investor_type, venue, source_id, revision)` | 종목·시장·업종 기준 매수·매도 거래량 및 금액 |
| `filings`, `financial_facts` | `(source_id, receipt_no, revision)`, `(source_id, receipt_no, scope, statement, concept, context_key, revision)` | 공시 종류·접수일·시각 정밀도·정정 대상, 기간·단위·통화·보고값 |
| `market_ticks` | `(source_id, instrument_id, venue, session_date, event_key, revision)` | 선택 수집. 시각·시퀀스·체결 또는 호가 레벨 |
| `quality_issues` | `issue_id` | 배치·대상·시각 범위·검사 코드·심각도·처리 기록 |
| `datasets`, `experiment_runs` | `dataset_id`, `run_id` | 스냅샷과 파일 해시, 코드·전략 버전, 분할·비용 정책, 실행 설정과 난수 시드 |
| `features`, `labels`, `recommendations` | 각각 `(dataset_id, engine, instrument_id, decision_at, spec_version)`, 추천에는 `run_id` 사용 | 입력 기준 시각, 특징, 라벨 실현 시각, 순위·추정값·추천 보류 사유 |
| `simulated_orders`, `simulated_fills` | `(run_id, order_id)`, `(run_id, order_id, fill_id)` | 신호·주문·체결 시각, 가격·수량·비용 및 미체결·부분 체결 이력 |

동일 원천·자연키·내용 해시는 재적재 시 중복 삽입하지 않는다. 내용이 달라지면 새 버전을 남긴다. 실제 가용 시각과 수집 시각을 구별하고, 당시 볼 수 있었던 버전을 고른다. 실시간 재현은 실제 수신·처리 지연도 적용한다. 5분 파생봉은 KRX 세션 경계 안의 완료된 1분봉을 순서대로 집계하고 결손 구간과 무체결 구간을 구분한다. 거래소·세션·수정 주가 기준이 다른 봉은 같은 시계열에 혼합하지 않는다.

## Phase 1 보완 · 장중 수급

일별 확정 수급과 장중 발표·추정 수급은 다른 관측치다. `investor_flow_observations`의 논리 키는 `(source_id, subject_id, venue, segment, trade_date, window_type, provider_event_key, investor_type, quantity_kind, revision)`이다. 날짜나 이벤트 키가 미확인인 원천 행은 검역 데이터로 저장하고 키가 갖춰진 분석 테이블로 넣지 않는다.

| 필드 | 계약 |
| --- | --- |
| `trade_date`, `source_clock`, `observed_at` | 거래일은 KST, 공급처 원시 시각과 실제 관측 시각은 따로 저장한다. 시·분·초만 있고 거래일 근거가 없으면 `observed_at`은 NULL |
| `window_type`, `window_start`, `window_end` | 구간, 장중 누계, 일별 확정을 명시한다. 관측 시각·구간 길이·누적 초기화 경계가 규정되지 않으면 임의 확정 금지 |
| `source_published_at`, `received_at`, `available_at` | 공급처 공개, 실제 수신, 당시 모델에서 사용 가능한 시각을 구분한다. 역사 재조회에서는 수신 시각으로 과거 가용성을 소급하지 않는다 |
| `quantity_kind`, `source_unit`, `amount_krw`, `shares` | 매수·매도·순매수 구분, 공급처 원단위 보존. 키움 백만원 금액은 정수 KRW로 환산. 수량과 금액을 별도 필드로 관리 |
| `is_estimate`, `supersedes`, `clock_precision`, `source_request_id`, `quality_flags` | 추정·확정, 정정 관계, 시각 정밀도, 수집 이력과 누락 원인을 기록한다. 정보가 없으면 미확인 |

순차 이벤트의 중복, 기준 시각보다 늦은 관측, 비정상 시간, 단위 혼용, 음수 순매수와 잘못된 음수 체결량을 구분한다. 공급처 원시 시각만 가진 행은 사용 가능 시각이 확인될 때까지 장중 백테스트에서 제외한다.

Phase 1 검증 도구의 로컬 SQLite는 표본 단위의 실행 체크포인트다. 공급처·API/패키지 버전·작업 키·수집시각과 결과를 보관한다. 가격 응답은 거래소·세션·가격 기준·봉 시각 관례를 구분하고, 실제 가용 시각과 종료 경계가 확인되기 전에는 연구용 특징을 생성하지 않는다.

## Phase 4 · 봉의 수신·정정·가용 시각

새 관측 장부 `pilot-bar-evidence.sqlite3`는 저장소 밖에 둔다. 기존 역사 적재의 `price_bars.available_at`을 소급 수정하지 않는다.

| 테이블 | 키와 계약 |
| --- | --- |
| `response_bodies` | `response_sha256`으로 원천 응답 바이트를 고정한다. 인증 응답은 저장 대상에서 제외한다. |
| `response_receipts` | `batch_id`는 공급처·대상 종목/시장·거래일·수신 시각·응답 SHA로부터 계산한다. 어댑터 버전과 실제 수신 시간을 보관한다. |
| `observations` | 공급처·종목·거래일·봉 라벨별로 값이 달라지면 `revision`을 증가시킨다. 같은 버전의 재관측과 이후 검증 시각을 함께 보존한다. `bar_starts_at`, `bar_ends_at`, `received_at`, `checked_at`, `ingested_at`, `available_at`은 UTC다. |
| `source_published_at` 및 검증 영수증 | 공급처가 그 봉 버전의 공개 시각을 제공하지 않으면 NULL이다. 봉 종료, 실제 수신, 검증 완료, 장부 적재 순서와 봉 SHA·달력 SHA·응답 영수증을 확인한다. 대조용 KRX 응답은 `reference_batch_id`로 연결한다. |
| `available_at` | 실제 수신한 봉이 확정 근거를 만족할 때 검증·적재 후의 사용 가능 시각이다. KIS의 KRX 대조가 다음 날 이뤄지면 다음 날 실제 처리 시각을 사용한다. 미확인·불일치는 NULL을 보존한다. |
| 오프라인 입력 | `pilot4-observations-v2`는 원천·봉 해시를 검증하고 그 기준 시각까지 확인된 정정 버전과 공식 명부·거래일을 고정한다. 검증된 버전을 `available_at` 순서로 재생하고, NULL 행을 내보내지 않는다. |

[Phase 4 보고서](PHASE4_REPORT.md)
