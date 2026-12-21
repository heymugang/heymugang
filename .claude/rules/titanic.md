---
paths:
  - "backend/spokes/titanic/**"
---

# Titanic 도메인 규칙

`ml-common.md`를 Titanic 생존 예측에 맞게 구체화한 규칙입니다. 공통 원칙은 다시 쓰지 않고, 이 도메인의 **결정, 위치, 수치**만 적습니다.

## 1. 문제 정의

- 문제 유형: **이진 분류**. 타깃은 `Survived`(0 = 사망, 1 = 생존)입니다.
- 데이터 (`data/`)

| 파일 | 행 수 | 정답 | 용도 |
| --- | --- | --- | --- |
| `train.csv` | 891 | 있음 | 학습, 평가 |
| `test.csv` | 418 | 없음 | Kaggle 제출용. 예측에만 씀 |
| `gender_submission.csv` | - | - | 제출 형식 예시 |

- 정답이 있는 테스트 데이터가 없으므로 train 교차검증으로 평가합니다. 이 점수로 최고 전략을 고르기 때문에, 5장의 점수는 **모델 선택용 점수**이고 독립된 일반화 성능 추정치가 아닙니다.

## 2. 책임 ↔ 구현 위치

| 공통 책임 | 구현 |
| --- | --- |
| 추출 | `extract_service.py`의 `read_train()`, `read_csv()` |
| 전처리 | `TitanicService.preprocess()` → `TitanicModel.from_row().to_features()` |
| 모델링 | `TitanicService.modeling(strategy)` |
| 평가 | `TitanicService.learning()`. 이름은 learning이지만 역할은 교차검증 평가이고, 모델을 저장하지 않습니다 |
| 학습 + 예측 | `TitanicService.postprocessing()`. train 전체로 fit한 뒤 test를 predict합니다 |
| 후처리 | `TitanicService.submit()`. `{"PassengerId", "Survived"}` 행을 만들고 선택적으로 CSV로 저장합니다 |
| 전략 기반 / 구현 | `strategy/learning_strategy.py` / `strategy/*_strategy.py`. 학습·예측은 파이프라인을 반환(`create_pipeline()`)해 Service가 실행하고, 평가는 전략이 직접 실행(`execute()`)합니다 |
| 단건 예측 | `service/predict_service.py`의 `PredictService.predict()`. `preprocess() → learning() → postprocessing(최고 전략)`을 그대로 쓴 뒤 `to_features()`로 만든 한 행을 예측합니다 |
| 진입점 | `controller/titanic_controller.py`. `GET /titanic`은 데이터 통계 `TitanicStats`, `GET /titanic/learning`은 `TitanicService.read_learning()`이 조립한 `TitanicLearning`(기준선 + 전략별 교차검증 정확도, 내림차순), `POST /titanic/predict`는 `TitanicPrediction`(`survived` 0/1 + 사용한 전략과 정확도)을 돌려줍니다. 캐시 없이 요청마다 계산합니다 |

- 전략을 고르는 순서: 인자로 넘긴 전략 → `modeling()`에서 고른 전략 순서로 씁니다. `learning()`은 둘 다 없으면 등록된 전략 전체를 평가하고, `postprocessing()`은 예외를 냅니다.
- 메서드 이름이 공통 책임 이름과 달라도 이름을 바꾸지 않고, 이 대응표로 연결합니다.

## 3. 피처

- 순서: `FEATURE_COLUMNS = ["Pclass", "Gender", "Title", "AgeGroup", "FareBand", "Embarked"]`. `to_features()`의 키와 반드시 같아야 합니다(MUST).

| 피처 | 변환 | 구분 |
| --- | --- | --- |
| Pclass | 원값 1~3 | 순서형 |
| Gender | male=0, female=1 | 명목형 |
| Title | 이름에서 뽑습니다. Mr=1, Miss=2, Mrs=3, Master=4, 나머지는 Rare=5. Mlle·Ms는 Miss로, Mme는 Mrs로 바꿉니다 | 명목형 |
| AgeGroup | 16살 단위 5구간(0~4). 결측값은 28.0 | 순서형 |
| FareBand | 경계 7.91 / 14.454 / 31.0 기준 4구간(0~3). 결측값은 14.4542 | 순서형 |
| Embarked | S=0, C=1, Q=2. 결측값은 S | 명목형 |

- 단건 예측 입력은 성별·나이·객실 등급 3개뿐입니다(`TitanicPredictRequest`). 나머지 피처는 예측 시점에 **train**에서만 구한 최빈값으로 채웁니다(MUST, 상수로 박지 않음).
  - Title: 같은 성별·AgeGroup의 최빈값. 그 구간에 train 승객이 없으면(예: 64세 초과 여성) 같은 성별의 최빈값
  - FareBand: 같은 Pclass의 최빈값. 전체 중앙값 운임을 쓰면 1등석도 낮은 구간에 들어가기 때문입니다
  - Embarked: 전체 최빈값(S)

## 4. 전략과 평가 구성

- 등록된 전략: DecisionTree, RandomForest, LogisticRegression, NaiveBayes, SVM, KNN, XGBoost.
- 공통 파이프라인:
  - 명목형 피처 → `OneHotEncoder(handle_unknown="ignore")`
  - 순서형 피처 → `StandardScaler`
  - dense 출력을 강제합니다(GaussianNB 때문).
- 검증 방식: `StratifiedKFold(n_splits=5, shuffle=True)`. 데이터가 작고 생존 비율이 약 38%로 다소 불균형해서 층화 5-fold를 씁니다.
- 지표: `accuracy`. Kaggle 평가 지표와 맞추기 위해서입니다. 불균형이 심하지 않아 단독으로 쓰며, 지표를 늘릴 때는 F1이나 ROC-AUC를 먼저 검토합니다.
- 시드: `42`.
- XGBoost는 Vercel 번들 용량 때문에 `xgboost-cpu` 패키지를 씁니다.

## 5. 기준 수치와 테스트

- 기준선: 다수 클래스(사망) 예측 정확도 약 0.616.
- 5-fold 정확도 (모델 선택용, 2026-12-16 측정): SVM 0.8238, KNN 0.8238, XGBoost 0.8182, RandomForest 0.8159, DecisionTree 0.8115, LogisticRegression 0.8036, NaiveBayes 0.7912.
- `test_titanic.py`에 고정한 값:
  - 행 수: train 891, test 418
  - 전략 이름 집합: `STRATEGY_NAMES`
  - 정확도 하한: 0.7
  - 후처리 검증: train 정확도가 교차검증 점수 −0.05 이상
- 전략을 추가하거나 빼면 `TitanicService.strategies`와 `STRATEGY_NAMES`를 함께 고칩니다(MUST).
- 실행: 저장소 루트에서 `C:\Users\hi\anaconda3\envs\venv\python.exe -m pytest backend/spokes/titanic/test_titanic.py -v`. 테스트가 `backend.spokes.titanic...` 절대 경로로 import하기 때문입니다.
- `titanic/` 패키지 내부 import는 상대 경로(`from ..model...`)만 씁니다(MUST). Vercel 백엔드는 `backend/`를 루트로 배포하므로 `backend.` 접두어 절대 import는 운영에서 `ModuleNotFoundError`로 앱 전체를 멈춥니다.

## 6. 알려진 차이 (ml-common 대비)

해결하면 항목을 지웁니다.

1. **통계 상수 누수 가능성 (ml-common 3.2)**
   - Age·Fare 결측값 대체 값과 FareBand 경계는 train 전체에서 계산한 상수입니다. 그래서 교차검증의 검증 fold 정보가 섞일 수 있습니다.
   - 영향 크기는 **미검증**입니다.
   - 판단하려면, 대체와 구간화를 fold 안에서 fit하는 파이프라인 변환으로 바꾼 버전과 같은 분할·지표로 비교합니다.
2. **fold 간 편차 미보고 (ml-common 4)**
   - 평가 결과로 평균만 돌려줍니다.
   - 반환 구조를 바꿀 때는 Service, 테스트, (외부로 노출한다면) Pydantic 모델과 TypeScript 타입을 함께 고칩니다.
3. **유스케이스 → 인프라 의존 (ml-common 1.1, 1.3 MUST 위반)**
   - `TitanicService`가 구체 전략 7개와 `extract_service`를 직접 import하고 생성합니다.
   - 고칠 때는 전략 목록과 데이터 소스를 바깥 계층에서 주입받도록 바꿉니다.
4. **도메인 → 외부 라이브러리 의존 (ml-common 1.1 SHOULD)**
   - 전략 계약 `LearningStrategy`는 sklearn(`Pipeline`, 교차검증)에, 엔티티 `TitanicModel`은 pydantic에 의존합니다.
   - 현재 구조상 이유: sklearn 파이프라인을 전략 공통 계약으로 쓰고, pydantic으로 레코드 스키마를 검증합니다.
5. **상태 무효화 테스트 부족 (ml-common 6)**
   - 테스트는 새 인스턴스에서만 `modeling()`을 확인합니다. `postprocessing()` 뒤에 전략을 바꾸거나 다시 전처리했을 때 `estimator`·`predictions`가 비워지는지는 검증하지 않습니다.
