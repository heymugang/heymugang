import csv
import logging
from pathlib import Path

from ..model.titanic_model import TitanicStats

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


class TitanicService:
    def ctextra_train_data(self) -> list[dict[str, str]]:
        with (DATA_DIR / "train.csv").open(encoding="utf-8", newline="") as train_file:
            train_data = list(csv.DictReader(train_file))

        logging.getLogger("uvicorn.error").info("train.csv rows: %d", len(train_data))
        return train_data

    def read_stats(self) -> TitanicStats:
        train_data = self.ctextra_train_data()
        train_count = len(train_data)
        survivor_count = sum(row["Survived"] == "1" for row in train_data)
        with (DATA_DIR / "test.csv").open(encoding="utf-8", newline="") as test_file:
            test_count = sum(1 for _ in csv.DictReader(test_file))

        # 응답 키 ↔ 프론트 매핑: frontend/components/titanic-content.tsx 의 DATA_SUMMARY key 와 1:1
        summary = {
            "train_count": train_count,
            "test_count": test_count,
            "survivor_count": survivor_count,
            "survival_rate": 100 * survivor_count / train_count if train_count else 0.0,
        }
        logging.getLogger("uvicorn.error").info("Titanic data summary: %s", summary)
        return TitanicStats(**summary)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    TitanicService().ctextra_train_data()
