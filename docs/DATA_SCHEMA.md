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

가격·금액은 단위가 명확한 정밀 수치, 거래량은 정수, 코드는 선행 0을 보존하는 문자열이다. 시각은 UTC로 저장하고 거래일과 화면 표시는 Asia/Seoul 기준이다. 관측 테이블에 공통으로 `source_id`, `batch_id`, `available_at`, `ingested_at`, `revision`을 둔다. 제공 시각을 알 수 없는 행은 `available_at`을 NULL로 유지하고 시점 기반 특징에서는 제외한다. 별도의 보수적인 가용 시각을 추정했다면 산출 규칙과 근거를 남긴다.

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
