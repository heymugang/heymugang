from pydantic import BaseModel

from ...domain.entities.titanic_model import StrategyAccuracy

# Titanic 응답 DTO: app 계층(Service)이 만들어 돌려주고, adapter 의 schema 가 그대로 API 응답으로 씁니다.
# 필드명은 frontend/components/titanic-content.tsx 의 같은 이름 타입과 같아야 합니다.


# POST /titanic/predict 응답
class TitanicPrediction(BaseModel):
    survived: int  # 0 = 사망, 1 = 생존
    strategy: StrategyAccuracy  # 예측에 쓴 교차검증 최고 전략과 그 정확도


# GET /titanic/learning 응답
class TitanicLearning(BaseModel):
    baseline_accuracy: float  # 다수 클래스(사망)만 예측했을 때의 정확도(0~1)
    scores: list[StrategyAccuracy]  # 정확도 내림차순


# GET /titanic 응답: 필드명이 titanic-content.tsx 의 TitanicStats·DATA_SUMMARY key 와 같아야 합니다.
class TitanicStats(BaseModel):
    train_count: int
    test_count: int
    survivor_count: int
    survival_rate: float
