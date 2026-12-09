from fastapi import APIRouter

from ..model.titanic_model import TitanicStats
from ..service.titanic_service import TitanicService


router = APIRouter()


@router.get("/titanic")
def read_stats() -> TitanicStats:
    return TitanicService().read_stats()


