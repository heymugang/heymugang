"""만수도령의 편지 문구(헤이무강 자체 작성, 만수도령 말투). 규칙: docs/saju-reading-rules.md 9장

- 이름은 서버로 오지 않으므로 편지에 쓰지 않습니다. 화면이 '○○님께,'를 붙입니다.
- 일간 첫 줄은 personality_content.DAY_MASTER_PROFILES 의 letter, 힘은 STRENGTH_TEXT 의 letter,
  올해 한 줄은 luck_content.TEN_GOD_LUCK 의 letter 를 씁니다.
"""

LETTER_OPENING = [
    "그대의 사주를 가만히 펼쳐 보았네.",
    "그대가 건넨 여덟 글자를 한 자 한 자 읽어 보았다네.",
    "오늘 밤 달빛 아래서 그대의 사주를 살펴보았네.",
]

LETTER_YEAR = "올해 {year}년은 {pillar}의 해라네. {line}"

LETTER_USEFUL = "그대에게 힘이 되는 건 {elements} 기운이라네. {activity} 곁에 두면 흐름이 한결 부드러워질 걸세."

LETTER_BAND = {
    "good": "지금 지나는 {decade}대는 도움 기운이 넉넉한 시기이니, 미뤄 둔 일을 꺼내 보아도 좋겠네.",
    "caution": "지금 지나는 {decade}대는 조심할 기운이 조금 더 많으니, 서두르지 말고 발밑을 살피며 걷게.",
    "even": "지금 지나는 {decade}대는 크게 기울지 않는 시기이니, 꾸준함이 그대의 가장 큰 벗이 될 걸세.",
}

LETTER_CLOSING = [
    "운은 정해진 길이 아니라 그대가 걸으며 만드는 길이라네. 늘 그대 편에서 지켜보겠네.",
    "좋은 날엔 마음껏 웃고, 흐린 날엔 잠시 쉬어 가게. 만수도령이 곁에서 응원하겠네.",
    "어떤 계절이 와도 그대는 그대답게 피어날 걸세. 또 놀러 오시개.",
]
