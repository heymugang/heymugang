from sklearn.neighbors import KNeighborsClassifier

from .learning_strategy import LearningStrategy


class KNNStrategy(LearningStrategy):
    name = "KNN"

    def create_model(self):
        return KNeighborsClassifier(n_neighbors=5)
