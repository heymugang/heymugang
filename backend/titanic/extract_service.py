import csv
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"


def read_csv(file_name: str) -> list[dict[str, str]]:
    """data/ 폴더의 CSV 파일을 원본 컬럼명 그대로 행 목록으로 읽습니다."""
    with (DATA_DIR / file_name).open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def read_train() -> list[dict[str, str]]:
    return read_csv("train.csv")
