# 데이터 인터페이스 계약

규격 변경은 Issue에서 생산자와 소비자를 지정하고 계약·테스트를 함께 수정한다. 기존 물리 스키마와 필드는 [DATA_SCHEMA.md](DATA_SCHEMA.md)가 기준이다.

Meta Muse는 데이터 계약 구현과 합성 검증을 담당하며, 실제 API 인증·수집·비공개 원장 검증은 승인된 Codex Cloud에서 수행한다. 자료형, NULL 허용, 시간대, 값의 의미 및 소비자 호환성 검증 확대는 [GOV-QA-07 후속 백로그 #5](https://github.com/Stockrec85/krx-alpha-engine/issues/5)에서 추적한다.

| 경계 | 계약 |
|---|---|
| 공급처 수신 → 정규화 | KRX 공식 데이터, KIS와 키움은 소스와 adapter version을 구분한다. 시세는 venue, ticker, 거래일, 시간대가 있는 봉 시작·종료, 가격 기준, interval, OHLCV와 revision을 기록한다. 가격·거래량 단위 및 발생 시각은 공급처 근거가 필요하다. |
| 명부 → 전략 | 거래일별 snapshot ID, 출처, ticker·ISIN·시장과 영수증을 보존한다. 현재 명부로 과거 결측을 채우지 않는다. 날짜별 검증 입력의 ID·ticker·ISIN 모호성은 차단한다. |
| 거래일 | KRX의 확인된 개·폐장과 휴장 근거를 사용한다. 미등재 날짜는 처리 보류한다. 파생 분봉은 원천 interval, 집계 조건 및 버전이 추적되어야 한다. |
| 시점 | `available_at`에는 실제 사용 가능했던 해당 버전 시각을 사용한다. 미확인은 NULL을 유지하고 신호 입력에서 제외한다. 수신·검증 시각을 소급 생성하지 않는다. |
| 스냅샷 → 백테스트 | manifest의 dataset ID, 파일 SHA-256, 논리 해시, 범위, 달력, 소스와 명부 ID를 검증한다. 5분봉과 3분봉은 source와 버전을 구분한다. Forward에는 cutoff, 입력 지문, 영수증 및 동결 시각을 보존한다. |

공유할 데이터는 승인된 비공개 경로로 전달한다. 각 환경은 동일 manifest와 파일 SHA-256을 로컬에서 대조하고 `scripts/snapshot_phase2.py --private-dir <path> --verify <dataset-id>`로 검증한다. GitHub에는 정책상 공개 가능한 ID, 해시, 기간, 스키마 버전과 결과만 보고한다. 공유 권한이 없으면 같은 합성 fixture와 테스트를 사용하고, 실데이터 비교 상태를 `BLOCKED`로 남긴다. Dataset ID가 같아도 파일 SHA 검증 결과를 별도로 기록한다.
