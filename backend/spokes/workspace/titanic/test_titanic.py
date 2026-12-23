import pytest
from pydantic import ValidationError

from backend.spokes.workspace.titanic.domain.entities.titanic_model import TitanicPredictRequest
from backend.spokes.workspace.titanic.app.services.predict_service import PredictService
from backend.spokes.workspace.titanic.app.services.titanic_service import TitanicService
from backend.spokes.workspace.titanic.domain.strategies.decision_tree_strategy import DecisionTreeStrategy
from backend.spokes.workspace.titanic.domain.strategies.logistic_regression_strategy import LogisticRegressionStrategy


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


# 생존 예측(POST /titanic/predict): 입력 3개 → 피처 한 행 → 교차검증 최고 전략으로 예측
class TestPredict:
    @classmethod
    def setup_class(cls):
        service = TitanicService()
        service.preprocess()
        cls.train = service.train

    def features(self, gender: str, age: float, pclass: int) -> dict[str, int]:
        request = TitanicPredictRequest(gender=gender, age=age, pclass=pclass)
        frame = PredictService.to_features(request, self.train)
        assert list(frame.columns) == TitanicService.FEATURE_COLUMNS
        assert len(frame) == 1
        return frame.iloc[0].to_dict()

    def test_to_features_maps_inputs(self):
        row = self.features("female", 30, 2)
        assert row["Gender"] == 1
        assert row["Pclass"] == 2
        assert row["AgeGroup"] == 1

    def test_to_features_imputes_from_train(self):
        # 남자 아이는 Master(4), 1등석 운임 구간은 최상위(3), 승선 항구는 S(0)
        row = self.features("male", 5, 1)
        assert row["Title"] == 4
        assert row["FareBand"] == 3
        assert row["Embarked"] == 0

    def test_to_features_falls_back_to_gender_title(self):
        # train 에 64세 초과 여성이 없어 같은 성별 최빈 호칭으로 채웁니다.
        female = self.train[self.train["Gender"] == 1]
        row = self.features("female", 70, 1)
        assert row["AgeGroup"] == 4
        assert row["Title"] == int(female["Title"].mode()[0])

    def test_request_validation(self):
        with pytest.raises(ValidationError):
            TitanicPredictRequest(gender="male", age=30, pclass=4)
        with pytest.raises(ValidationError):
            TitanicPredictRequest(gender="unknown", age=30, pclass=1)
        with pytest.raises(ValidationError):
            TitanicPredictRequest(gender="male", age=-1, pclass=1)

    def test_predict_uses_best_strategy(self):
        result = PredictService().predict(
            TitanicPredictRequest(gender="female", age=30, pclass=1)
        )
        scores = TitanicService()
        scores.preprocess()
        best = max(scores.learning().items(), key=lambda item: item[1])

        assert result.survived in (0, 1)
        assert result.strategy.name == best[0]
        assert result.strategy.accuracy == pytest.approx(best[1])

    def test_predict_follows_known_patterns(self):
        # 1등석 성인 여성은 생존, 3등석 성인 남성은 사망으로 예측되어야 합니다.
        service = PredictService()
        assert service.predict(TitanicPredictRequest(gender="female", age=30, pclass=1)).survived == 1
        assert service.predict(TitanicPredictRequest(gender="male", age=30, pclass=3)).survived == 0
