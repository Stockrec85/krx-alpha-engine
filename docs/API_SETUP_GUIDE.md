# Phase 1 데이터 공급처 설정

## 기본 실행 환경 · Codex Cloud

개발, 테스트와 시세 표본 조회는 Codex Cloud에서 실행한다. GitHub `Stockrec85/krx-alpha-engine`의 `main`으로 코드를 이어 간다. 사용 중인 PC를 계속 켜둘 필요가 없다.

1. Cloud에서 해당 저장소를 열고 Python 3.12 venv를 준비한다. 이미 준비된 Python 3.12 venv는 재사용한다.
2. 공급처 자격증명은 Cloud에서 사용 가능한 비밀 관리 설정이나 승인된 Vault 연동을 통해 아래 변수명으로 연결한다. 키 값은 채팅, GitHub, 셸 명령 인수, 공개 로그에 넣지 않는다.
3. `KRX_PRIVATE_DIR`에 저장소 밖의 비공개 경로를 지정한다. 이 경로에는 SQLite 체크포인트와 조회 보고서가 들어간다. Cloud 작업 환경이 교체되면 해당 경로가 유지된다고 가정하지 않는다. 다시 써야 하는 원천 데이터는 공급처 이용 조건이 허용하는 범위에서 암호화된 비공개 저장소에 백업하고, 새 환경에서 복구 가능한지 확인한다. 장기 저장 위치는 연결을 검증한 뒤 사용한다.
4. 당장은 필요한 시점에 검증을 실행한다. 장중 스케줄 수집은 지속 실행이 가능한 실행기, 보존 저장소, 공급처의 API 제한과 이용권을 확인한 뒤 별도로 구성한다.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -e '.[test]'
.venv/bin/python -m playwright install chromium
.venv/bin/python -m pytest -q
: "${KRX_PRIVATE_DIR:?Set a private directory outside the repository}"
.venv/bin/python scripts/verify_data_sources.py --provider kis --broker-env live --symbol 005930 --private-dir "$KRX_PRIVATE_DIR"
```

키움 REST에서 실행 IP 등록이 필요하다면 실제 Cloud 실행기의 외부 IP와 공급처 정책을 확인한다. 같은 IP가 환경을 바꾼 뒤에도 계속 사용된다고 가정하지 않는다.

## Windows 이전 · Python 3.12 · VS Code

작업 대상으로 승인된 저장소는 `Stockrec85/krx-alpha-engine`이다. 아래 작업은 PowerShell에서 실행한다. 기존 경로가 있다면 원격 주소와 작업 트리를 확인한 뒤 사용한다. 기존 KRX Backtest v10 경로는 사용하지 않는다.

```powershell
if (!(Test-Path 'D:\coding\KRX_Alpha_Engine')) {
    git clone https://github.com/Stockrec85/krx-alpha-engine.git D:\coding\KRX_Alpha_Engine
}
Set-Location D:\coding\KRX_Alpha_Engine
git remote -v
git status --short
py -3.12 --version
if (Test-Path .\venv\Scripts\python.exe) {
    .\venv\Scripts\python.exe --version
} else {
    py -3.12 -m venv venv
}
.\venv\Scripts\python.exe -m pip install -e ".[test]"
.\venv\Scripts\python.exe -m pip check
.\venv\Scripts\python.exe -m playwright install chromium
code .
```

기존 venv가 Python 3.12가 아니거나 다른 프로젝트 전용이면 별도 venv를 만들고 VS Code **Python: Select Interpreter**에서 그 실행 파일을 선택한다. 활성화 스크립트 없이 위처럼 venv의 Python을 직접 호출할 수 있다. 작업 에이전트에서는 Cloud Linux와 Python 3.12를 사용했다. 이전할 때 사용자 Windows의 D 드라이브, venv, VS Code 설치 상태를 확인한다. 복구한 데이터 체크포인트는 저장소 밖에 두고, Windows에서 쓸 인증 변수는 별도로 다시 설정한다. 이전 전후에 같은 집계와 조회 기록이 보이는지 검증한다.

## 인증과 제공처

Windows로 이전할 때는 `if (!(Test-Path .env)) { Copy-Item .env.example .env }`를 실행하고, 본인 PC의 `.env`에 발급 정보를 적거나 프로세스 환경변수로 제공한다. 기존 `.env` 파일은 그대로 사용한다. 현재 브로커 환경을 `--broker-env paper|live`로 지정한다. 해당 환경에서 발급된 키를 사용하며, 환경별 검증은 키를 교체해 따로 실행한다.

| 공급처 | 환경 변수 | 인증 준비와 제약 |
| --- | --- | --- |
| PyKRX | `KRX_ID`, `KRX_PW` | KRX 정보데이터시스템 계정. PyKRX 1.2.10 기준으로 인증하며 실패하면 해당 공급처를 멈춘다. [KRX 정보데이터시스템](https://data.krx.co.kr/) |
| KIS | `KIS_APP_KEY`, `KIS_APP_SECRET` | 서비스 신청 및 환경에 맞는 앱키. OAuth 토큰은 프로세스 메모리에서만 사용한다. 역사 분봉 예제는 실전 환경이다. [KIS 개발자센터](https://apiportal.koreainvestment.com/about-howto) |
| 키움 REST | `KIWOOM_APP_KEY`, `KIWOOM_APP_SECRET` | 금융사 계좌와 서비스 신청, 필요 시 포털에 실행 IP 등록. REST는 Python으로 호출할 수 있다. Open API+의 Windows OCX·로그인 환경은 별도로 확인한다. [키움 REST 이용 안내](https://openapi.kiwoom.com/intro) |
| OpenDART | `DART_API_KEY` | 금융감독원 인증키. 고유번호·공시·재무 읽기에 사용한다. [인증키 신청](https://opendart.fss.or.kr/uss/umt/EgovMberInsertView.do) |

API 키, 계좌번호, 암호, 토큰, 개별 종목의 원천 시세를 GitHub나 채팅으로 보내지 않는다. 실행기는 거래 주문 엔드포인트나 계좌번호를 사용하지 않는다. 검증 도구는 설정한 로컬 요청 간격과 제한된 재시도를 적용한다. 동일 계정으로 수집기 여러 개를 병렬 실행하지 않는다.

## 실행 예시

```powershell
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe scripts/verify_data_sources.py --provider all --symbol 005930
.\venv\Scripts\python.exe scripts/verify_data_sources.py --provider kis --broker-env live --symbol 005930 --kis-date 2026-10-30
.\venv\Scripts\python.exe scripts/verify_data_sources.py --provider kiwoom --broker-env live --symbol 005930
```

`--symbol`을 반복해 사전 정의된 표본 일부를 선택할 수 있다. 생략하면 10종목을 대상으로 한다. `--as-of YYYY-MM-DD`는 작업 키와 샘플 계획의 기준일이다. 날짜를 받지 않는 최신 키움 차트와 장중 수급을 과거 날짜로 되돌리는 옵션은 아니다. 키움 분봉은 반환 시각을 확인하고, KIS의 날짜 탐색은 `--kis-date`에 독립적으로 확인한 과거 거래일을 추가해 경계를 좁힌다. `--regular-session-date`로 거래소 달력과 종목 거래 상태가 확인된 온전한 정규장만 누락 검사한다. 단축장·정지·유동성 결측을 정상 거래일로 지정하지 않는다.

KIS 봉 시각의 시작·종료 표기를 실측한 뒤에만 `--kis-minute-label start|end`를 사용한다. 기본 `unknown`에서는 원본 시각을 기준 미확인으로 보관한다. KIS 당일·과거 분봉의 가격 기준은 `unverified`로 기록하며, 이전 `raw` 분봉 체크포인트도 검증 도구가 다시 읽을 때 같은 기준을 적용한다. 분봉의 시각을 정규화하면 가격 기준과 별개로 세션의 시각 누락을 검사할 수 있다. 키움 원주가 5분봉과의 가격 비교는 보고서에 `not_comparable`로 표시한다. KIS 일봉은 조회할 때 명시한 원주가 또는 수정주가 기준을 따른다.

`--regular-session-date`로 확인된 과거 정규장 거래일을 지정하면 보고서의 `regular_session_diagnostics`에 접속매매(09:00~15:20 직전) 집계와 15:30 종가 단일가 응답이 따로 표시된다. 접속매매의 부분 5분봉에는 실제 관측된 1분봉만 사용하고 관측 분 수(1~4)를 센다. 한 분도 관측되지 않은 구간은 시세 봉을 만들지 않는다. 키움은 부분 집계 및 종가 단일가 응답을 원본 5분봉과 각각 대조한다. KIS 진단에서 접속매매 시각을 정렬하려면 검증된 `--kis-minute-label` 값도 지정한다.

동일 공급처, 계정 환경, 기준일과 작업 키로 재실행하면 성공한 단위를 재사용하고 실패·중단된 단위를 다시 실행한다. 이전 날짜에 실행한 당일분봉은 다음 날 해당 당일 TR로 복구할 수 없으므로 실전 과거분봉에 날짜를 지정한다. 현재 세션이 끝나기 전 조회한 작업을 다시 확인할 때는 `--refresh`를 사용한다. SQLite와 요약 리포트는 기본적으로 Windows의 `%LOCALAPPDATA%\KRX_Alpha_Engine`에 저장된다. `--private-dir`로 저장소 밖의 사용자 전용 폴더를 지정할 수 있다. 인증·일부 공급처 차단은 종료 코드 2, 수동 중단은 130이다. 종료 코드 0은 공급처가 적어도 한 작업 결과를 반환하고 실패 항목이 없었다는 뜻이며, 핵심 데이터의 기간·품질을 통과했다는 증빙은 별도로 검토한다.

게시용 JSON은 운영자가 승인한 집계만 수동으로 갱신한다. 로컬 리포트에 포함된 표본 상세와 데이터베이스를 게시 폴더로 복사하지 않는다. 브라우저 회귀 테스트의 로컬 서버는 HTML과 공개 JSON만 임시 폴더에 복사해 제공한다.

4종목 통합 적재의 실행 명령과 비공개 DuckDB 구조는 [Phase 2 파일럿](PHASE2_PILOT.md)에 기록했다.
