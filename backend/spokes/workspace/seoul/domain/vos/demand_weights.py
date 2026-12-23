import math

from pydantic import BaseModel, Field, model_validator


class DemandWeights(BaseModel):
    """치안 수요 점수 가중치. 기본값은 05 설계안이며, 바꿀 때는 이 모델 인스턴스만 새로 넘깁니다."""

    crime_rate: float = Field(default=0.4, ge=0, le=1)  # 인구 대비 범죄 발생률
    cctv_shortage: float = Field(default=0.3, ge=0, le=1)  # CCTV 부족도(1 − 정규화 CCTV 밀도)
    population: float = Field(default=0.2, ge=0, le=1)  # 인구수
    arrest_need: float = Field(default=0.1, ge=0, le=1)  # 검거율 보완 필요도(1 − 정규화 검거율)

    @model_validator(mode="after")
    def check_sum(self) -> "DemandWeights":
        total = self.crime_rate + self.cctv_shortage + self.population + self.arrest_need
        if not math.isclose(total, 1.0, abs_tol=1e-9):
            raise ValueError("가중치의 합은 1이어야 합니다.")
        return self
