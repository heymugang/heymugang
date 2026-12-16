from typing import ClassVar, Literal

from pydantic import BaseModel, Field


# GET /titanic 응답 스키마: 필드명이 frontend/components/titanic-content.tsx 의 TitanicStats·DATA_SUMMARY key 와 같아야 합니다.
class TitanicStats(BaseModel):
    train_count: int
    test_count: int
    survivor_count: int
    survival_rate: float


# GET /titanic/learning 응답 스키마: frontend/components/titanic-content.tsx 의 TitanicLearning 타입과 키가 같아야 합니다.
class StrategyAccuracy(BaseModel):
    name: str
    accuracy: float  # 층화 5-fold 교차검증 평균 정확도(0~1). 모델 선택용 점수입니다.


class TitanicLearning(BaseModel):
    baseline_accuracy: float  # 다수 클래스(사망)만 예측했을 때의 정확도(0~1)
    scores: list[StrategyAccuracy]  # 정확도 내림차순


# POST /titanic/predict 요청·응답 스키마: frontend/components/titanic-content.tsx 의 같은 이름 타입과 키가 같아야 합니다.
# 필드명은 Passenger 와 같습니다(gender, age, pclass, survived).
class TitanicPredictRequest(BaseModel):
    gender: Literal["male", "female"]
    age: float = Field(ge=0, le=100)
    pclass: Literal[1, 2, 3]


class TitanicPrediction(BaseModel):
    survived: int  # 0 = 사망, 1 = 생존
    strategy: StrategyAccuracy  # 예측에 쓴 교차검증 최고 전략과 그 정확도


# train.csv / test.csv 한 행(승객) 스키마: CSV 컬럼을 snake_case 로 바꾸고 Sex 는 gender 로 씁니다.
# test.csv 에는 Survived 가 없고, Age·Cabin·Embarked 는 빈 값이 있어 None 을 허용합니다.
class Passenger(BaseModel):
    passenger_id: int
    survived: int | None = None
    pclass: int
    name: str
    gender: str
    age: float | None = None
    sib_sp: int
    parch: int
    ticket: str
    fare: float | None = None
    cabin: str | None = None
    embarked: str | None = None


# 승객 한 명을 학습용 숫자 피처로 바꾸는 모델: Passenger 필드를 그대로 쓰고 from_row / to_features 만 더합니다.
class TitanicModel(Passenger):
    # 결측값 대체에 쓰는 train.csv 기준 중앙값
    AGE_MEDIAN: ClassVar[float] = 28.0
    FARE_MEDIAN: ClassVar[float] = 14.4542

    GENDER_CODES: ClassVar[dict[str, int]] = {"male": 0, "female": 1}
    EMBARKED_CODES: ClassVar[dict[str, int]] = {"S": 0, "C": 1, "Q": 2}
    TITLE_CODES: ClassVar[dict[str, int]] = {"Mr": 1, "Miss": 2, "Mrs": 3, "Master": 4, "Rare": 5}
    TITLE_ALIASES: ClassVar[dict[str, str]] = {"Mlle": "Miss", "Ms": "Miss", "Mme": "Mrs"}

    @classmethod
    def from_row(cls, row: dict[str, str]) -> "TitanicModel":
        """CSV 한 행(원본 컬럼명)을 snake_case 필드로 옮깁니다. 빈 문자열은 None 으로 둡니다."""
        def optional(key: str) -> str | None:
            value = row.get(key, "")
            return value if value != "" else None

        return cls(
            passenger_id=int(row["PassengerId"]),
            survived=optional("Survived"),
            pclass=int(row["Pclass"]),
            name=row["Name"],
            gender=row["Sex"],
            age=optional("Age"),
            sib_sp=int(row["SibSp"]),
            parch=int(row["Parch"]),
            ticket=row["Ticket"],
            fare=optional("Fare"),
            cabin=optional("Cabin"),
            embarked=optional("Embarked"),
        )

    def title(self) -> str:
        # "Braund, Mr. Owen Harris" -> "Mr"
        raw = self.name.split(",", 1)[-1].split(".", 1)[0].strip()
        title = self.TITLE_ALIASES.get(raw, raw)
        return title if title in self.TITLE_CODES else "Rare"

    def age_group(self) -> int:
        age = self.age if self.age is not None else self.AGE_MEDIAN
        return self.to_age_group(age)

    @staticmethod
    def to_age_group(age: float) -> int:
        # 16살 단위 5구간: 0~16 / ~32 / ~48 / ~64 / 64 초과
        for group, upper in enumerate((16, 32, 48, 64)):
            if age <= upper:
                return group
        return 4

    def fare_band(self) -> int:
        # train.csv 운임 사분위수 기준 4구간
        fare = self.fare if self.fare is not None else self.FARE_MEDIAN
        if fare <= 7.91:
            return 0
        if fare <= 14.454:
            return 1
        if fare <= 31.0:
            return 2
        return 3

    def to_features(self) -> dict[str, int]:
        """TitanicService.FEATURE_COLUMNS 와 같은 키로 숫자 피처를 돌려줍니다."""
        return {
            "Pclass": self.pclass,
            "Gender": self.GENDER_CODES[self.gender],
            "Title": self.TITLE_CODES[self.title()],
            "AgeGroup": self.age_group(),
            "FareBand": self.fare_band(),
            "Embarked": self.EMBARKED_CODES[self.embarked or "S"],
        }
