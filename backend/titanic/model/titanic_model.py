from pydantic import BaseModel


# GET /titanic 응답 스키마: 필드명이 frontend/components/titanic-content.tsx 의 TitanicStats·DATA_SUMMARY key 와 같아야 합니다.
class TitanicStats(BaseModel):
    train_count: int
    test_count: int
    survivor_count: int
    survival_rate: float
