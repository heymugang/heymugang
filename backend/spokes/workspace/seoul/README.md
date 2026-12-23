# cctv — 서울시 CCTV 1,000대 추가 배분 추천

(이 문서의 "Facade"는 `CctvService` 설계 패턴 이름이며, 백엔드 계층 `backend/facade`와는 다릅니다.)

CLAUDE.md의 Router/Service 역할 제한, `backend/spokes/workspace/titanic`의 헥사고날 + 클린 아키텍처 + DDD 계층 구조, `.claude/rules/naming-convention.md`를 따릅니다.
의존 방향: adapter(inbound) → use_cases(services·dtos) → domain(builders·strategies·policies·vos·constants·entities). 파일·외부 API 를 다루는 outbound 어댑터는 use_cases 가 호출합니다.
`seoul_*.py` 파일들은 mugang-clean 이 만든 빈 골격입니다.

## 폴더 책임과 디자인 패턴

| 폴더 | 책임 | 패턴 | 파일 |
| --- | --- | --- | --- |
| `adapter/inbound/api/v1/router/` | 요청 수신, Pydantic 입력 검증, Facade 호출, 응답 반환만 | — | `cctv_router.py`, `geocoding_router.py` |
| `adapter/inbound/api/v1/schema/` | 지오코딩 API 요청·응답 스키마 | — | `geocoding_model.py` |
| `adapter/outbound/repository/` | 원본 파일 읽기(원본 컬럼 그대로) | — | `cctv_data_handler.py` |
| `adapter/outbound/external/` | Google Maps 지오코딩 API 호출 | **Singleton** | `google_map_singleton.py` |
| `use_cases/services/` | 전체 흐름 조율, 데이터 정제·병합, 지표 분석, 알고리즘 실행, 지도 생성 | **Facade** (`CctvService`), Strategy Context (`AllocationService`) | `cctv_service.py`, `analysis_service.py`, `allocation_service.py`, `preprocess_service.py`, `map_service.py`, `geocoding_service.py` |
| `use_cases/dtos/` | API 요청·응답 모델 | — | `allocation_request.py`, `allocation_result.py`, `cctv_model.py`, `metric_model.py` |
| `domain/builders/` | 배분 조건(수요 점수, 총 대수, 최소·최대, 알고리즘)을 단계별로 받아 검증된 `AllocationPlan` 생성 | **Builder** | `allocation_builder.py` |
| `domain/strategies/` | 배분 알고리즘. 공통 계약 `allocate(plan) -> list[int]` | **Strategy** | `allocation_strategy.py`(기반), `equal_` · `proportional_` · `weighted_` · `greedy_` · `integer_programming_` · `genetic_strategy.py` |
| `domain/policies/` | 입력 조건·배분 결과 검증 체인 | **Chain of Responsibility** | `condition_handler.py`(배분 전 입력 조건), `allocation_handler.py`(기반) → `constraint_handler.py` → `budget_handler.py` → `fairness_handler.py` |
| `domain/vos/` | 배분 조건(불변), 수요 점수 가중치 | Value Object | `allocation_plan.py`, `demand_weights.py` |
| `domain/constants/` | 알고리즘 이름·계획 연도 범위, 자치구·경찰서·죄종 매핑 상수 | — | `allocation_constants.py`, `district_constants.py` |
| `domain/entities/` | 자치구 데이터 공통 기반 모델 | — | `seoul_model.py` |
| `data/` | 원본 파일(무변경), 출처·기준일, EDA | — | `README.md`, `EDA.md` |

## API
| 경로 | 처리 | 응답 |
| --- | --- | --- |
| `GET /cctv` | 04. 데이터 진단·전처리 | `CctvSummary` |
| `GET /cctv/metrics` | 05. 자치구별 지표·수요 점수 | `CctvMetrics` |
| `POST /cctv` | 06. 배분 최적화 (`AllocationRequest`, 본문 `{}`이면 기본 조건) | `AllocationResult` |
| `POST /cctv/map` | 선택한 알고리즘의 배분 결과 Folium 단계구분도 (`AllocationRequest`) | `AllocationMap` |
| `POST /cctv/simulation` | 09. 지도 시뮬레이션: 한 번 구성·검증한 조건으로 배분 결과 + 지도 (`AllocationRequest`) | `AllocationSimulation` |

## 04. 데이터 진단 및 전처리 (`use_cases/services/preprocess_service.py`)
- CCTV: `순번`이 숫자인 자치구 25행 → `district`, `cctv_count`(`2026.6월`)
- 범죄: 죄종 코드 통합(`강간`·`강간,추행` → `sexual_assault`), 발생·검거 → 경찰서 31개를 소재지 자치구 25개로 합산
- 인구: `통계연도 == 2025`, `동명 == "계"`, `구명 != "계"` → `district`, `population`
- 원본마다 결측·키 중복·자치구 목록을 검사하고 `merge()`에서 1:1 병합 후 25행·결측 없음을 검증합니다. 어긋나면 `ValueError`.

## 05. 자치구별 지표 비교 (`use_cases/services/analysis_service.py`)

| 지표 | 계산 | 정규화 | 가중치(기본) |
| --- | --- | --- | --- |
| 범죄 발생률 `crime_rate` | 발생 건수 / 인구 × 100,000 | Min-Max | 0.4 |
| CCTV 부족도 `cctv_shortage_score` | CCTV 밀도 `cctv_density` = CCTV / 인구 × 1,000 | 1 − Min-Max | 0.3 |
| 인구수 `population` | 2025년 자치구 합계 | Min-Max | 0.2 |
| 검거율 보완 필요도 `arrest_need_score` | 검거율 `arrest_rate` = 검거 / 발생 | 1 − Min-Max | 0.1 |

- 가중치는 `DemandWeights`(합 1, 각 0~1)로 바꿀 수 있습니다. 분모 0 → 비율 `null`·점수 0, 최댓값 = 최솟값 → 0점.
- 검거율 100% 초과 값은 보정하지 않고 `exceeds_occurrence`로 표시하며, 한계는 `limitations`에 담습니다.
- 생활인구는 반영하지 않았습니다(주민등록 인구 기준의 한계로 명시).

## 06. 배분 최적화 (`POST /cctv`)
흐름: `CctvService.allocate` → 전처리 → 수요 점수 → `AllocationBuilder` → `AllocationService.run`(전략 실행 → 검증 체인) + `compare`(5개 알고리즘)

| 전략 `strategy` | 방법 |
| --- | --- |
| `equal` | 모든 구에 같은 대수(1,000 ÷ 25 = 40대) |
| `proportional` | 2025년 범죄 발생 건수에 비례(단일 지표 기준선) |
| `weighted` | 치안 수요 점수에 비례 |
| `greedy` | 최소 대수 후 1대씩 수요 점수가 가장 높은 구에 최대 대수까지 |
| `integer_programming` (기본·핵심) | `scipy.optimize.milp`: 최대화 Σ 수요 점수 × x, Σx = 1,000, 10 ≤ x ≤ 150, x 정수 |

- 비례형(equal·proportional·weighted)은 `clip(base + λ·w, 최소, 최대)` 합이 총 대수가 되는 λ를 찾고 최대 잔여 방식으로 정수화합니다.
- 검증 체인: `ConstraintHandler`(25개 구·정수·최소·최대, 필수) → `BudgetHandler`(총합, 필수) → `FairnessHandler`(수요 점수 순서 역전, 참고). 필수 검증을 어기면 결과를 내보내지 않습니다.
- 의존성: `scipy>=1.9` (`milp`가 1.9에 추가됨, `backend/requirements.txt`에 직접 명시)

### 정수계획법과 Greedy 결과가 같은 이유
목적함수 Σ sᵢ·xᵢ(sᵢ = 수요 점수)는 선형이고, 제약은 총합 하나와 구별 상·하한뿐입니다.
1. 1대를 더 줄 때 목적함수가 늘어나는 양(한계 이득)은 어느 구에서든 그 구의 수요 점수 sᵢ로 **일정**합니다. 배분 대수가 늘어도 줄어들지 않습니다(수확 체감 없음).
2. 그래서 남은 1대는 언제나 "아직 상한에 닿지 않은 구 중 점수가 가장 높은 구"에 주는 것이 최선이고, 이것이 Greedy의 규칙 그대로입니다.
3. 이 구조(상·하한이 있는 연속 배낭 문제)에서 Greedy 해는 최적해이며, 상·하한과 총합이 정수이므로 정수 조건을 따로 걸어도 해가 바뀌지 않습니다.

따라서 기본 조건에서 두 해는 대수까지 같습니다: 최소 250대(25 × 10) 후 남는 750대 = 140 × 5 + 50 → 수요 상위 5개 구(송파·서초·강남·마포·강동) 150대, 6위 강서 60대, 나머지 19개 구 10대.
정수계획법은 이 결과가 최적임을 보장하는 검증 기준이고, 테스트(`test_allocation.py`)는 정수계획법의 목적함수가 5개 알고리즘 중 최대임을 확인합니다.
수요 점수가 같은 구가 있으면 동점 처리 방식이 달라 두 해가 달라질 수 있지만 목적함수 값은 같습니다.

### 배분 집중의 한계
- **극단적인 해**: 선형 목적함수는 "상위 구는 상한, 나머지는 하한"인 꼭짓점 해를 만듭니다. 기본 조건에서 1,000대 중 810대(81%)가 6개 구에 가고, 19개 구는 최소 10대만 받습니다.
- **작은 점수 차이에 민감**: 6위 강서구(0.5144)와 7위 중구(0.5000)의 차이는 0.014뿐인데 배분은 60대와 10대로 크게 갈립니다. 가중치나 데이터가 조금만 바뀌어도 순위가 바뀌면 배분이 급변합니다.
- **결과를 정하는 것은 제약조건**: 배분 형태는 점수의 크기보다 최소 10대·최대 150대 조건에 의해 정해집니다. 상한을 낮추거나 하한을 올리면 집중이 완화됩니다.
- **수확 체감 미반영**: 같은 구에 CCTV를 계속 더해도 효과가 그대로라고 가정합니다. 배분 후 수요 점수(CCTV 부족도)를 다시 계산하지 않습니다.
- **비교**: 더 고르게 나누려면 수요 점수에 비례하는 `weighted`(23~58대, 순서 역전 0쌍)를 함께 검토할 수 있습니다. 목적함수 값은 정수계획법보다 12% 낮습니다(463.55 vs 526.25).
- 보완 방향(미구현): 오목한 목적함수(예: sᵢ·log(1 + xᵢ)), 구별 상한 축소, 배분 후 점수 재계산 반복 등을 검토할 수 있습니다.

## 08. 지도 시각화 (`POST /cctv/map`, `use_cases/services/map_service.py`)
- 흐름: `CctvService.render_map` → 배분 조건 구성(`_prepare`) → `AllocationService.run`(검증 체인 통과한 배분만) → `MapService.render`
- 경계: `data/seoul_municipalities_geo_simple.json`(KOSTAT 2013, southkorea/seoul-maps, 출처·라이선스는 `data/README.md`). 자치구 25개가 배분 결과와 1:1로 맞지 않으면 `ValueError`
- 단계구분도: 0 ~ 구별 최대 대수 범위의 보라색 선형 색상(진할수록 많이 배분), 알고리즘이 바뀌어도 같은 척도로 비교
- 툴팁·팝업: 자치구명, 인구수, 범죄 발생 건수, 기존 CCTV 대수, 치안 수요 점수(순위), 추가 배분 CCTV(배분 후 대수)
- 배경: 기본은 네이비 단색 + 자치구 경계(`SafeBasemap`). OpenStreetMap 타일은 실제 출처에서 열린 경우에만 요청합니다.
  - OSM Tile Usage Policy(https://operations.osmfoundation.org/policies/tiles/): 브라우저는 유효한 `Referer`를 보내야 하며, Referer 를 지운 트래픽은 예고 없이 차단됩니다.
  - 프론트엔드의 `sandbox="allow-scripts"` srcdoc iframe 은 opaque origin 이라 Chromium(Chrome·Edge)이 타일 요청에 Referer 를 보내지 않습니다(운영에서 "403 Access blocked" 타일 발생, 2026-12-18 확인). 그래서 `self.origin === "null"`이면 타일을 요청하지 않습니다.
  - 타일을 붙인 경우에도 `tileerror`가 3회 이상이면 타일 레이어를 제거해 단색 배경 + 경계로 되돌립니다.
  - iframe 보안 설정(`allow-same-origin` 미부여)은 완화하지 않습니다. CartoDB 타일은 API 키가 필요해 쓰지 않습니다.
- 프론트엔드는 응답 `html`을 `sandbox="allow-scripts"` iframe의 `srcdoc`으로 격리해 표시합니다.
- 의존성: `folium>=0.15` (`backend/requirements.txt`)

테스트: 저장소 루트에서 `C:\Users\hi\anaconda3\envs\venv\python.exe -m pytest backend/spokes/workspace/seoul -v`

## 09. 지도 시뮬레이션 (`POST /cctv/simulation`)
- 입력: `plan_year`(배분 연도, 기본 2027, 2026~2035), `total_units`(신규 설치 목표, 기본 1,000), `min_units`/`max_units`(자치구별 10/150), `strategy`(5개 알고리즘)
- 흐름(Facade `CctvService.simulate`): Builder(`AllocationBuilder.plan_year…build`) → Handler(`ConditionHandler`: 계획 연도 범위·최소 ≤ 최대·총 대수 범위, 위반 시 400 + 안내 문구) → Strategy(선택 알고리즘) → Handler(결과 검증 체인) → 5개 알고리즘 비교 → Folium 지도
- Pydantic 은 자료형·범위만(422), 조건 간 관계는 `ConditionHandler` 가 검증합니다. `AllocationService.run` 도 전략 실행 전에 항상 조건을 검증합니다.
- 배분 연도는 계획 연도 라벨입니다. 수요 점수는 CCTV 2026.6 · 범죄·인구 2025 실측값으로 계산하며 연도를 바꿔도 배분은 같습니다(미래 예측 아님).
