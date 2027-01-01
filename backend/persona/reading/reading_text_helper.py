"""풀이 문장 조립 도구: 한국어 조사 고르기, 오행 이름, 같은 사주에 늘 같은 문구를 고르는 선택기."""

import zlib
from collections.abc import Sequence

from ..engine.element_table import ELEMENT_HANJA, ELEMENT_NAMES

HANGUL_START = 0xAC00
HANGUL_END = 0xD7A3
RIEUL_FINAL = 8  # 받침 ㄹ

# (받침 있을 때, 받침 없을 때)
PARTICLES = {
    "을/를": ("을", "를"),
    "이/가": ("이", "가"),
    "은/는": ("은", "는"),
    "과/와": ("과", "와"),
    "이에요/예요": ("이에요", "예요"),
    "으로/로": ("으로", "로"),
}


class ReadingTextHelper:

    def __init__(self):
        pass

    @staticmethod
    def final_consonant(word: str) -> int | None:
        """마지막 한글 글자의 받침 번호(없으면 0). 마지막 글자가 한글이 아니면 None."""
        for char in reversed(word):
            code = ord(char)
            if HANGUL_START <= code <= HANGUL_END:
                return (code - HANGUL_START) % 28
            if char.isalnum():
                return None
        return None

    @classmethod
    def particle(cls, word: str, pair: str, sound: str | None = None) -> str:
        """word 뒤에 알맞은 조사를 붙입니다. sound 를 주면 그 낱말의 소리로 받침을 판단합니다(예: '목(木)' → '목')."""
        with_final, without_final = PARTICLES[pair]
        final = cls.final_consonant(sound or word)
        if pair == "으로/로":
            use_final = bool(final) and final != RIEUL_FINAL
        else:
            use_final = bool(final)
        return word + (with_final if use_final else without_final)

    @staticmethod
    def element_label(element: str) -> str:
        return f"{ELEMENT_NAMES[element]}({ELEMENT_HANJA[element]})"

    @classmethod
    def element_list(cls, elements: Sequence[str], pair: str | None = None) -> str:
        """['wood', 'fire'] → '목(木)·화(火)', pair 를 주면 마지막 오행 소리에 맞춰 조사를 붙입니다."""
        text = "·".join(cls.element_label(e) for e in elements)
        if pair and elements:
            return cls.particle(text, pair, sound=ELEMENT_NAMES[elements[-1]])
        return text

    @staticmethod
    def pick(options: Sequence[str], seed: str, key: str) -> str:
        """같은 사주·같은 자리에는 늘 같은 문구를, 다른 사주에는 다른 문구를 고릅니다(무작위 아님)."""
        if len(options) == 1:
            return options[0]
        return options[zlib.crc32(f"{seed}:{key}".encode("utf-8")) % len(options)]

    @staticmethod
    def join_korean(items: Sequence[str]) -> str:
        """['30대', '50대'] → '30대·50대'"""
        return "·".join(items)
