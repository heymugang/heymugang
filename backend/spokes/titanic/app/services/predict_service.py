import pandas as pd

from ...domain.entities.titanic_model import StrategyAccuracy, TitanicModel, TitanicPredictRequest
from ..dtos.titanic_dto import TitanicPrediction
from .titanic_service import TitanicService


class PredictService:
    """Use case: 승객 한 명의 생존 여부를 교차검증 최고 전략으로 예측합니다.

    전처리·평가·학습은 TitanicService 의 기존 흐름(preprocess → learning → postprocessing)을
    그대로 쓰고, 여기서는 입력 3개(성별·나이·객실 등급)를 피처 한 행으로 바꾸는 일만 합니다.
    """

    def predict(self, data: TitanicPredictRequest) -> TitanicPrediction:
        service = TitanicService()
        service.preprocess()
        scores = service.learning()
        best_name = max(scores, key=scores.get)
        best = next(s for s in service.strategies if s.name == best_name)
        service.postprocessing(best)  # train 전체로 fit 한 estimator 를 만듭니다.

        passenger = self.to_features(data, service.train)
        survived = int(service.estimator.predict(passenger)[0])

        return TitanicPrediction(
            survived=survived,
            strategy=StrategyAccuracy(name=best_name, accuracy=scores[best_name]),
        )

    @staticmethod
    def to_features(data: TitanicPredictRequest, train: pd.DataFrame) -> pd.DataFrame:
        """입력 3개를 FEATURE_COLUMNS 한 행으로 바꿉니다.

        입력에 없는 Title·FareBand·Embarked 는 학습 데이터(train)에서만 구한 최빈값으로 채웁니다.
        - Title: 같은 성별·나이 구간의 최빈값. 그 구간에 승객이 없으면 같은 성별의 최빈값
        - FareBand: 같은 객실 등급의 최빈값
        - Embarked: 전체 최빈값
        """
        gender = TitanicModel.GENDER_CODES[data.gender]
        age_group = TitanicModel.to_age_group(data.age)

        same_gender = train[train["Gender"] == gender]
        peers = same_gender[same_gender["AgeGroup"] == age_group]
        title_source = peers if not peers.empty else same_gender
        same_class = train[train["Pclass"] == data.pclass]

        row = {
            "Pclass": data.pclass,
            "Gender": gender,
            "Title": int(title_source["Title"].mode()[0]),
            "AgeGroup": age_group,
            "FareBand": int(same_class["FareBand"].mode()[0]),
            "Embarked": int(train["Embarked"].mode()[0]),
        }
        return pd.DataFrame([row], columns=TitanicService.FEATURE_COLUMNS)
