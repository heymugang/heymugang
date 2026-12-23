from typing import Literal


# 배분 알고리즘 이름: strategy 의 name 과 같아야 합니다.
StrategyName = Literal["equal", "proportional", "weighted", "greedy", "integer_programming", "genetic"]

# 배분 연도는 '설치 계획 연도' 라벨입니다. 분석 데이터(CCTV 2026.6, 범죄·인구 2025)는 바뀌지 않으며 미래 예측이 아닙니다.
DEFAULT_PLAN_YEAR = 2027
MIN_PLAN_YEAR = 2026
MAX_PLAN_YEAR = 2035
