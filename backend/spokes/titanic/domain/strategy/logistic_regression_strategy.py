from sklearn.linear_model import LogisticRegression

from .learning_strategy import LearningStrategy


class LogisticRegressionStrategy(LearningStrategy):
    name = "LogisticRegression"

    def create_model(self):
        return LogisticRegression(max_iter=1000, random_state=42)
