# 시스템 아키텍처와 코드 소유권

기존 경로를 기준으로 소유권을 지정한다. 역할별 구현이 공통 계약을 통해 연결된다.

```mermaid
flowchart LR
    P[KRX · KIS · 키움] --> I[수집 · 정규화 · 영수증]
    I --> D[비공개 DB · 날짜별 명부]
    D --> S[검증 스냅샷 · 시점 고정 입력]
    S --> E[오프라인 전략 실행 · 자산 추적]
    R[퀀트 연구 · 참조 전략] --> E
    E --> O[성과 보고 · 대시보드]
    D --> F[Forward 결정 동결 · outcome]
```

| 담당 | 1차 소유 경로 | 경계와 리뷰 |
|---|---|---|
| Meta Muse VM | `src/krx_alpha/ingestion/**`, `historical_universe.py`, `expansion_plan.py`, `pilot.py`, `pilot_calendar.py`, `pilot_storage.py`, `pilot_snapshot.py`. `scripts/{ingest_phase2,snapshot_phase2,audit_universe,audit_krx_daily,audit_expansion_prices,observe_krx_availability,observe_pilot_bars,verify_data_sources,plan_universe_expansion}.py` | 공급처 인증·수집, 캘린더·식별자·스토리지 스키마, 영수증 및 스냅샷의 코드와 합성 테스트를 담당한다. 백테스트에서 읽는 스키마는 Codex와 검토한다. |
| GPT Dot VM | `src/krx_alpha/strategy/{day,swing}.py`, `swing_{baseline,combination,research}.py`, `scripts/{build_swing_research,compare_swing_baselines,research_swing_combinations,research_swing_exits,revalidate_swing_reversal}.py` | 참조 전략, 지표·팩터, 과최적화·워크포워드와 독립 연구를 담당한다. 시장 국면과 엘리어트 파동 정량화는 신규 연구 항목이다. |
| Codex Cloud | `src/krx_alpha/backtest/**`, `strategy/base.py`, `swing_forward_log.py`, `scripts/{run_backtest,export_pilot_replay,prepare_forward_swing,settle_forward_swing}.py`, `index.html`, `.github/**`, 공통 관리 문서와 통합 테스트 | 엔진과 통합을 담당하며 승인된 Cloud에서 실제 API 인증·수집·비공개 DB·실데이터 검증을 수행한다. Forward 전략 규칙은 GPT Dot, 수신 데이터의 코드·계약은 Meta Muse와 공동 검토한다. |
| 공동 | `tests/**`, `config/data_sources.yaml`, `pyproject.toml`, 계약 문서 | 단위 테스트는 모듈 담당이, 교차 계층 테스트와 CI는 Codex가 관리한다. 전략·데이터 계약 변경은 producer와 consumer의 리뷰를 요구한다. |

`backtest/cache.py`는 스냅샷과 명부를 읽고, `backtest/observed_input.py`는 수신 영수증과 컷오프를 검증한다. `strategy/base.py`가 엔진의 공통 값 형식과 전략 프로토콜을 정의한다. 현재 `Portfolio`는 체결·현금 계산에 사용되며, 일별 TOP-N 선정과 총자본 제약을 포함하는 평가 기능은 별도 업무다. [데이터 계약](DATA_CONTRACT.md) · [전략 계약](STRATEGY_CONTRACT.md)
