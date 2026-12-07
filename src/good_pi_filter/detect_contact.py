"""이메일·전화번호 탐지 모듈."""

import re

from good_pi_filter.models import PiiCategory, PiiMatch

# 이메일: (아이디)@(도메인).(최상위 도메인 2글자 이상)
# 예: user.name+tag@example.co.kr
EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

# 전화번호: 휴대전화(010 등) / 서울(02) / 지역번호(031~064)
#   - 예: 010-1234-5678 / 01012345678 / 010 1234 5678 / 02-123-4567
#   - 앞뒤에 숫자가 붙어 있으면 탐지하지 않음 (날짜·긴 숫자열 오탐 방지)
PHONE_PATTERN = re.compile(
    r"(?<![\d-])"                         
    r"(01[016789]|02|0[3-6][1-5]|070)"    
    r"[- ]?\d{3,4}[- ]?\d{4}"
    r"(?![\d-])"                           
)

def detect_emails(text: str) -> list[PiiMatch]:
    """텍스트에서 이메일 주소를 찾는다.

    Args:
        text (str): 탐지할 문서 텍스트.

    Returns:
        list[PiiMatch]: 탐지된 이메일 목록 (category=``EMAIL``).

    Raises:
        TypeError: ``text``가 문자열이 아닌 경우.

    Examples:
        >>> detect_emails("연락처: test@example.com")
        [PiiMatch(start=5, end=21, category='EMAIL')]
    """
    if not isinstance(text, str):
        raise TypeError("텍스트가 문자가 아님")

    results = []
    for p in EMAIL_PATTERN.finditer(text):
        match = PiiMatch(p.start(), p.end(), PiiCategory.EMAIL, p.group())
        results.append(match)
    
    return results


def detect_phones(text: str) -> list[PiiMatch]:
    """텍스트에서 전화번호를 찾는다.

    Args:
        text (str): 탐지할 문서 텍스트.

    Returns:
        list[PiiMatch]: 탐지된 전화번호 목록 (category=``PHONE``).

    Raises:
        TypeError: ``text``가 문자열이 아닌 경우.

    Examples:
        >>> detect_phones("전화: 010-1234-5678")
        [PiiMatch(start=4, end=17, category='PHONE')]
    """
    if not isinstance(text, str):
        raise TypeError("텍스트가 문자가 아님")

    results = []
    for p in PHONE_PATTERN.finditer(text):
        match = PiiMatch(p.start(), p.end(), PiiCategory.PHONE, p.group())
        results.append(match)

    return results


def detect_contacts(text: str) -> list[PiiMatch]:
    """이메일과 전화번호를 모두 찾아 위치 순으로 반환한다.

    Args:
        text (str): 탐지할 문서 텍스트.

    Returns:
        list[PiiMatch]: ``start`` 기준으로 정렬된 탐지 결과.

    Raises:
        TypeError: ``text``가 문자열이 아닌 경우.

    Examples:
        >>> detect_contacts("a@b.com / 010-1234-5678")
        [PiiMatch(start=0, end=7, category='EMAIL'), PiiMatch(start=10, end=23, category='PHONE')]
    """
    if not isinstance(text, str):
        raise TypeError("텍스트가 문자가 아님")
        
    res_email = detect_emails(text)
    res_phone = detect_phones(text)

    result = res_email + res_phone

    result.sort(key = lambda x: x.start)

    return result
