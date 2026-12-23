from abc import ABC, abstractmethod
from collections.abc import Sequence

import numpy as np

from ..vos.allocation_plan import AllocationPlan
from ..constants.allocation_constants import StrategyName

# 비례 가중치가 0인 구도 상한까지 채울 수 있도록 더하는 아주 작은 값(결과 대수에는 영향 없음)
WEIGHT_EPSILON = 1e-9
SEARCH_STEPS = 200


class AllocationStrategy(ABC):
    """Strategy: CCTV 추가 배분 알고리즘의 공통 계약.

    allocate 는 plan.districts 순서의 정수 배분 대수를 돌려주며,
    합계 = total_units, 구별 min_units 이상 max_units 이하를 지켜야 합니다.
    """

    name: StrategyName

    def __init__(self):
        pass

    @abstractmethod
    def allocate(self, plan: AllocationPlan) -> list[int]:
        """plan 을 받아 자치구별 추가 배분 대수를 돌려줍니다."""

    @staticmethod
    def bounded_apportion(
        plan: AllocationPlan, base: Sequence[float], weights: Sequence[float],
    ) -> list[int]:
        """목표 x_i = clip(base_i + λ·w_i, 최소, 최대)의 합이 총 대수가 되는 λ 를 이분 탐색으로 찾고,
        최대 잔여(largest remainder) 방식으로 정수화합니다. 비례형 전략들이 공유합니다."""
        low_units, high_units, total = plan.min_units, plan.max_units, plan.total_units
        base_array = np.asarray(base, dtype=float)
        weight_array = np.asarray(weights, dtype=float) + WEIGHT_EPSILON

        def filled(scale: float) -> np.ndarray:
            return np.clip(base_array + scale * weight_array, low_units, high_units)

        low, high = 0.0, 1.0
        while filled(high).sum() < total:
            high *= 2
        for _ in range(SEARCH_STEPS):
            middle = (low + high) / 2
            if filled(middle).sum() < total:
                low = middle
            else:
                high = middle
        target = filled(high)

        units = np.clip(np.floor(target + 1e-9), low_units, high_units).astype(int)
        remainder = total - int(units.sum())
        fractions = target - units
        scores = np.asarray(plan.demand_scores)
        # 소수부가 큰 구부터(같으면 수요 점수가 높은 구부터) 구마다 최대 1대씩 조정합니다.
        # 남는 대수(소수부 합)는 구 수보다 작으므로 한 바퀴로 충분합니다. 어긋나면 검증 체인이 잡습니다.
        order = sorted(range(len(units)), key=lambda index: (-fractions[index], -scores[index]))
        for index in order:
            if remainder == 0:
                break
            if units[index] < high_units:
                units[index] += 1
                remainder -= 1
        for index in reversed(order):
            if remainder == 0:
                break
            if units[index] > low_units:
                units[index] -= 1
                remainder += 1
        return [int(value) for value in units]
