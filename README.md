# KRX Alpha Engine

코스피·코스닥에서 비용 차감 후 수익 확률과 순기대수익을 연구하는 프로젝트다. 단타와 스윙은 독립적으로 검증한다. 대시보드에는 연구 후보와 진행 상태가 표시되며, 실측 시세·추천 결과·독립 성과 표시는 후속 개발 항목이다.

## Phase 0 문서

- [단타·스윙 요구사항](docs/REQUIREMENTS.md)
- [Phase 0~15 로드맵](docs/ROADMAP.md)
- [데이터 공급처와 미확인 항목](docs/DATA_SOURCES.md)
- [수집 항목 및 저장 스키마](docs/DATA_SCHEMA.md)
- [백테스트와 미래 정보 차단 기준](docs/BACKTEST_RULES.md)

## 폴더 구조

정적 대시보드, 설계 문서와 Phase 1 표본 검증 도구를 유지한다. 후속 경로는 승인된 단계에서 필요한 시점에 생성한다.

```text
krx-alpha-engine/
├── index.html, .nojekyll        # 기존 정적 대시보드와 GitHub Pages 설정 파일
├── README.md
├── docs/                       # 요구사항·로드맵·데이터·검증 기준
├── data/
│   ├── project_status.json     # 공개 가능한 단계 상태와 근거
│   └── data_source_status.json # 공급처별 공개 검증 상태
├── config/                     # 공개 수집 설정과 표본
├── src/krx_alpha/
│   ├── ingestion/              # 제공처별 읽기 전용 수집
│   ├── storage/                # 후속 · 스키마, 적재 및 품질 검사
│   ├── features/               # 후속 · 시점이 명시된 공통 특징
│   ├── engines/
│   │   ├── intraday/           # 후속 · 단타 특징·라벨·신호
│   │   └── swing/              # 후속 · 스윙 특징·라벨·신호
│   ├── backtest/               # 후속 · 체결, 비용, 시간 분할, 평가
│   ├── reporting/              # 후속 · 검증 요약 및 추천 출력
│   └── execution/              # 승인 후 · 모의운용과 주문 연결
├── scripts/                    # 표본 조회, 검증 및 재개
└── tests/                      # 공급처 모의 응답과 대시보드 회귀 검증
```

API 키·계좌 식별자와 시장 원천 데이터는 저장소 밖에서 관리한다. 공급처 약관을 확인한 범위에서만 데이터를 보관하고 배포한다.

## 대시보드 실행

대시보드는 [GitHub Pages](https://stockrec85.github.io/krx-alpha-engine/)에서 볼 수 있다. 로컬에서 직접 열려면 `index.html`과 공개 `data/*.json` 두 개만 별도 폴더에 같은 구조로 복사하고, 그 폴더에서 `python -m http.server 8000 --bind 127.0.0.1`을 실행한 뒤 `http://localhost:8000/`을 연다.

공용 진행률은 [프로젝트 상태 JSON](data/project_status.json)에서 근거가 기록된 완료 단계를 집계한다. 기존 수동 체크와 초기화는 현재 브라우저의 개인 기록으로 작동한다. 공용 진행률을 읽으려면 HTTP로 실행한다. JSON 요청에 실패하면 공용 진행률은 조회 불가로 표시되며 다른 화면과 수동 체크는 사용할 수 있다.

## Phase 1 · 데이터 확보 검증

- [Phase 1 보고서](docs/PHASE1_REPORT.md)
- [Codex Cloud 실행·API 설정 및 Windows 이전](docs/API_SETUP_GUIDE.md)
- [공급처 비교 및 예상 시간](docs/DATA_SOURCE_COMPARISON.md)
- [데이터 수집 현황 JSON](data/data_source_status.json)

이번 단계는 공급처별 읽기 전용 수집기, 표본 검증 스크립트, 단위·브라우저 테스트를 제공한다. 수집 범위는 [표본 설정](config/data_sources.yaml)을 따른다. 실제 API 실측, 문서 확인, 모의 테스트를 기록에서 구별한다.

현재 기본 실행 환경은 Codex Cloud다. 개발·테스트와 실제 API 표본 조회를 Cloud에서 필요할 때 실행한다. GitHub에는 코드·문서·공개 가능한 집계만 기록한다. API 키는 Cloud의 비밀 설정으로 제공하고, 원천 데이터는 저장소 밖의 비공개 경로에 둔다. 환경 교체 뒤에도 필요한 원천 데이터는 이용 조건이 허용하는 비공개 영구 저장 위치를 확인한 뒤 백업한다.

Cloud 작업은 Windows PC가 꺼져 있어도 진행할 수 있다. 상시 수집을 도입할 때는 지속 실행 환경과 보존 저장소를 먼저 정한다. 이후 Windows로 전환할 때는 같은 GitHub 저장소, 필요한 비공개 데이터, 새로 설정한 인증 변수로 재현한다. [실행 및 이전 절차](docs/API_SETUP_GUIDE.md)
