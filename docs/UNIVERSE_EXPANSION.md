# 과거 종목 이력과 전 종목 확대 조건

전 종목 확대의 대상은 파일럿과 같은 2025-12-01~2026-12-04 동안 날짜별로 코스피·코스닥에 상장된 종목이다. 거래일별 명부를 확보하고, 시세 조회 결과와 상장 여부를 별도로 기록한다. 시세가 비어 있는 종목은 거래정지, 무체결, 조회 실패 등 원인을 따로 확인한다.

## 공개 공시에서 확인한 경계 사례

| 종목 | 비교할 거래일 | 공식 자료에서 확인한 변경 |
| --- | --- | --- |
| 퓨쳐켐(220100) | 2016-11-30 / 2016-12-01 | 코넥스에서 코스닥으로 이전상장. 이전 전에는 두 대상 시장에서 제외한다. [사업보고서](https://kind.krx.co.kr/external/2023/03/20/000296/20230320001583/11011.htm) |
| 셀트리온(068270) | 2018-02-08 / 2018-02-09 | 코스닥에서 유가증권시장으로 이전상장. 2월 9일부터 유가증권시장에만 해당한다. [KIND 상장 심사 이력](https://kind.krx.co.kr/listinvstg/listinvstgcom.do?bizProcNo=20171201000068&method=searchListInvstgCorpDetail) · [연결감사보고서](https://kind.krx.co.kr/external/2018/03/08/001664/20180308003114/00591.htm) |
| LG에너지솔루션(373220) | 2022-01-26 / 2022-01-27 | 1월 27일 유가증권시장 신규상장. [신규상장 공시](https://kind.krx.co.kr/external/2022/01/25/000697/20220125001917/68152.htm) |
| 오스템임플란트(048260) | 2023-08-11 / 2023-08-14 | 코스닥 정리매매 마지막 거래일과 상장폐지일. [상장폐지 공시](https://kind.krx.co.kr/external/2023/08/01/000583/20230801001353/70769.htm) |

이 네 건의 공개 사실을 비공개 `universe.duckdb`의 `listing_evidence`에 기록했다. 이 기록은 거래소 명부의 경계 대조에 사용한다. 효력 날짜가 확인된 사건이며 과거 거래 전 발표 시각이나 전체 종목 명단을 제공하지 않는다.

## 날짜별 명부 수집과 검증

거래소의 유가증권·코스닥 종목기본정보 두 API를 사용한다. KRX는 2010-01-04부터 제공한다고 안내한다. 코스피와 코스닥의 응답을 같은 기준일 단위로 저장한다. 한 시장이 누락됐거나 종목 단축코드·ISIN이 중복되거나 검증 대상의 소속 시장이 공식 사례와 다르면 그날 명부가 저장되지 않는다. 종목 유형과 상장일은 공급처 필드로 보존하며 공급처 공개 시각은 확인 전 NULL로 저장한다. 직접 받은 응답과 파일로 받은 응답은 출처를 기록한다. [유가증권 종목기본정보](https://openapi.krx.co.kr/contents/OPP/USES/service/OPPUSES002_S2.cmd?BO_ID=PiwgMdTwmsenXhmqqxuj) · [코스닥 종목기본정보](https://openapi.krx.co.kr/contents/OPP/USES/service/OPPUSES002_S2.cmd?BO_ID=CifLHplnUFMgpHIMMPXs)

현재 Cloud에는 거래소 API용 `KRX_API_KEY` 바인딩이 없고 `data-dbg.krx.co.kr`은 기존 발신 허용 목록에 없다. 256개 날짜 조회를 실행했으며 첫 날짜부터 `missing_credentials`로 중단됐고 실응답 명부는 0일이다. 실행 경로는 두 가지다. 전용 키와 두 서비스의 사용 승인을 받은 Cloud 환경에서 조회하거나, 기준일이 확인된 공식 KRX 응답 파일을 비공개 경로에서 읽는다. 키움·KIS 시세 인증은 별도로 구성돼 있다. [KRX OPEN API 이용방법](https://openapi.krx.co.kr/contents/OPP/INFO/OPPINFO003.jsp)

```bash
# 공시 사례만 비공개 DB에 기록
python scripts/audit_universe.py --private-dir "$KRX_PRIVATE_DIR"

# KRX 실응답으로 경계 8거래일과 파일럿 248거래일을 수집
python scripts/audit_universe.py --private-dir "$KRX_PRIVATE_DIR" --landmarks --pilot-days

# 공식 응답 파일을 제공받은 경우
python scripts/audit_universe.py --private-dir "$KRX_PRIVATE_DIR" \
  --date 2026-12-04 --krx-export-dir "$KRX_EXPORT_DIR"
```

파일 입력은 `YYYY-MM-DD-KOSPI.json`, `YYYY-MM-DD-KOSDAQ.json` 한 쌍의 공식 API 응답을 받는다. 기준일자가 본문에 있으면 요청 날짜와 대조한다. 본문에 기준일자가 없으면 다운로드 시 기록한 날짜와 시장을 근거로 파일명에 넣는다. 현재 종목 목록을 과거 날짜의 파일로 바꾸어 쓰지 않는다.

## 전 종목 전환 시점

1. **명부 확보 직후.** 신규·폐지·이전 경계 8거래일과 파일럿 248거래일을 확인한다. 각각의 날짜에 있었던 종목만 해당 거래일의 시세 대상에 넣는다.
2. **다음 수집 실행.** 코스피·코스닥을 포함한 약 100종목으로 한 번 확대해 페이지 종료, 누락 구간, 중단 후 재개, 소요 시간과 비용을 확인한다. 기존 4종목에서 측정한 속도를 적용하면 동일한 기간의 5분봉·일봉 조회만 순차로 약 30~40분이다. 다운로드 및 DB 처리 편차와 대기·재시도는 별도다.
3. **중간 확대 검증 직후.** 같은 수집 정책으로 전 종목을 나눠 적재한다. 2,500종목을 가정하면 인증과 재시도를 제외한 API 조회 작업량은 키움 약 55,000회, KIS 약 17,500회다. 기존 페이스에서 순차 조회에 약 13~14시간으로 추정하며, 실제 종목 수와 계정 한도·서비스 적용 비용을 100종목 실행에서 보정한다. KRX 명부 조회 한도와 시세 API 수집 한도는 각각 따로 계산한다. [4종목 실측](PHASE1_REPORT.md#4종목-약-1년-커버리지와-수집-조건-재확인) · [KRX API 이용약관](https://openapi.krx.co.kr/contents/OPP/INFO/OPPINFO002.jsp) · [키움 국내주식 조회 한도](https://openapi.kiwoom.com/intro)
