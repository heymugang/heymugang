from xgboost import XGBClassifier

from .learning_strategy import LearningStrategy


class XGBoostStrategy(LearningStrategy):
    name = "XGBoost"

    def create_model(self):
        return XGBClassifier(n_estimators=100, random_state=42, eval_metric="logloss")
