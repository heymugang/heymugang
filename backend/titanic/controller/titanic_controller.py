from fastapi import APIRouter

from ..model.titanic_model import TitanicStats


router = APIRouter(prefix="/titanic")


@router.get("/stats", response_model=TitanicStats)
def read_stats() -> TitanicStats:
    return TitanicStats(
        train_count=0,
        test_count=0,
        survivor_count=0,
        survival_rate=0,
    )

