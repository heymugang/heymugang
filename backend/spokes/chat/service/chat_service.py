import re

from ..model.chat_model import ChatAnswer

CAPITALS = {
    "한국": "서울",
    "대한민국": "서울",
    "미국": "워싱턴 D.C.",
    "일본": "도쿄",
    "중국": "베이징",
}

PLANETS = {
    "수성": "1번째",
    "금성": "2번째",
    "지구": "3번째",
    "화성": "4번째",
    "목성": "5번째",
    "토성": "6번째",
    "천왕성": "7번째",
    "해왕성": "8번째",
}

CURRENCIES = {
    "한국": "원",
    "미국": "달러",
    "일본": "엔",
    "중국": "위안",
    "영국": "파운드",
}

# 수도와 화폐 질문에 공통으로 쓰는 질문 끝맺음
QUESTION_END = (
    r"(?:\s*[는은가])?\s*"
    r"(?:어딘가|어디(?:야|예요|인가|인가요|입니까|인지\s*알려\s*줘)?|"
    r"뭔가|뭐(?:야|예요|죠|인가요)?|무엇(?:인가|인가요|입니까)?|알려\s*줘)?"
    r"\s*[?!.]*"
)

CAPITAL_QUESTION = re.compile(
    r"(대한민국|한국|미국|일본|중국)(?:\s*의)?\s*수도" + QUESTION_END
)

PLANET_QUESTION = re.compile(
    r"(수성|금성|지구|화성|목성|토성|천왕성|해왕성)(?:\s*[는은])?\s*"
    r"(?:몇\s*번째(?:\s*행성)?(?:\s*(?:야|예요|인가|인가요|입니까))?|"
    r"어디(?:야|예요|인가요|입니까|인지\s*알려\s*줘)?|"
    r"뭐(?:야|예요|죠)?|알려\s*줘)?\s*[?!.]*"
)

CURRENCY_QUESTION = re.compile(
    r"(대한민국|한국|미국|일본|중국|영국)(?:\s*의)?\s*(?:화폐\s*단위|화폐|통화)"
    + QUESTION_END
)


class ChatService:
    """Use case: 정해진 질문 유형(수도·행성 순서·화폐)에 답합니다(backend/main.py 의 /chat 로직을 그대로 옮김)."""

    def __init__(self):
        pass

    def answer(self, question: str) -> ChatAnswer:
        # 연속 공백을 한 칸으로 줄여 정규식이 공백을 여러 방식으로 나눠 맞춰 보느라 느려지지 않게 합니다.
        question = " ".join(question.split())

        match = CAPITAL_QUESTION.fullmatch(question)
        if match:
            country = match.group(1)
            return ChatAnswer(answer=f"{CAPITALS[country]}입니다.")

        match = PLANET_QUESTION.fullmatch(question)
        if match:
            planet = match.group(1)
            return ChatAnswer(answer=f"태양에서 {PLANETS[planet]} 행성입니다.")

        match = CURRENCY_QUESTION.fullmatch(question)
        if match:
            country = match.group(1)
            if country == "대한민국":
                country = "한국"
            return ChatAnswer(answer=f"{CURRENCIES[country]}입니다.")

        return ChatAnswer(answer="해당 정보가 없습니다.")
