# 데이터 공급처 조사

조사 기준일은 2026-12-02다. **문서 확인**은 공식 제공자 문서 또는 프로젝트 원문에 명시된 범위다. **미확인**은 공개 문서에서 값이 확인되지 않았거나 계정·종목으로 재현해야 하는 항목이다. 이번 단계에서 인증 API를 호출하거나 자료를 구매하지 않았다.

## 문서로 확인한 내용과 미확인 항목

| 공급처 | 확보 가능 항목 | 과거 1분봉·5분봉 | 호출 및 비용 |
| --- | --- | --- | --- |
| PyKRX | 날짜별 종목 목록, 일봉 OHLCV, 지수·시가총액·수급 등 연구 후보 | 주식 OHLCV 인터페이스는 일·월·년 단위다. 표준 공개 인터페이스에 1분·5분봉 경로가 확인되지 않아 분봉 원천으로 채택 보류 | 공개 라이브러리의 라이선스와 원천 데이터 권리는 별개다. 프로젝트 README는 대량 조회 차단 가능성을 설명하고 예시로 1초 지연을 둔다. 상류 호출량·별도 데이터 요금·저장 및 재배포 권리는 미확인 |
| 한국투자증권 KIS Open API | 국내주식 당일·과거 분봉, 일별 차트, 시세와 실시간 체결 등. API 목록에 따라 선택 | 공식 과거 분봉 예제는 **1분봉 최대 1년 보관**, 실전계좌 **한 호출 최대 120건**을 명시한다. 종목별 최초일과 연속 범위는 미실측. 과거 5분봉 전용 제공은 미확인. 검증된 1분봉으로 5분봉 집계 가능 | 120건은 응답 행 수다. REST 초당 한도는 유량 공지와 신규 고객 안내 및 계정 적용값 확인이 필요하다. 별도 조회·저장·재배포 비용과 장기 분봉 가격은 미확인 |
| 키움증권 REST API | 국내주식 분봉·일봉, 실시간 시세 및 수급 후보 | 정규장 분봉 `ka11080`에서 **1분·5분** 선택과 연속 조회를 문서 확인. `ka10080`도 분봉 차트 TR로 등재. 각 TR·종목의 최장 보존 기간, 페이지당·전체 행 수, 상장폐지 데이터는 미확인 | 국내주식 실전 조회 일반 **계좌/토큰당 초당 5회**, `ka11080` **초당 5회**, 모의는 **계좌/토큰의 TR당 초당 1회**라는 안내가 있다. REST 거래 수수료는 공식 소개상 HTS와 동일. 과거 시세 조회·대량 저장·재배포 비용은 미확인 |
| 키움증권 Open API+ | Windows OCX 기반 별도 제품. 조회·실시간 시세 제공 | 개발 가이드에 `OPT10080` 분봉 조회가 있다. 각 주기 최장 보존 기간 미확인 | 공식 안내상 **초당 5건, 분당 100건, 시간당 1,000건**. REST와 별개. 거래 수수료는 영웅문4와 동일. 분봉 데이터 및 사용권 비용 미확인 |
| 금융감독원 OpenDART | 공시 목록·원문·고유번호 및 정기보고서 재무정보. 공시 목록의 접수일은 날짜 단위 | 시세 서비스가 아니어서 1분·5분봉 해당 없음 | 인증키 필요. 약관상 서비스는 원칙적으로 무료. 가이드의 오류 020은 일반적으로 20,000건 이상에서 발생하며 별도 한도 설정이 가능하다. 적용 키의 제한과 집계 주기를 확인할 필요가 있다. 법인코드 생략 시 공시 검색 구간은 3개월 |

- PyKRX는 KRX 등에 의존하며, 설치 라이선스만으로 거래소 자료를 게시할 수 있는지 판단할 수 없다. 사용 버전과 해당 버전의 로그인 요구를 확인한다. [PyKRX README](https://github.com/sharebook-kr/pykrx/blob/master/README.md) · [공식 릴리스](https://github.com/sharebook-kr/pykrx/releases)
- KIS 당일·과거 분봉은 명세가 다른 TR이다. 과거 분봉의 계좌 환경, 시장 코드 및 타임스탬프 정의를 그대로 기록한다. [과거 분봉 공식 예제](https://github.com/koreainvestment/open-trading-api/blob/main/examples_llm/domestic_stock/inquire_time_dailychartprice/inquire_time_dailychartprice.py) · [당일 분봉 예제](https://github.com/koreainvestment/open-trading-api/blob/main/examples_llm/domestic_stock/inquire_time_itemchartprice/inquire_time_itemchartprice.py) · [API 포털 및 신규 고객 공지](https://apiportal.koreainvestment.com/docs) · [REST·웹소켓 유량 공지](https://apiportal.koreainvestment.com/community/10000000-0000-0011-0000-000000000001/post/d0d1a83f-6f8d-4437-9700-6d26702fd989)
- 키움은 제품 간 한도를 혼용하지 않는다. [REST 이용 안내](https://openapi.kiwoom.com/intro) · [정규장 분봉 명세](https://openapi.kiwoom.com/m/guide/apiguide/07/ka11080) · [REST API 목록](https://openapi.kiwoom.com/m/guide/apiguide) · [Open API+ 서비스 안내](https://consumer.kiwoom.com/h/customer/download/VOpenApiInfoView) · [Open API+ 개발 가이드](https://download.kiwoom.com/web/openapi/kiwoom_openapi_plus_devguide_ver_1.7.pdf)
- OpenDART의 정정본은 별도로 보존한다. 제공된 날짜만으로 장중 공개 시각을 추정하지 않는다. [공시 검색 명세](https://opendart.fss.or.kr/guide/detail.do?apiGrpCd=DS001&apiId=2019001) · [재무정보 API](https://opendart.fss.or.kr/guide/main.do?apiGrpCd=DS003) · [이용약관](https://opendart.fss.or.kr/intro/terms.do)

## 후속 검증 계획

1. 승인을 받은 단계에서 읽기 전용으로 코스피·코스닥, 신규 상장·거래정지·폐지 사례를 표본에 포함한다. 공급처·TR·세션별 최초/최종 시각, 페이지 요청 수, 결손·중복·시간대·수정 기준을 기록한다.
2. 1분봉으로 집계한 5분봉과 공급처 5분봉을 같은 거래소·세션·시각 기준으로 비교한다. 상장폐지 종목과 과거 모집단을 복원할 수 없는 기간은 연구 범위에서 명시한다.
3. 신규·실전·모의 계정별 한도와 백오프, 제공처별 비용·약관·장기 데이터 견적을 공식 공지나 제공처 회신으로 확인한다. 호출 한도는 계정 단위로 적용하고, 허용된 요청만 재시도한다.
4. 독립 기간을 확보할 수 없으면 단타 검증을 보류하고, 허가된 장기 데이터 조달 또는 신규 분봉의 전향적 축적을 검토한다.

## Phase 1 공개 문서 추가 확인 및 이용권

| 출처 | 저장·가공·재배포 권한 확인 상태 |
| --- | --- |
| PyKRX (KRX·NAVER) | 라이브러리 라이선스와 원천 권한은 별개다. KRX·NAVER의 연구 목적 로컬 보관 허용 범위, 보존 기간과 원천 또는 가공 데이터 재배포 허용 여부는 각각 미확인이다. [PyKRX 라이선스 및 이용 설명](https://github.com/sharebook-kr/pykrx/blob/master/README.md) |
| KIS Open API | 개인 계정의 접근 범위, 상업적 이용, 지속 저장과 원천·가공 재배포는 계약 확인 전 미승인으로 기록한다. [KIS 서비스 및 약관 포털](https://apiportal.koreainvestment.com/intro) |
| 키움 REST / Open API+ | 계좌의 API 사용 등록과 장기 저장·재배포 허가는 별개다. 두 제품 각각의 시세 이용 약관과 장기 분봉 견적은 미확인이다. [REST 서비스](https://openapi.kiwoom.com/intro) · [Open API+ 서비스](https://consumer.kiwoom.com/h/customer/download/VOpenApiInfoView) |
| OpenDART | 무료 API와 원문 또는 재가공 자료의 게시 권리를 구별한다. 출처·원문 권리와 이용 유형별 제한을 검토하고 공개 재배포 권한은 미확인으로 둔다. [OpenDART 이용약관](https://opendart.fss.or.kr/intro/terms.do) |

공식 명세에서 추가로 확인한 항목이다.

- KIS 당일 분봉은 실전·모의에서 사용하며 회당 최대 30행이다. 기간 일봉은 양 환경에서 회당 최대 100행이며 원주가 옵션이 있다. 과거 1분봉의 120행과 1년 상한을 초당 유량으로 사용하지 않는다. 최신 고객별 유량과 국내 대량 데이터 비용은 미확인이다. [당일 분봉 명세 예제](https://github.com/koreainvestment/open-trading-api/blob/main/examples_llm/domestic_stock/inquire_time_itemchartprice/inquire_time_itemchartprice.py) · [기간 일봉 예제](https://github.com/koreainvestment/open-trading-api/blob/main/examples_llm/domestic_stock/inquire_daily_itemchartprice/inquire_daily_itemchartprice.py)
- 키움 `ka11080`의 응답 봉 시간은 시작 시각이다. `ka10064`에는 시·분·초가 있고 금액 기준 단위는 백만원이다. 장중 수급의 실제 거래일 또는 배포 지연이 응답에서 확인되지 않으면 신호에 사용하지 않는다. [정규장 분봉](https://openapi.kiwoom.com/m/guide/apiguide/07/ka11080) · [장중투자자별매매차트](https://openapi.kiwoom.com/m/guide/apiguide/07/ka10064)
- 고정한 PyKRX 1.2.10의 종목별 일봉 구현은 원주가에 KRX, 수정주가에 NAVER를 사용한다. 호출 응답에서 제공하는 경우에만 거래대금을 원 단위로 기록한다. 최종 일별 수급의 문서상 안내를 장중 가용 시각으로 사용하지 않는다. [PyKRX 공식 릴리스](https://github.com/sharebook-kr/pykrx/releases) · [설치·조회 가이드](https://github.com/sharebook-kr/pykrx/blob/master/README.md)
- OpenDART 공시 목록은 접수 날짜만 제공한다. 목록에는 정정 보고서도 요청할 수 있다. 정정 접수 번호는 모두 보존하고 원본에 대한 연결이 확인되지 않으면 NULL로 표시한다. [공시검색 명세](https://opendart.fss.or.kr/guide/detail.do?apiGrpCd=DS001&apiId=2019001) · [전체 재무제표](https://opendart.fss.or.kr/guide/detail.do?apiGrpCd=DS003&apiId=2019020)

공개 대시보드에는 제공처별 요약과 승인된 집계만 넣는다. 계약 확인과 실측의 현재 상태는 [수집 현황 JSON](../data/data_source_status.json)에 기록한다.
