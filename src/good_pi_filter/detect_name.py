"""라벨 및 호칭 단서 기반 이름 탐지 모듈."""

import re

from good_pi_filter.models import PiiCategory, PiiMatch

KOREAN_SURNAMES = frozenset(
    "김이박최정강조윤장임한오서신권황안송전홍유고문양손배백허남심노하곽성차주우"
    "구나민진지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편구용"
)
COMPOUND_SURNAMES = frozenset({"남궁", "황보", "제갈", "선우", "독고", "사공", "서문", "동방"})
LABEL_STOPWORDS = frozenset({"미정", "없음", "익명", "해당없음", "공란", "미기재", "비공개", "테스트"})
HONORIFIC_STOPWORDS = frozenset({
    "선생", "부모", "사장", "하나", "부처", "손", "고객", "회원", "사용자", "담당자", "작성자",
    "발표자", "대표자", "관리자", "교수", "박사", "원장", "팀장", "대리", "과장", "차장", "부장",
    "주임", "이사", "대표", "기사", "작가", "기자", "변호사", "강사", "선배", "후배", "조교",
    "신부", "성도", "장모", "이모", "고모", "삼촌", "조카", "대학", "대학원", "학부", "고등",
    "중등", "초등", "신입", "신규", "기존", "경력", "개발", "인턴", "마케팅", "기획", "영업",
    "인사", "재무", "회계", "운영", "연구", "전공", "지도", "담당", "수석", "선임", "책임",
    "전임", "초빙", "객원", "겸임", "명예", "한국", "외국", "본인", "타인", "아저", "아가",
    "수박", "해바라기",
})

_POST_PARTICLE = r"(?=(?:께서는|께서|에게|한테|이랑|으로|께|은|는|이|가|을|를|의|과|와|도|만|랑|로)?(?![가-힣]))"
LABEL_RE = re.compile(
    r"(?<![가-힣])(?:이름|성명|성함|작성자|담당자|발표자|대표자|수신인|발신인|신청자|참석자)"
    r"(?:[ \t]*[:：][ \t]*|[ \t]+-[ \t]+)"
    r"([가-힣]{2,6}(?![ \t]*[:：])(?:[ \t]*,[ \t]*[가-힣]{2,6}(?![ \t]*[:：]))*)(?![가-힣])"
)
TOKEN_RE = re.compile(r"[가-힣]{2,6}")
HONORIFIC_SPACED_RE = re.compile(rf"(?<![가-힣])([가-힣]{{2,6}})[ \t]+(?:님|씨){_POST_PARTICLE}")
HONORIFIC_TITLE_RE = re.compile(
    rf"(?<![가-힣])([가-힣]{{2,4}})[ \t]*"
    r"(?:교수님|연구원님|팀장님|대리님|과장님|학우님|박사님|"
    rf"연구원|교수|학우|학생|팀장|대리|과장|사원|씨|님){_POST_PARTICLE}"
)


def _is_korean_name(cand: str) -> bool:
    if cand in HONORIFIC_STOPWORDS or cand.endswith(("교수", "팀장", "대리", "과장", "차장", "부장", "사원", "선생")):
        return False
    if len(cand) in (3, 4) and cand[:2] in COMPOUND_SURNAMES:
        return True
    return len(cand) in (2, 3) and cand[0] in KOREAN_SURNAMES


def _detect_label_names(text: str) -> list[PiiMatch]:
    results: list[PiiMatch] = []
    for m in LABEL_RE.finditer(text):
        base = m.start(1)
        for sub in TOKEN_RE.finditer(m.group(1)):
            start, end, val = base + sub.start(), base + sub.end(), sub.group(0)
            if len(val) >= 5 and val.endswith("입니다"):
                end, val = end - 3, val[:-3]
            if len(val) >= 3 and val[-1] in ("님", "씨") and _is_korean_name(val[:-1]):
                end, val = end - 1, val[:-1]
            if val not in LABEL_STOPWORDS and val not in HONORIFIC_STOPWORDS:
                results.append(PiiMatch(start, end, PiiCategory.NAME, val))
    return results


def _detect_honorific_names(text: str) -> list[PiiMatch]:
    results: list[PiiMatch] = []
    for m in HONORIFIC_SPACED_RE.finditer(text):
        cand = m.group(1)
        if cand not in HONORIFIC_STOPWORDS and cand not in LABEL_STOPWORDS:
            results.append(PiiMatch(m.start(1), m.end(1), PiiCategory.NAME, cand))
    for m in HONORIFIC_TITLE_RE.finditer(text):
        cand = m.group(1)
        if _is_korean_name(cand):
            results.append(PiiMatch(m.start(1), m.end(1), PiiCategory.NAME, cand))
    return results


def detect_names(text: str) -> list[PiiMatch]:
    """라벨 및 호칭 단서를 바탕으로 텍스트에서 이름을 탐지한다.

    Args:
        text (str): 탐지할 문서 텍스트.

    Returns:
        list[PiiMatch]: 시작 위치 순으로 정렬·중복 제거된 이름 탐지 목록 (category=``NAME``).

    Raises:
        TypeError: ``text``가 문자열이 아닌 경우.

    Examples:
        >>> detect_names("작성자: 홍길동, 문의: 아미에르 님")
        [PiiMatch(start=5, end=8, category='NAME'), PiiMatch(start=14, end=18, category='NAME')]
    """
    if not isinstance(text, str):
        raise TypeError("text must be a str")
    candidates = _detect_label_names(text) + _detect_honorific_names(text)
    candidates.sort(key=lambda m: (m.start, -(m.end - m.start)))
    resolved: list[PiiMatch] = []
    for match in candidates:
        if not resolved or match.start >= resolved[-1].end:
            resolved.append(match)
    return resolved
