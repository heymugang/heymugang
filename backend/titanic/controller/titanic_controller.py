from fastapi import APIRouter

from ..model.titanic_model import (
    TitanicLearning, TitanicPredictRequest, TitanicPrediction, TitanicStats,
)
from ..service.predict_service import PredictService
from ..service.titanic_service import TitanicService


router = APIRouter()


@router.get("/titanic")
def read_stats() -> TitanicStats:
    return TitanicService().read_stats()


@router.get("/titanic/learning")
def read_learning() -> TitanicLearning:
    return TitanicService().read_learning()


@router.post("/titanic/predict")
def predict(data: TitanicPredictRequest) -> TitanicPrediction:
    return PredictService().predict(data)
