"""라벨 및 호칭 단서 기반 이름 탐지 모듈."""

import re

from good_pi_filter.models import PiiCategory, PiiMatch

MIN_NAME_LEN, MAX_LABEL_NAME_LEN, MAX_LABEL_TOKEN_LEN = 2, 6, 9
MIN_KOR_NAME_LEN, MAX_KOR_NAME_LEN = 3, 4
HSPACE = r"[ \t\u00a0\u3000]"

KOREAN_SURNAMES = frozenset(
    "김이박최정강조윤장임한오서신권황안송전홍유고문양손배백허남심노하곽성차주우"
    "구나민진지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편용"
)
COMPOUND_SURNAMES = frozenset({"남궁", "황보", "제갈", "선우", "독고", "사공", "서문", "동방"})
ORG_ROLE_SUFFIXES = ("팀", "부", "과", "실", "센터", "장", "관")
SPACED_NIM_BAD_SUFFIXES = (*ORG_ROLE_SUFFIXES, "자", "원", "생", "객", "모", "진")
TITLE_ENDINGS = ("교수", "팀장", "대리", "과장", "차장", "부장", "주임", "이사", "사원", "선생")

LABEL_STOPWORDS = frozenset({"미정", "없음", "익명", "해당없음", "공란", "미기재", "비공개", "테스트", "모두", "전원"})
HONORIFIC_STOPWORDS = frozenset({
    "선생", "부모", "학부모", "사장", "하나", "부처", "고객", "회원", "사용자", "담당자", "작성자",
    "발표자", "대표자", "관리자", "지원자", "신청자", "관계자", "참가자", "참석자", "소비자",
    "구독자", "구매자", "기획자", "설계자", "진행자", "후보자", "보호자", "대상자", "합격자",
    "당첨자", "운영진", "임직원", "교직원", "연구원", "상담원", "공무원", "변호사", "강사", "선배",
    "후배", "조교", "신부", "성도", "이모", "고모", "삼촌", "조카", "대학원", "신입생", "해바라기",
})

_HONORIFIC_WORDS = (
    r"교수님|연구원님|팀장님|대리님|과장님|차장님|부장님|이사님|주임님|사원님|학우님|학생님|박사님|"
    r"연구원|교수|박사|학우|학생|팀장|대리|과장|차장|부장|이사|주임|사원|씨|님"
)
_POST_PARTICLE = (
    r"(?=(?:입니다|이다|에게는|한테는|에게서|한테서|에서는|에서|께서는|께서도|께서|"
    r"에게|한테|이랑|으로|께도|께|은|는|이|가|을|를|의|과|와|도|만|랑|로)?(?![가-힣]))"
)
_LINE_HANGUL_PREFIX_RE = re.compile(rf"[가-힣]+{HSPACE}+$")
_COMMA_PROSE_RE = re.compile(rf"{HSPACE}+(?!{_HONORIFIC_WORDS}{_POST_PARTICLE})[가-힣]")
_LABEL_SUFFIX_RE = re.compile(
    r"(?:입니다|이다|께서는|께서|에게는|에게|한테|(?:님|씨)(?:께서는|께서|에게|의|이|가|은|는|께|과|와|도|만)?)$"
)

LABEL_RE = re.compile(
    rf"(?<![가-힣])(?:이름|성명|성함|작성자|담당자|발표자|대표자|수신인|발신인|신청자|참석자)"
    rf"(?:{HSPACE}*[:：]{HSPACE}*|{HSPACE}+-{HSPACE}+)"
    rf"([가-힣]{{{MIN_NAME_LEN},{MAX_LABEL_TOKEN_LEN}}}(?!{HSPACE}*[:：])"
    rf"(?:{HSPACE}*,{HSPACE}*[가-힣]{{{MIN_NAME_LEN},{MAX_LABEL_TOKEN_LEN}}}(?!{HSPACE}*[:：]))*)(?![가-힣])"
)
TOKEN_RE = re.compile(rf"[가-힣]{{{MIN_NAME_LEN},{MAX_LABEL_TOKEN_LEN}}}")
HONORIFIC_SPACED_RE = re.compile(
    rf"(?<![가-힣])([가-힣]{{{MIN_NAME_LEN},{MAX_LABEL_NAME_LEN}}}){HSPACE}+님{_POST_PARTICLE}"
)
HONORIFIC_TITLE_RE = re.compile(
    rf"(?<![가-힣])([가-힣]{{{MIN_KOR_NAME_LEN},{MAX_KOR_NAME_LEN}}}){HSPACE}*(?:{_HONORIFIC_WORDS}){_POST_PARTICLE}"
)


def _is_korean_name(cand: str) -> bool:
    if cand in HONORIFIC_STOPWORDS or cand.endswith((*ORG_ROLE_SUFFIXES, *TITLE_ENDINGS)):
        return False
    if len(cand) in (MIN_KOR_NAME_LEN, MAX_KOR_NAME_LEN) and cand[:2] in COMPOUND_SURNAMES:
        return True
    return len(cand) == MIN_KOR_NAME_LEN and cand[0] in KOREAN_SURNAMES


def _clean_label_token(end: int, val: str) -> tuple[int, str]:
    stripped = _LABEL_SUFFIX_RE.sub("", val)
    if len(stripped) >= MIN_NAME_LEN and stripped != val:
        return end - (len(val) - len(stripped)), stripped
    if val[-1] in "은는이가을를의과와도만께" and _is_korean_name(val[:-1]):
        return end - 1, val[:-1]
    return end, val


def _detect_label_names(text: str) -> list[PiiMatch]:
    results: list[PiiMatch] = []
    for m in LABEL_RE.finditer(text):
        if _LINE_HANGUL_PREFIX_RE.search(text[: m.start()]):
            continue
        base = m.start(1)
        for idx, sub in enumerate(TOKEN_RE.finditer(m.group(1))):
            raw_start, raw_end = base + sub.start(), base + sub.end()
            if idx > 0 and _COMMA_PROSE_RE.match(text[raw_end:]):
                break
            end, val = _clean_label_token(raw_end, sub.group(0))
            if (
                MIN_NAME_LEN <= len(val) <= MAX_LABEL_NAME_LEN
                and val not in LABEL_STOPWORDS | HONORIFIC_STOPWORDS
                and not val.endswith(ORG_ROLE_SUFFIXES)
            ):
                results.append(PiiMatch(raw_start, end, PiiCategory.NAME, val))
    return results


def _detect_honorific_names(text: str) -> list[PiiMatch]:
    results: list[PiiMatch] = []
    for m in HONORIFIC_SPACED_RE.finditer(text):
        cand = m.group(1)
        if cand not in HONORIFIC_STOPWORDS | LABEL_STOPWORDS and not cand.endswith(SPACED_NIM_BAD_SUFFIXES):
            results.append(PiiMatch(m.start(1), m.end(1), PiiCategory.NAME, cand))
    for m in HONORIFIC_TITLE_RE.finditer(text):
        if _is_korean_name(m.group(1)):
            results.append(PiiMatch(m.start(1), m.end(1), PiiCategory.NAME, m.group(1)))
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
