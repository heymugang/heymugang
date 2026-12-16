from fastapi import APIRouter

from ..model.titanic_model import TitanicLearning, TitanicStats
from ..service.titanic_service import TitanicService


router = APIRouter()


@router.get("/titanic")
def read_stats() -> TitanicStats:
    return TitanicService().read_stats()


@router.get("/titanic/learning")
def read_learning() -> TitanicLearning:
    return TitanicService().read_learning()
