from fastapi import APIRouter

from ......domain.entities.titanic_model import TitanicPredictRequest
from ..schema.titanic_schema import TitanicLearning, TitanicPrediction, TitanicStats
from ......app.services.predict_service import PredictService
from ......app.services.titanic_service import TitanicService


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
