import pytest

from backend.titanic.service.titanic_service import TitanicService
from backend.titanic.strategy.decision_tree_strategy import DecisionTreeStrategy
from backend.titanic.strategy.logistic_regression_strategy import LogisticRegressionStrategy


# preprocess → modeling → learning(스코어링) → postprocessing 까지만 검증합니다. (submit 제외)
class TestTitanic:
    TRAIN_COUNT = 891
    TEST_COUNT = 418
    STRATEGY_NAMES = {
        "DecisionTree", "RandomForest", "LogisticRegression",
        "NaiveBayes", "SVM", "KNN", "XGBoost",
    }

    @classmethod
    def setup_class(cls):
        # 7개 전략 교차검증 점수는 한 번만 계산해 여러 테스트에서 재사용합니다.
        cls.service = TitanicService()
        cls.service.preprocess()
        cls.scores = cls.service.learning()

    def new_service(self) -> TitanicService:
        service = TitanicService()
        service.preprocess()
        return service

    # ---- 전처리 ----
    def test_preprocess_shapes(self):
        service = self.service
        assert list(service.train.columns) == TitanicService.FEATURE_COLUMNS
        assert list(service.test.columns) == TitanicService.FEATURE_COLUMNS
        assert service.train.shape == (self.TRAIN_COUNT, len(TitanicService.FEATURE_COLUMNS))
        assert service.test.shape == (self.TEST_COUNT, len(TitanicService.FEATURE_COLUMNS))
        assert len(service.label) == self.TRAIN_COUNT
        assert len(service.test_ids) == self.TEST_COUNT

    def test_preprocess_has_no_missing_values(self):
        assert not self.service.train.isna().any().any()
        assert not self.service.test.isna().any().any()
        assert set(self.service.label.unique()) == {0, 1}

    def test_steps_require_preprocess(self):
        service = TitanicService()
        with pytest.raises(RuntimeError):
            service.learning()
        with pytest.raises(RuntimeError):
            service.postprocessing(DecisionTreeStrategy())

    # ---- 모델링 ----
    def test_modeling_selects_strategy(self):
        service = self.new_service()
        strategy = DecisionTreeStrategy()
        service.modeling(strategy)
        assert service.strategy is strategy
        assert service.estimator is None
        assert service.predictions is None

    # ---- 학습(스코어링) ----
    def test_learning_scores_all_strategies(self):
        assert set(self.scores) == self.STRATEGY_NAMES
        for name, score in self.scores.items():
            assert isinstance(score, float), name
            # 6개 피처 기준 교차검증 정확도는 다수 클래스 비율(약 0.616)보다 높아야 합니다.
            assert 0.7 <= score <= 1.0, f"{name}: {score}"

    def test_learning_scores_selected_strategy_only(self):
        service = self.new_service()
        service.modeling(LogisticRegressionStrategy())
        scores = service.learning()
        assert list(scores) == ["LogisticRegression"]
        assert scores["LogisticRegression"] == pytest.approx(self.scores["LogisticRegression"])

    def test_learning_is_deterministic(self):
        service = self.new_service()
        scores = service.learning(DecisionTreeStrategy())
        assert scores["DecisionTree"] == pytest.approx(self.scores["DecisionTree"])

    def test_read_learning_reports_scores_with_baseline(self):
        # GET /titanic/learning 응답: 전략 7개 점수(내림차순)와 다수 클래스 기준선
        result = TitanicService().read_learning()
        names = [score.name for score in result.scores]
        accuracies = [score.accuracy for score in result.scores]

        assert set(names) == self.STRATEGY_NAMES
        assert accuracies == sorted(accuracies, reverse=True)
        assert result.baseline_accuracy == pytest.approx(549 / 891)
        for score in result.scores:
            assert score.accuracy == pytest.approx(self.scores[score.name])
            assert score.accuracy > result.baseline_accuracy, score.name

    # ---- 후처리 ----
    def test_postprocessing_requires_strategy(self):
        service = self.new_service()
        with pytest.raises(RuntimeError):
            service.postprocessing()

    def test_postprocessing_predicts_test_set(self):
        service = self.new_service()
        strategy = DecisionTreeStrategy()
        service.modeling(strategy)
        predictions = service.postprocessing()

        assert len(predictions) == self.TEST_COUNT
        assert set(predictions) <= {0, 1}
        assert service.predictions == predictions
        assert service.strategy is strategy
        assert service.estimator is not None

    def test_postprocessing_uses_best_scored_strategy(self):
        service = self.new_service()
        best_name = max(self.scores, key=self.scores.get)
        best = next(s for s in service.strategies if s.name == best_name)

        predictions = service.postprocessing(best)

        assert service.strategy is best
        assert len(predictions) == self.TEST_COUNT
        # 전체 학습 데이터 정확도가 교차검증 점수 근처 이상이어야 합니다(과소적합 방지 확인).
        train_accuracy = service.estimator.score(service.train, service.label)
        assert train_accuracy >= self.scores[best_name] - 0.05
