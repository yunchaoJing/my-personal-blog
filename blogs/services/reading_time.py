import math
import re


HAN_CHARACTERS = re.compile(
    r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U000323af]"
)
WORDS = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")


def estimate_reading_time(prose, code="", formula_count=0):
    """Estimate minutes from rendered prose, code tokens and formulas."""
    han_count = len(HAN_CHARACTERS.findall(prose))
    word_count = len(WORDS.findall(HAN_CHARACTERS.sub(" ", prose)))
    code_count = len(WORDS.findall(code))
    minutes = han_count / 400 + word_count / 230 + code_count / 100 + formula_count / 30
    return max(1, math.ceil(minutes))
