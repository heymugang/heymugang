from sklearn.tree import DecisionTreeClassifier

from .learning_strategy import LearningStrategy


class DecisionTreeStrategy(LearningStrategy):
    name = "DecisionTree"

    def create_model(self):
        return DecisionTreeClassifier(random_state=42)
