from sklearn.svm import SVC

from .learning_strategy import LearningStrategy


class SVMStrategy(LearningStrategy):
    name = "SVM"

    def create_model(self):
        return SVC(kernel="rbf")
