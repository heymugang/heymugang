from random import Random

from ..model.allocation_request import AllocationPlan
from .allocation_strategy import AllocationStrategy
from .weighted_strategy import WeightedStrategy


class GeneticStrategy(AllocationStrategy):
    name = "genetic"

    def __init__(self):
        pass

    def allocate(self, plan: AllocationPlan) -> list[int]:
        rng = Random(42)
        n = len(plan.districts)
        low = plan.min_units
        high = plan.max_units
        total = plan.total_units

        # 배분 제약조건 보정
        def repair(genes):
            difference = total - sum(genes)
            order = list(range(n))
            rng.shuffle(order)

            for i in order:
                if difference > 0:
                    delta = min(difference, high - genes[i])
                else:
                    delta = max(difference, low - genes[i])

                genes[i] += delta
                difference -= delta

                if difference == 0:
                    break

            return genes

        # 적합도 평가
        def fitness(genes):
            return sum(score * units for score, units
                       in zip(plan.demand_scores, genes))

        # 초기 개체군 생성
        population = [WeightedStrategy().allocate(plan)]

        for _ in range(31):
            population.append(repair([
                rng.randint(low, high) for _ in range(n)
            ]))

        # 70세대 진화
        for _ in range(70):
            population.sort(key=fitness, reverse=True)
            next_population = population[:4]

            while len(next_population) < 32:
                # 우수한 부모 선택
                a = max(rng.sample(population, 3), key=fitness)
                b = max(rng.sample(population, 3), key=fitness)

                # 교차
                child = repair([
                    rng.choice((x, y))
                    for x, y in zip(a, b)
                ])

                # 돌연변이
                if n > 1 and rng.random() < 0.8:
                    i, j = rng.sample(range(n), 2)
                    limit = min(child[i] - low, high - child[j])

                    if limit > 0:
                        amount = rng.randint(1, limit)
                        child[i] -= amount
                        child[j] += amount

                next_population.append(child)

            population = next_population

        return max(population, key=fitness)
