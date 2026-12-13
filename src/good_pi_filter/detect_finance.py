"""금융 관련 개인정보(주민등록번호, 계좌번호) 탐지 모듈."""

from __future__ import annotations

import re

from good_pi_filter.models import PiiCategory, PiiMatch

# 주민등록번호·외국인등록번호: 생년월일 6자리(월 01~12, 일 01~31) - 뒷자리 첫 숫자 [1-8] + 6자리
# (1~4 내국인, 5~8 외국인. 9·0은 1800년대 출생용이라 오탐 방지를 위해 제외한다.)
_RRN_PATTERN = re.compile(
    r"(?<![\d-])"
    r"\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])"
    r"-[1-8]\d{6}"
    r"(?![\d-])"
)

# 계좌번호 문맥 키워드. '우리', '하나' 같은 일반 단어와 혼동되지 않도록
# 시중은행은 "은행"까지 붙은 경우만 키워드로 인정한다.
_COMMERCIAL_BANKS = (
    "국민", "신한", "우리", "하나", "기업", "산업", "SC제일", "씨티",
    "부산", "대구", "광주", "전북", "경남", "제주",
)
_OTHER_BANKS = (
    "농협", "우체국", "새마을금고", "신협", "수협",
    "카카오뱅크", "케이뱅크", "토스뱅크", "IBK",
)
_CONTEXT_KEYWORDS = ("계좌번호", "계좌", "입금", "송금", "예금주")
_KEYWORD_REGEX = "|".join(
    [f"(?:{'|'.join(_COMMERCIAL_BANKS)})은행"]
    + [re.escape(k) for k in (*_OTHER_BANKS, *_CONTEXT_KEYWORDS)]
)

# 키워드 뒤 15자 이내(숫자·개행·마침표·쉼표·세미콜론 제외)에 나오는 계좌 숫자열.
#  - 하이픈형: 2~6자리 + (-2~8자리) 1~3회
#  - 연속형: 10~14자리
# 날짜·전화번호 등은 _is_account_digits()의 자릿수 검증으로 제외한다.
_ACCOUNT_PATTERN = re.compile(
    rf"(?:{_KEYWORD_REGEX})[^\d\n.,;]{{0,15}}"
    r"(?P<num>\d{2,6}(?:-\d{2,8}){1,3}|\d{10,14})"
    r"(?!\d)"
)


def _to_match(text: str, start: int, end: int, category: PiiCategory) -> PiiMatch:
    return PiiMatch(
        start=start, end=end, category=category.value, value=text[start:end]
    )


def _detect_rrn(text: str) -> list[PiiMatch]:
    return [
        _to_match(text, m.start(), m.end(), PiiCategory.RRN)
        for m in _RRN_PATTERN.finditer(text)
    ]


def _is_account_digits(number: str) -> bool:
    """하이픈 제거 후 10~16자리이고 휴대전화(01X, 10~11자리)가 아니면 True."""
    digits = number.replace("-", "")
    if re.match(r"01[016789]", digits) and len(digits) <= 11:
        return False
    return 10 <= len(digits) <= 16


def _detect_account(text: str) -> list[PiiMatch]:
    # 위치는 키워드가 아니라 숫자열(num 그룹)만 가리킨다.
    return [
        _to_match(text, m.start("num"), m.end("num"), PiiCategory.ACCOUNT)
        for m in _ACCOUNT_PATTERN.finditer(text)
        if _is_account_digits(m.group("num"))
    ]


def detect_finance(text: str) -> list[PiiMatch]:
    """주민등록번호(외국인등록번호 포함)와 계좌번호를 탐지해 위치와 함께 반환한다.

    주민등록번호는 ``YYMMDD-NXXXXXX``(N은 1~8, 월·일 범위 검증, 체크섬 미검증)
    형식만 탐지하며, 5~8로 시작하는 외국인등록번호도 같은 ``RRN``으로 분류한다.
    계좌번호는 은행명·``계좌`` 등 문맥 키워드 바로 뒤에 오는
    숫자열(하이픈 제외 10~16자리, 휴대전화 번호 제외)만 탐지하므로
    일반 숫자, 날짜, 전화번호는 걸러진다. 두 유형의 위치가
    겹치면 주민등록번호를 우선한다.

    Args:
        text (str): 검사할 문서 텍스트.

    Returns:
        list[PiiMatch]: 시작 인덱스 순으로 정렬된 탐지 결과. 유형은 ``RRN``
        또는 ``ACCOUNT``이며, 계좌번호의 위치는 키워드를 제외한 숫자열만
        가리킨다. 탐지된 것이 없으면 빈 리스트.

    Raises:
        TypeError: ``text``가 ``str``이 아닌 경우.

    Examples:
        >>> found = detect_finance("국민은행 계좌번호: 123456-01-234567")
        >>> [(m.category, m.value) for m in found]
        [('ACCOUNT', '123456-01-234567')]
        >>> [m.category for m in detect_finance("주민번호 900101-1234567")]
        ['RRN']
        >>> [m.value for m in detect_finance("외국인등록번호 900101-5234567")]
        ['900101-5234567']
        >>> detect_finance("전화 010-1234-5678")
        []
    """
    if not isinstance(text, str):
        raise TypeError(f"text는 str이어야 합니다: {type(text).__name__}")
    rrns = _detect_rrn(text)
    accounts = [
        a for a in _detect_account(text)
        if not any(a.start < r.end and r.start < a.end for r in rrns)
    ]
    return sorted([*rrns, *accounts], key=lambda m: m.start)
