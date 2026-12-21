from abc import ABC, abstractmethod

import pandas as pd

from ...dtos.titanic_dto import TitanicPrediction
from ....domain.entities.titanic_model import TitanicPredictRequest


class PredictService(ABC):
    """Use case: 승객 한 명의 생존 여부를 교차검증 최고 전략으로 예측합니다.

    전처리·평가·학습은 TitanicService 의 기존 흐름(preprocess → learning → postprocessing)을
    그대로 쓰고, 여기서는 입력 3개(성별·나이·객실 등급)를 피처 한 행으로 바꾸는 일만 합니다.
    """
    @abstractmethod
    def predict(self, data: TitanicPredictRequest) -> TitanicPrediction:
        ...
        
    @abstractmethod
    def to_features(data: TitanicPredictRequest, train: pd.DataFrame) -> pd.DataFrame:
        ...
        
         