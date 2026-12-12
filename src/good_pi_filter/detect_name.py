"""라벨 및 호칭 단서 기반 이름 탐지 모듈."""

import re

from good_pi_filter.models import FilterConfig, PiiCategory, PiiMatch

MIN_NAME_LEN, MAX_LABEL_NAME_LEN, MAX_LABEL_TOKEN_LEN = 2, 6, 9
MIN_KOR_NAME_LEN, MAX_KOR_NAME_LEN = 3, 4
HSPACE = r"[ \t\u00a0\u3000]"

_SURNAME_CHARS = (
    "김이박최정강조윤장임한오서신권황안송전홍유고문양손배백허남심노하곽성차주우"
    "구나민진지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편용"
)
KOREAN_SURNAMES = frozenset(_SURNAME_CHARS)
COMPOUND_SURNAMES = frozenset({"남궁", "황보", "제갈", "선우", "독고", "사공", "서문", "동방"})
ORG_ROLE_SUFFIXES = ("팀", "부", "과", "실", "센터", "장", "관")
SPACED_NIM_BAD_SUFFIXES = (*ORG_ROLE_SUFFIXES, "자", "원", "생", "객", "모", "진")
TITLE_ENDINGS = ("교수", "팀장", "대리", "과장", "차장", "부장", "주임", "이사", "사원", "선생")

LABEL_STOPWORDS = frozenset({"미정", "없음", "익명", "해당없음", "공란", "미기재", "비공개", "테스트", "모두", "전원"})
TABLE_HEADERS = frozenset({"이름", "성명", "성함", "작성자", "담당자", "대표자", "발표자"})
_CATEGORY_PRIORITY = {"RRN": 0, "EMAIL": 1, "ACCOUNT": 2, "PHONE": 3, "NAME": 4}
_HSPACE_CHARS, _SEP_CELL_RE = " \t\u00a0\u3000", re.compile(r":?-+:?")
_FENCE_OPEN_RE, _UNESCAPED_PIPE_RE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})"), re.compile(r"(?<!\\)\|")
_CELL_NAMES_RE = re.compile(rf"[가-힣]{{{MIN_NAME_LEN},{MAX_LABEL_TOKEN_LEN}}}(?:{HSPACE}*,{HSPACE}*[가-힣]{{{MIN_NAME_LEN},{MAX_LABEL_TOKEN_LEN}}})*")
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
    r"(?=(?:입니다|이다|에게는|한테는|에게서|한테서|에서는|에서|께서는|께서도|께서|하고|처럼|보다|부터|까지|마저|조차|"
    r"에게|한테|이랑|으로|께도|께|은|는|이|가|을|를|의|과|와|도|만|랑|로|네)?(?![가-힣]))"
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


def _split_table_cells(line: str, line_start: int) -> list[tuple[int, str]]:
    cuts = [-1, *(m.start() for m in _UNESCAPED_PIPE_RE.finditer(line)), len(line)]
    raw = [(cuts[i] + 1, line[cuts[i] + 1 : cuts[i + 1]]) for i in range(len(cuts) - 1)]
    if line.lstrip(_HSPACE_CHARS).startswith("|"):
        raw = raw[1:]
    if raw and not line[raw[-1][0] :].strip(_HSPACE_CHARS) and len(cuts) > 2:
        raw = raw[:-1]
    return [(line_start + cs + len(p) - len(p.lstrip(_HSPACE_CHARS)), p.strip(_HSPACE_CHARS)) for cs, p in raw]


def _detect_markdown_table_names(text: str) -> list[PiiMatch]:
    results, pending_cols, active_cols, pending_len = [], set(), set(), 0
    fence, offset = None, 0
    for raw_line in text.splitlines(keepends=True):
        line, line_start = raw_line.rstrip("\r\n"), offset
        offset += len(raw_line)
        if fence is not None:
            if re.match(rf"^[ \t]{{0,3}}{fence[0]}{{{fence[1]},}}[ \t]*$", line):
                fence = None
            continue
        if fm := _FENCE_OPEN_RE.match(line):
            fence, pending_cols, active_cols = (fm.group(1)[0], len(fm.group(1))), set(), set()
            continue
        if not _UNESCAPED_PIPE_RE.search(line):
            pending_cols, active_cols = set(), set()
            continue
        cells = _split_table_cells(line, line_start)
        is_sep = bool(cells) and all(_SEP_CELL_RE.fullmatch(val) for _, val in cells)
        if pending_cols:
            if is_sep and len(cells) == pending_len:
                active_cols, pending_cols = pending_cols, set()
                continue
            pending_cols = set()
        if active_cols:
            if is_sep:
                continue
            for idx in (i for i in active_cols if i < len(cells) and _CELL_NAMES_RE.fullmatch(cells[i][1])):
                val_start, stripped = cells[idx]
                for sub in TOKEN_RE.finditer(stripped):
                    end, val = _clean_label_token(val_start + sub.end(), sub.group(0))
                    if MIN_NAME_LEN <= len(val) <= MAX_LABEL_NAME_LEN and val not in LABEL_STOPWORDS | HONORIFIC_STOPWORDS | TABLE_HEADERS and not val.endswith(ORG_ROLE_SUFFIXES):
                        results.append(PiiMatch(val_start + sub.start(), end, PiiCategory.NAME, val))
        elif cols := {i for i, (_, val) in enumerate(cells) if val in TABLE_HEADERS}:
            pending_cols, pending_len = cols, len(cells)
    return results


def _deduplicate_spans(text: str, matches: list[PiiMatch]) -> list[PiiMatch]:
    if not matches:
        return []
    ordered = sorted(matches, key=lambda m: (m.start, -(m.end - m.start), _CATEGORY_PRIORITY[m.category]))
    merged = [ordered[0]]
    for m in ordered[1:]:
        prev = merged[-1]
        if m.start < prev.end:
            s, e = prev.start, max(prev.end, m.end)
            cat = prev.category if _CATEGORY_PRIORITY[prev.category] <= _CATEGORY_PRIORITY[m.category] else m.category
            merged[-1] = PiiMatch(s, e, cat, text[s:e])
        else:
            merged.append(m)
    return merged


def _custom_pattern(target: str) -> re.Pattern[str]:
    esc = re.escape(target)
    if re.fullmatch(r"[A-Za-z]+", target):
        return re.compile(rf"(?<![A-Za-z]){esc}(?![A-Za-z])")
    if re.fullmatch(r"[가-힣]+", target):
        return re.compile(rf"(?<![가-힣]){esc}(?=(?:{_HONORIFIC_WORDS}|야|아)?{_POST_PARTICLE[3:-1]})")
    return re.compile(esc)


def _apply_custom_and_whitelist(text: str, pool: list[PiiMatch], config: FilterConfig) -> list[PiiMatch]:
    custom = [PiiMatch(m.start(), m.end(), PiiCategory.NAME, m.group(0)) for t in config.custom_targets if t for m in _custom_pattern(t).finditer(text)]
    combined = [*pool, *custom]
    wl_targets = [w for w in config.whitelist if w]
    if not wl_targets:
        return combined
    wl_set = set(wl_targets)
    wl_spans = [(m.start(), m.end()) for w in wl_targets for m in re.finditer(re.escape(w), text)]
    return [m for m in combined if m.value not in wl_set and not any(ws <= m.start and m.end <= we for ws, we in wl_spans)]


def detect_names(text: str, *, use_ml: bool = False) -> list[PiiMatch]:
    """라벨, 호칭 및 마크다운 표 단서를 바탕으로 텍스트에서 이름을 탐지한다.

    Args:
        text (str): 탐지할 문서 텍스트.
        use_ml (bool): ``True``이면 ``scikit-learn`` 문맥 분류기를 추가로 실행한다.

    Returns:
        list[PiiMatch]: 시작 위치 순으로 정렬·중복 제거된 이름 탐지 목록 (category=``NAME``).

    Raises:
        TypeError: ``text``가 문자열이 아닌 경우.
        ImportError: ``use_ml=True``일 때 ``scikit-learn``이 설치되지 않은 경우.

    Examples:
        >>> detect_names("작성자: 홍길동, 문의: 아미에르 님")
        [PiiMatch(start=5, end=8, category='NAME'), PiiMatch(start=14, end=18, category='NAME')]
    """
    if not isinstance(text, str):
        raise TypeError("text must be a str")
    found = _detect_label_names(text) + _detect_honorific_names(text) + _detect_markdown_table_names(text)
    if use_ml:
        from good_pi_filter.detect_name_ml import detect_ml_names

        found.extend(detect_ml_names(text))
    return _deduplicate_spans(text, found)


def detect_names_and_resolve(
    text: str,
    matches: list[PiiMatch] | None = None,
    config: FilterConfig | None = None,
    *,
    use_ml: bool = False,
) -> list[PiiMatch]:
    """이름 탐지 결과를 기존 탐지 목록과 합치고 사전 필터링 및 중복 구간을 병합한다.

    ``custom_targets``는 단어·조사 경계 기준으로 ``NAME``에 추가되며, 부분 겹침은 합집합 병합 시 정형 유형을 유지한다.

    Args:
        text (str): 검사할 문서 텍스트.
        matches (list[PiiMatch] | None): 정형 탐지기에서 넘어온 1차 탐지 목록.
        config (FilterConfig | None): ``custom_targets``와 ``whitelist`` 설정 객체.
        use_ml (bool): ``True``이면 ``scikit-learn`` 문맥 분류기를 함께 사용한다.

    Returns:
        list[PiiMatch]: 예외 단어가 제외되고 겹치는 구간이 병합된 최종 탐지 목록.

    Raises:
        TypeError: ``text``가 문자열이 아니거나 ``matches``/``config`` 타입이 잘못된 경우.
        ImportError: ``use_ml=True``일 때 ``scikit-learn``이 설치되지 않은 경우.

    Examples:
        >>> cfg = FilterConfig(custom_targets=["아미에르"], whitelist=["홍길동"])
        >>> [m.value for m in detect_names_and_resolve("아미에르가 작성, 작성자: 홍길동", config=cfg)]
        ['아미에르']
    """
    if not isinstance(text, str):
        raise TypeError("text must be a str")
    if config is not None and not isinstance(config, FilterConfig):
        raise TypeError("config must be a FilterConfig or None")
    base = list(matches) if matches is not None else []
    if any(not isinstance(m, PiiMatch) for m in base):
        raise TypeError("matches must contain only PiiMatch instances")
    pool = [*base, *detect_names(text, use_ml=use_ml)]
    if config is not None:
        pool = _apply_custom_and_whitelist(text, pool, config)
    return _deduplicate_spans(text, pool)
