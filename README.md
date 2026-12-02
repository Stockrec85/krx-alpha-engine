# KRX Alpha Engine

코스피·코스닥에서 비용 차감 후 수익 확률과 순기대수익을 연구하는 프로젝트다. 단타와 스윙은 독립적으로 검증한다. 대시보드에는 연구 후보와 진행 상태가 표시되며, 실측 시세·추천 결과·독립 성과 표시는 후속 개발 항목이다.

## Phase 0 문서

- [단타·스윙 요구사항](docs/REQUIREMENTS.md)
- [Phase 0~15 로드맵](docs/ROADMAP.md)
- [데이터 공급처와 미확인 항목](docs/DATA_SOURCES.md)
- [수집 항목 및 저장 스키마](docs/DATA_SCHEMA.md)
- [백테스트와 미래 정보 차단 기준](docs/BACKTEST_RULES.md)

## 폴더 구조

현재는 정적 대시보드, 진행 상태와 설계 문서를 유지한다. 아래 후속 단계 경로는 책임 범위를 보여 주며 각 단계에서 필요한 시점에 생성한다.

```text
krx-alpha-engine/
├── index.html, .nojekyll        # 기존 정적 대시보드와 GitHub Pages 설정 파일
├── README.md
├── docs/                       # 요구사항·로드맵·데이터·검증 기준
├── data/
│   └── project_status.json     # 공개 가능한 단계 상태와 근거
├── config/                     # 후속 · 비밀 값 없는 설정과 명세
├── src/krx_alpha/
│   ├── ingestion/              # 후속 · 제공처별 읽기 전용 수집
│   ├── storage/                # 후속 · 스키마, 적재 및 품질 검사
│   ├── features/               # 후속 · 시점이 명시된 공통 특징
│   ├── engines/
│   │   ├── intraday/           # 후속 · 단타 특징·라벨·신호
│   │   └── swing/              # 후속 · 스윙 특징·라벨·신호
│   ├── backtest/               # 후속 · 체결, 비용, 시간 분할, 평가
│   ├── reporting/              # 후속 · 검증 요약 및 추천 출력
│   └── execution/              # 승인 후 · 모의운용과 주문 연결
├── scripts/                    # 후속 · 배치 실행 및 재현
└── tests/                      # 후속 · 시점·데이터 계약·엔진·통합 검증
```

API 키·계좌 식별자와 시장 원천 데이터는 저장소 밖에서 관리한다. 공급처 약관을 확인한 범위에서만 데이터를 보관하고 배포한다.

## 대시보드 실행

저장소 루트에서 `python3 -m http.server 8000`으로 열고 브라우저에서 `http://localhost:8000/`에 접속한다. GitHub Pages를 게시할 경우 **Settings → Pages → Deploy from a branch → main / (root)** 를 사용한다.

공용 진행률은 [프로젝트 상태 JSON](data/project_status.json)에서 근거가 기록된 완료 단계를 집계한다. 기존 수동 체크와 초기화는 현재 브라우저의 개인 기록으로 작동한다. 공용 진행률을 읽으려면 HTTP로 실행한다. JSON 요청에 실패하면 공용 진행률은 조회 불가로 표시되며 다른 화면과 수동 체크는 사용할 수 있다.
