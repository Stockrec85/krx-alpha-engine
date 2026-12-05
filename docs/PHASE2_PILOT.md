# Phase 2 통합 적재 파일럿

승인 범위는 삼성전자(005930), 셀트리온(068270), 테크윙(089030), 퓨쳐켐(220100)의 2025-12-01~2026-12-04 KRX 시세다. 키움 실전 `ka11080` 원주가 5분봉과 KIS 실전 `FHKST03010100` 원주가 일봉을 사용한다. 사용자 확인에 따라 개인 연구용 원본 가격과 정규화 결과를 저장소 밖 비공개 Cloud 경로에 보관한다. [Phase 1 검증](PHASE1_REPORT.md)

## 실행과 재처리

Python 3.12를 사용한다. 기존 Cloud 비밀 변수와 읽기 전용 API 설정은 [공급처 설정](API_SETUP_GUIDE.md)을 따른다.

```bash
python -m pip install -e '.[pilot,test]'
: "${KRX_PRIVATE_DIR:?Set a private directory outside the repository}"
python scripts/ingest_phase2.py --private-dir "$KRX_PRIVATE_DIR"
python scripts/ingest_phase2.py --private-dir "$KRX_PRIVATE_DIR" --cached-only
```

기본 실행은 기존 체크포인트를 재사용하고 비어 있는 작업만 조회한다. `--cached-only`는 저장된 응답으로 DB를 적재하거나 다시 구성한다. `--refresh`는 승인된 종목과 기간을 다시 조회한다. 실패한 요청은 실행 ID와 공급처·종목·요청 범위·오류 코드로 검색할 수 있다. 다음 기본 실행에서 누락된 체크포인트는 재시도한다.

`market.duckdb`에는 통합 조회 테이블이, `checkpoints/phase1.sqlite3`에는 재처리용 정규화 공급처 응답이 들어간다. Cloud 환경 교체 뒤 이 경로의 보존 여부는 별도로 확인해야 한다.

## 적재와 조회 규칙

- KIS 일봉은 61일 이하로 쪼개 요청한다. 키움 분봉은 마지막 거래일을 기준으로 연속조회하고 공급처의 종료 응답을 확인한다. 페이지 상한, 커서 정체, 빈 응답, 시각·가격 검사 실패는 작업 실패로 기록한다.
- 수신된 배치에는 공급처, 어댑터 버전, 요청 날짜, 수집 시각과 내용 해시를 기록한다. 같은 배치를 다시 적재하면 가격 행을 추가하지 않는다. 새 배치에서 같은 봉의 시세 값이 달라지면 새 버전을 추가하고 `current_price_bars`는 최신 수집본을 보여 준다.
- 분봉은 원래 한국시간 라벨과 UTC 시간값을 함께 저장한다. 일봉은 거래일을 사용한다. 공급처 공개 시각이 확인되지 않은 `available_at`은 NULL이다. 2026-01-02와 2026-11-19의 개·폐장 변경을 출처와 함께 등록했고, 나머지 날짜의 분봉은 공급처 정규장 구분을 보존한다. 수능일 15:30은 접속매매, 16:30은 종가 단일가로 분류한다. [연초 개장 안내](https://securities.koreainvestment.com/main/customer/notice/Notice.jsp?cmd=TF04ga000002&num=45922) · [수능일 유가증권시장 안내](https://kind.krx.co.kr/external/2026/11/05/000141/20261105000216/99303.htm) · [수능일 코스닥시장 안내](https://kind.krx.co.kr/external/2026/11/05/000145/20261104001218/70780.htm)
- `daily_source_coverage`는 종목·거래일별 공급처 행 수를 기록한다. 관측이 없는 장중 시각은 자동으로 채우지 않는다.

```sql
SELECT ticker, count(*) AS shared_days
FROM daily_source_coverage
WHERE kis_daily_rows > 0 AND kiwoom_five_rows > 0
GROUP BY ticker
ORDER BY ticker;
```

## Cloud 검증 결과

| 종목 | 공통 거래일 | KIS 일봉 | 키움 5분봉 |
| --- | ---: | ---: | ---: |
| 삼성전자 | 248 | 248 | 19,029 |
| 셀트리온 | 248 | 248 | 19,030 |
| 테크윙 | 248 | 248 | 19,059 |
| 퓨쳐켐 | 248 | 248 | 18,987 |
| 합계 | 992 | 992 | 76,105 |

기존 체크포인트 32개 재적재와 두 API의 32개 작업 재조회에서 모두 가격 버전 추가가 0건이었다. 4종목의 수능일 15:30과 16:30 라벨이 각각 접속매매와 종가 단일가로 분류되는 것도 조회했다. 회귀 테스트에서는 수정된 가격이 새 버전으로 저장되고, 쓰기가 실패하면 해당 배치가 롤백되는지 검증했다.

## 거래일 대조와 고정 데이터셋

KRX 운영 규칙·공휴일 자료·별도 시장 운영 공지로 파일럿 기간의 369일을 구성했다. 표준 일정 개장 246일, 공지로 확인한 시간 변경 개장 2일, 주말 104일, 별도 휴장 17일이다. 종목별 248개 예정 개장일에 두 공급처가 모두 거래일 데이터를 반환했다. 달력 기준 누락 개장일과 휴장일 시세는 각각 0건이다. 표준 개장일의 시각은 시장 운영 규칙의 예정 시각이다. 종목별 장중 거래정지, 변동성완화장치 발동 및 실제 무체결 여부는 포함하지 않는다. [KRX 휴장·거래일 규칙](https://global.krx.co.kr/contents/GLB/06/0602/0602010201/GLB0602010201T1.jsp) · [2026년 월력요항](https://www.kasi.re.kr/publication/post/newsMaterial/32031?cPage=5) · [KRX 시장 운영 공지](https://strn.krx.co.kr/corebbs5/BHPSTRN0401/list)

다음 명령으로 읽기 전용 원본 DB에서 종목, 공급처, 달력, 시세, 시세가 참조하는 적재 배치, 종목별 날짜 커버리지의 Parquet 파일 6개를 고정한다. 모든 테이블의 스키마와 행 수, 행 내용 해시, 파일 해시를 `manifest.json`에 남긴다. 데이터셋 ID는 스키마와 정렬한 행 내용에 기반하며, 같은 ID의 기존 파일은 해시를 확인해 재사용한다. 예정 개장일에 공급처 응답이 하나라도 없거나 휴장일에 시세가 있으면 스냅샷 생성을 중단한다.

```bash
python scripts/snapshot_phase2.py --private-dir "$KRX_PRIVATE_DIR"
python scripts/snapshot_phase2.py --private-dir "$KRX_PRIVATE_DIR" --verify cfcb74dcd99c0908e5df5b4057f9a20e02c75625761c17be1d250da68a389b82
```

Cloud에서 원본 DB를 별도 디렉터리에 복사해 스냅샷을 독립 재생성했다. 데이터셋 ID와 6개 파일의 내용·파일 해시가 일치했다. 원본 DB 연결 없이 Parquet만 읽어 시세 77,097행, 거래일 대조 992행 및 배치 참조 32개를 검증했다. 원천 시세와 스냅샷은 Cloud 비공개 경로에 보관한다.

Phase 2는 파일럿 범위로 진행 중이다. 공개 공시의 과거 상장·상장폐지·시장 변경 사례 4건을 기록하고 거래일별 명부 검증 경로를 추가했다. 실제 전 종목 명부는 KRX 데이터 연결이 필요하다. 스냅샷의 4종목 참조 정보는 과거 시점별 모집단과 별도로 유지한다. 공급처의 실제 공개 시각이 확인되기 전에는 파일럿 데이터를 시점 기반 특징이나 독립 백테스트에 사용하지 않는다. [과거 종목 이력과 전 종목 확대](UNIVERSE_EXPANSION.md)
