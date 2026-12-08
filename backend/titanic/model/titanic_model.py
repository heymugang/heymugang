from pydantic import BaseModel


class TitanicStats(BaseModel):
    train_count: int
    test_count: int
    survivor_count: int
    survival_rate: float
