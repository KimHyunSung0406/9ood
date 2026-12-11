import pytest

from good_pi_filter.masker import mask
from good_pi_filter.models import FilterConfig, PiiMatch

TEXT = "홍길동 010-1234-5678 gildong@domain.com 900101-1234567 홍길동"
ITEMS = [("NAME", "홍길동"), ("PHONE", "010-1234-5678"),
         ("EMAIL", "gildong@domain.com"), ("RRN", "900101-1234567"),
         ("NAME", "홍길동")]


def make(text, start, end, category="NAME"):
    return PiiMatch(start, end, category, text[start:end])


def find_all():
    matches, pos = [], 0
    for category, value in ITEMS:
        start = TEXT.index(value, pos)
        pos = start + len(value)
        matches.append(make(TEXT, start, pos, category))
    return matches


@pytest.mark.parametrize("mode, expected", [
    ("tag", "[이름] [전화번호] [이메일] [주민등록번호] [이름]"),
    ("asterisk", "홍*동 010-****-5678 gi*****@domain.com 900101-******* 홍*동"),
    ("pseudonym", "[이름_A] [전화번호_A] [이메일_A] [주민등록번호_A] [이름_A]"),
    ("delete", "    "),
])
def test_modes(mode, expected):
    matches = find_all()[::-1]  # 입력 순서와 무관해야 함
    assert mask(TEXT, matches, FilterConfig(mode=mode)) == expected
    custom = FilterConfig(replacements={"NAME": "<이름>"})
    assert mask(TEXT, matches, custom).startswith("<이름> ")


def test_pseudonym_order_and_overlap():
    text = "김철수, 이영희, 김철수"
    matches = [make(text, s, s + 3) for s in (10, 0, 5)]
    matches.append(make(text, 1, 3))
    result = mask(text, matches, FilterConfig(mode="pseudonym"))
    assert result == "[이름_A], [이름_B], [이름_A]"


@pytest.mark.parametrize("category, value", [("PHONE", "123-4567"), ("ACCOUNT", "1234"),
                                             ("RRN", "900101")])
def test_short_values(category, value):
    match = make(value, 0, len(value), category)
    result = mask(value, [match], FilterConfig(mode="asterisk"))
    assert not any(c.isdigit() for c in result)


def test_partial_overlap():
    text = "010-1234-5678 홍길동"
    matches = [make(text, 0, 13, "PHONE"), make(text, 9, len(text))]
    result = mask(text, matches, FilterConfig(mode="asterisk"))
    assert "홍길동" not in result and "1234" not in result


@pytest.mark.parametrize("match", [PiiMatch(0, 9, "NAME", "abc"), PiiMatch(0, 1, "NAME", "z")])
def test_invalid(match):
    with pytest.raises(ValueError):
        mask("abc", [match], FilterConfig())
