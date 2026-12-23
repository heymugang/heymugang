from collections.abc import Mapping
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, Field

# 통합본(2026-12-21): 기존 spokes/titanic/domain/model/titanic_model.py(API 에서 사용) 를 기준으로,
# 중복 폴더 backend/titanic/model/titanic_model.py 에만 있던 코드(pandas 결측 판별, 대체 인코딩)를 손실 없이 더했습니다.
# 원본 두 파일 백업: C:/Users/hi/Documents/heymugang_backup/20261221_titanic_model/
# API 가 쓰는 피처 인코딩(to_features, GENDER_CODES, to_age_group)은 기존과 같습니다.


def is_missing(value: Any) -> bool:
    """CSV 빈 문자열·공백, None, pandas 결측값(NaN·NaT·NA)을 결측으로 봅니다(backend/titanic 버전의 _is_missing).

    도메인 계층이 pandas 에 의존하지 않도록(ml-common 1.1) pd.isna 대신 표준 동작으로 판별합니다.
    NaN·NaT 는 자기 자신과 같지 않고, pd.NA 는 비교 결과를 bool 로 바꿀 수 없습니다.
    """
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    try:
        return bool(value != value)
    except TypeError:
        return True





# GET /titanic/learning 응답 스키마: frontend/components/titanic-content.tsx 의 TitanicLearning 타입과 키가 같아야 합니다.
class StrategyAccuracy(BaseModel):
    name: str
    accuracy: float  # 층화 5-fold 교차검증 평균 정확도(0~1). 모델 선택용 점수입니다.





# POST /titanic/predict 요청·응답 스키마: frontend/components/titanic-content.tsx 의 같은 이름 타입과 키가 같아야 합니다.
# 필드명은 Passenger 와 같습니다(gender, age, pclass, survived).
class TitanicPredictRequest(BaseModel):
    gender: Literal["male", "female"]
    age: float = Field(ge=0, le=100)
    pclass: Literal[1, 2, 3]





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
    def from_row(cls, row: Mapping[str, Any]) -> "TitanicModel":
        """CSV 한 행(원본 컬럼명)을 snake_case 필드로 옮깁니다. 빈 문자열·공백·NaN 은 None 으로 둡니다.

        csv.DictReader 의 dict 와 pandas 행(Series 등 Mapping)을 모두 받습니다. Survived 가 없는 test 행도 받습니다.
        """
        def optional(key: str) -> Any:
            value = row.get(key)
            return None if is_missing(value) else value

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
        """TitanicService.FEATURE_COLUMNS 와 같은 키로 숫자 피처를 돌려줍니다(API 학습·예측에 사용)."""
        return {
            "Pclass": self.pclass,
            "Gender": self.GENDER_CODES[self.gender],
            "Title": self.TITLE_CODES[self.title()],
            "AgeGroup": self.age_group(),
            "FareBand": self.fare_band(),
            "Embarked": self.EMBARKED_CODES[self.embarked or "S"],
        }

    # ---------- 대체 인코딩(backend/titanic 버전에서 옮김, 현재 API 학습·예측에는 쓰지 않음) ----------
    # 결측을 중앙값으로 채우지 않고 별도 코드로 두며, 호칭을 더 세분합니다. 학습에 쓰려면 to_features 대신 to_encoded_features 를 씁니다.

    ENCODED_GENDER_CODES: ClassVar[dict[str, int]] = {"male": 1, "female": 2}
    ENCODED_EMBARKED_CODES: ClassVar[dict[str, int]] = {"S": 1, "C": 2, "Q": 3}
    ENCODED_TITLE_CODES: ClassVar[dict[str, int]] = {
        "Mr": 1,
        "Miss": 2, "Mlle": 2, "Ms": 2,
        "Mrs": 3, "Mme": 3,
        "Master": 4,
        "Rev": 5,
        "Dr": 6, "Col": 6, "Major": 6, "Capt": 6,
        "Sir": 7, "Lady": 7, "the Countess": 7, "Countess": 7,
        "Don": 7, "Dona": 7, "Jonkheer": 7,
    }

    def encode_gender(self) -> int:
        """명목형: male 1, female 2."""
        return self.ENCODED_GENDER_CODES[self.gender]

    def encode_embarked(self) -> int:
        """명목형: 결측은 S(1)로 둡니다."""
        if is_missing(self.embarked):
            return 1
        return self.ENCODED_EMBARKED_CODES[self.embarked]

    def encode_title(self) -> int:
        """명목형: 쉼표와 마침표 사이의 호칭을 세분해 코드로 바꿉니다. 알 수 없으면 0."""
        if is_missing(self.name) or "," not in self.name:
            return 0
        _, remainder = self.name.split(",", 1)
        title, separator, _ = remainder.partition(".")
        return self.ENCODED_TITLE_CODES.get(title.strip(), 0) if separator else 0

    def encode_age(self) -> int:
        """순서형 나이 구간(0~12 / ~18 / ~39 / ~59 / 60 이상). 나이를 모르면 0."""
        if is_missing(self.age):
            return 0
        age = float(self.age)
        if age < 13:
            return 1
        if age < 19:
            return 2
        if age < 40:
            return 3
        if age < 60:
            return 4
        return 5

    def encode_fare(self) -> int:
        """순서형 운임 구간: 높음 1, 중간 2, 낮음 3(결측 포함)."""
        if is_missing(self.fare):
            return 3
        fare = float(self.fare)
        if fare > 26.0:
            return 1
        if fare > 8.6625:
            return 2
        return 3

    def to_encoded_features(self) -> dict[str, int]:
        """대체 인코딩으로 to_features 와 같은 6개 키의 피처를 돌려줍니다."""
        return {
            "Pclass": self.pclass,
            "Gender": self.encode_gender(),
            "Title": self.encode_title(),
            "AgeGroup": self.encode_age(),
            "FareBand": self.encode_fare(),
            "Embarked": self.encode_embarked(),
        }
