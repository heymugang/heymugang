import csv
import logging
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..model.titanic_model import TitanicStats


DATA_DIR = Path(__file__).resolve().parents[1] / "data"
logger = logging.getLogger(__name__)


class TitanicService:
    def extract_train_data(self) -> list[dict[str, str]]:
        with (DATA_DIR / "train.csv").open(encoding="utf-8-sig", newline="") as train:
            train_rows = list(csv.DictReader(train))
        return train_rows


def get_titanic_stats() -> "TitanicStats":
    from ..model.titanic_model import TitanicStats

    train_rows = TitanicService().extract_train_data()
    train_count = len(train_rows)
    survivor_count = sum(row["Survived"] == "1" for row in train_rows)

    with (DATA_DIR / "test.csv").open(encoding="utf-8-sig", newline="") as test:
        test_count = sum(1 for _ in csv.DictReader(test))

    return TitanicStats(
        train_count=train_count,
        test_count=test_count,
        survivor_count=survivor_count,
        survival_rate=round(survivor_count * 100 / train_count, 1) if train_count else 0,
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    service = TitanicService()
    train_rows = service.extract_train_data()
    logger.info("train.csv 행 수: %d", len(train_rows))
    print(train_rows[0])