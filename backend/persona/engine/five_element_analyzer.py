"""오행 분포와 퍼센트 산정(docs/saju-analysis-rules.md 2장).

- 겉글자 분포(surface): 천간·지지 한 글자당 1점(지지는 정기 오행). 8글자(시간 미상이면 6글자).
- 가중 분포(weighted): 천간 1점, 지지는 지장간 월률분야 비율로 나눈 1점, 단 월지(월령)는 2점.
  → 시간을 알면 총점 9(천간 4 + 지지 1+2+1+1), 모르면 7.
- 퍼센트는 소수 첫째 자리까지, 최대 나머지 방식으로 합계를 정확히 100.0 으로 맞춥니다.
"""

from typing import Literal

from .element_table import ELEMENTS, ElementTable
from .manseryeok_types import FourPillars, Pillar
from .saju_analysis_types import ElementBalance, ElementDistribution, PillarKey

BRANCH_WEIGHTS = {"year": 1.0, "month": 2.0, "day": 1.0, "hour": 1.0}
STEM_WEIGHT = 1.0
EXCESSIVE_PERCENT = 30.0
DEFICIENT_PERCENT = 10.0


class FiveElementAnalyzer:

    def __init__(self):
        pass

    @staticmethod
    def present_pillars(pillars: FourPillars) -> list[tuple[PillarKey, Pillar]]:
        items: list[tuple[PillarKey, Pillar]] = [("year", pillars.year), ("month", pillars.month), ("day", pillars.day)]
        if pillars.hour is not None:
            items.append(("hour", pillars.hour))
        return items

    def weighted_positions(self, pillars: FourPillars) -> list[tuple[str, str, int, float]]:
        """(위치, "stem"|"branch", 천간 인덱스, 가중치) 목록. 지지는 지장간별로 나뉩니다."""
        rows = []
        for key, pillar in self.present_pillars(pillars):
            rows.append((key, "stem", pillar.index % 10, STEM_WEIGHT))
            for stem, ratio in ElementTable.hidden_stem_weights(pillar.index % 12):
                rows.append((key, "branch", stem, BRANCH_WEIGHTS[key] * ratio))
        return rows

    def analyze(self, pillars: FourPillars) -> ElementBalance:
        surface = [0.0] * 5
        for _, pillar in self.present_pillars(pillars):
            surface[ElementTable.stem_element(pillar.index % 10)] += 1
            surface[ElementTable.branch_element(pillar.index % 12)] += 1
        weighted = [0.0] * 5
        for _, _, stem, weight in self.weighted_positions(pillars):
            weighted[ElementTable.stem_element(stem)] += weight

        surface_dist = self._distribution("surface", surface)
        weighted_dist = self._distribution("weighted", weighted)
        top = max(weighted)
        bottom = min(weighted)
        return ElementBalance(
            surface=surface_dist,
            weighted=weighted_dist,
            strongest=[ELEMENTS[i] for i, w in enumerate(weighted) if abs(w - top) < 1e-9],
            weakest=[ELEMENTS[i] for i, w in enumerate(weighted) if abs(w - bottom) < 1e-9],
            missing=[ELEMENTS[i] for i, c in enumerate(surface) if c == 0],
            excessive=[e for e, p in weighted_dist.percentages.items() if p >= EXCESSIVE_PERCENT],
            deficient=[e for e, p in weighted_dist.percentages.items() if p <= DEFICIENT_PERCENT],
            character_count=int(sum(surface)),
        )

    @staticmethod
    def percentages(values: list[float]) -> list[float]:
        """최대 나머지 방식: 0.1% 단위로 내림한 뒤 남은 0.1% 를 나머지가 큰 순서로 배분해 합계 100.0."""
        total = sum(values)
        raw = [v / total * 1000 for v in values]  # 0.1% 단위
        floors = [int(r) for r in raw]
        remaining = 1000 - sum(floors)
        order = sorted(range(len(values)), key=lambda i: (raw[i] - floors[i], values[i]), reverse=True)
        for i in order[:remaining]:
            floors[i] += 1
        return [f / 10 for f in floors]

    def _distribution(self, basis: Literal["surface", "weighted"], values: list[float]) -> ElementDistribution:
        percents = self.percentages(values)
        return ElementDistribution(
            basis=basis,
            total_weight=round(sum(values), 6),
            weights={ELEMENTS[i]: round(v, 6) for i, v in enumerate(values)},
            percentages={ELEMENTS[i]: p for i, p in enumerate(percents)},
        )
