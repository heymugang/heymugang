from pathlib import Path
import csv

import pandas as pd

from ...domain.entities.titanic_model import StrategyAccuracy, TitanicModel
from ..dtos.titanic_dto import TitanicLearning, TitanicStats
from ...extract_service import read_train, read_csv

from ...domain.strategies.learning_strategy import LearningStrategy
from ...domain.strategies.decision_tree_strategy import DecisionTreeStrategy
from ...domain.strategies.random_forest_strategy import RandomForestStrategy
from ...domain.strategies.logistic_regression_strategy import LogisticRegressionStrategy
from ...domain.strategies.naive_bayes_strategy import NaiveBayesStrategy
from ...domain.strategies.svm_strategy import SVMStrategy
from ...domain.strategies.knn_strategy import KNNStrategy
from ...domain.strategies.xgboost_strategy import XGBoostStrategy


class TitanicService:
    """Context: organizes the workflow and delegates algorithms to strategies."""

    FEATURE_COLUMNS = [
        "Pclass", "Gender", "Title", "AgeGroup", "FareBand", "Embarked",
    ]

    def __init__(self):
        self.train: pd.DataFrame | None = None
        self.label: pd.Series | None = None
        self.test: pd.DataFrame | None = None
        self.test_ids: list[int] = []

        self.strategy: LearningStrategy | None = None
        self.estimator = None
        self.predictions: list[int] | None = None

        self.strategies = [
            DecisionTreeStrategy(),
            RandomForestStrategy(),
            LogisticRegressionStrategy(),
            NaiveBayesStrategy(),
            SVMStrategy(),
            KNNStrategy(),
            XGBoostStrategy(),
        ]

    def read_stats(self) -> TitanicStats:
        train_rows = read_train()
        train_count = len(train_rows)
        survivor_count = sum(row["Survived"] == "1" for row in train_rows)
        test_count = len(read_csv("test.csv"))

        # 응답 키 ↔ 프론트 매핑: frontend/components/titanic-content.tsx 의 DATA_SUMMARY key 와 1:1
        return TitanicStats(
            train_count=train_count,
            test_count=test_count,
            survivor_count=survivor_count,
            survival_rate=100 * survivor_count / train_count if train_count else 0.0,
        )

    def read_learning(self) -> TitanicLearning:
        """Evaluate every registered strategy and report it with the baseline."""
        self.preprocess()
        scores = self.learning()
        survival_ratio = float(self.label.mean())

        return TitanicLearning(
            baseline_accuracy=max(survival_ratio, 1 - survival_ratio),
            scores=[
                StrategyAccuracy(name=name, accuracy=accuracy)
                for name, accuracy in sorted(
                    scores.items(), key=lambda item: item[1], reverse=True
                )
            ],
        )

    @staticmethod
    def encode_row(row: dict[str, str]) -> dict[str, int]:
        return TitanicModel.from_row(row).to_features()

    def preprocess(self) -> None:
        """Load CSV files and encode each passenger."""
        train_rows = read_train()
        test_rows = read_csv("test.csv")

        train = pd.DataFrame(
            [self.encode_row(row) for row in train_rows],
            columns=self.FEATURE_COLUMNS,
        )
        test = pd.DataFrame(
            [self.encode_row(row) for row in test_rows],
            columns=self.FEATURE_COLUMNS,
        )
        label = pd.Series(
            [int(row["Survived"]) for row in train_rows],
            name="Survived",
        )
        test_ids = [int(row["PassengerId"]) for row in test_rows]

        self.train, self.test, self.label, self.test_ids = (
            train, test, label, test_ids
        )
        self.estimator = None
        self.predictions = None

    def modeling(self, strategy: LearningStrategy) -> None:
        """Select or replace the learning strategy."""
        self.strategy = strategy
        self.estimator = None
        self.predictions = None

    def learning(
        self, strategy: LearningStrategy | None = None
    ) -> dict[str, float]:
        """Evaluate one strategy, or all seven if none has been selected."""
        self._require_preprocessed()

        selected = strategy if strategy is not None else self.strategy
        strategies = [selected] if selected is not None else self.strategies

        return {
            strategy.name: float(strategy.execute(self.train, self.label))
            for strategy in strategies
        }

    def postprocessing(
        self, strategy: LearningStrategy | None = None
    ) -> list[int]:
        """Fit the selected strategy on the full train set and predict."""
        self._require_preprocessed()

        selected = strategy if strategy is not None else self.strategy
        if selected is None:
            raise RuntimeError("modeling()으로 학습 전략을 먼저 선택하세요.")

        estimator = selected.create_pipeline()
        estimator.fit(self.train, self.label)
        predictions = [int(value) for value in estimator.predict(self.test)]

        self.strategy = selected
        self.estimator = estimator
        self.predictions = predictions

        return predictions

    def submit(
        self, output_path: str | Path | None = None
    ) -> list[dict[str, int]]:
        """Return Kaggle submission data; optionally save it to a local CSV."""
        if self.predictions is None:
            raise RuntimeError("postprocessing()을 먼저 실행하세요.")

        rows = [
            {"PassengerId": passenger_id, "Survived": survived}
            for passenger_id, survived in zip(self.test_ids, self.predictions)
        ]

        if output_path is not None:
            with Path(output_path).open(
                "w", encoding="utf-8", newline=""
            ) as file:
                writer = csv.DictWriter(
                    file, fieldnames=["PassengerId", "Survived"]
                )
                writer.writeheader()
                writer.writerows(rows)

        return rows

    def _require_preprocessed(self) -> None:
        if self.train is None or self.test is None or self.label is None:
            raise RuntimeError("preprocess()를 먼저 실행하세요.")
