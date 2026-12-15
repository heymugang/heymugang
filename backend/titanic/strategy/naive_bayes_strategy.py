from sklearn.naive_bayes import GaussianNB

from .learning_strategy import LearningStrategy


class NaiveBayesStrategy(LearningStrategy):
    name = "NaiveBayes"

    def create_model(self):
        return GaussianNB()
