"""자체 합성 문맥 템플릿(MIT) 기반 가중치 파일을 순수 파이썬으로 로드해 이름을 분류한다."""

from functools import lru_cache
import gzip
import json
import math
from pathlib import Path
import re

from good_pi_filter.detect_name import (
    HONORIFIC_STOPWORDS, LABEL_STOPWORDS, ORG_ROLE_SUFFIXES, TITLE_ENDINGS,
)
from good_pi_filter.models import PiiCategory, PiiMatch

WEIGHTS_PATH = Path(__file__).with_name("name_context_weights.json.gz")
_WINDOW, _HEAD_KEEP, _TAIL_WINDOW, _MAX_CLAUSE = 18, 10, 16, 200
_THRESHOLD = 0.70
_SUBJECT_PARTICLES = frozenset({"은", "는", "이", "가", "께서", "께서는"})
_MULTI_WS_RE = re.compile(r"\s\s+")
_SENT_END_RE = re.compile(r"[\r\n]|[.!?](?=\s|$)")
_CAND_RE = re.compile(
    r"(?<![가-힣])([가-힣]{2,6}?)"
    r"(께서는|께서|에게는|한테는|에게서|한테서|에게|한테|께|이랑|랑|"
    r"은|는|이|가|을|를|의|과|와|도|만)(?![가-힣])"
)
_GENERIC_STOPWORDS = frozenset({
    "본인", "자신", "저희", "우리", "누군가", "모두", "전원", "개인", "사람",
    "직원", "팀원", "동료", "친구", "가족", "누나", "언니", "오빠", "동생",
    "엄마", "아빠", "어머니", "아버지", "남편", "아내", "아들", "할머니",
    "할아버지", "아저씨", "아가씨", "고양이", "강아지", "멍멍이", "반려견",
    "반려묘", "대표", "위원", "회장", "원장", "국장", "실장", "매니저",
    "디자이너", "엔지니어", "개발자", "실무자", "책임자", "검토자", "질문자",
    "발언자", "승인자", "의사", "간호사", "약사", "기자", "교사", "판사",
    "검사", "경찰", "작가", "감독", "배우", "가수", "기사", "승객", "주민",
    "시민", "전문가", "정부", "국회", "법원", "검찰", "삼성", "현대", "엘지",
    "네이버", "카카오", "구글", "애플", "버스", "열차", "지하철", "택시",
    "오늘", "어제", "내일", "이번", "다음", "아침", "점심", "저녁", "회의",
    "세미나", "발표", "보고서", "문서", "자료", "일정", "업무", "안건", "결과",
    "계획", "기능", "모듈", "코드", "시스템", "서비스", "데이터", "프로젝트", "프로그램", "패키지",
})
_NON_NAME_ENDINGS = (
    *ORG_ROLE_SUFFIXES, *TITLE_ENDINGS, "님", "다", "다가", "에서", "으로", "부터", "까지",
    "찌개", "볶음", "덮밥", "국밥", "라면", "식당", "카페", "물관", "서관", "학교",
    "대학", "병원", "은행", "회사", "기업", "전자", "그룹", "재단", "본부", "학회",
    "협회", "보고서", "기획서", "회의록", "시스템",
)


@lru_cache(maxsize=2)
def _load_weights(weights_path: Path = WEIGHTS_PATH) -> dict:
    with gzip.open(weights_path, "rt", encoding="utf-8") as f:
        return json.load(f)


def _predict_proba(ctx: str, weights: dict) -> float:
    text = _MULTI_WS_RE.sub(" ", ctx.lower())
    counts: dict[int, int] = {}
    lo, hi = weights["ngram_range"]
    vocab = weights["vocab"]
    for n in range(lo, hi + 1):
        for i in range(len(text) - n + 1):
            idx = vocab.get(text[i : i + n])
            if idx is not None:
                counts[idx] = counts.get(idx, 0) + 1
    idf = weights["idf"]
    vals = {j: (1.0 + math.log(c)) * idf[j] for j, c in counts.items()}
    norm = math.sqrt(sum(v * v for v in vals.values())) or 1.0
    coef = weights["coef"]
    logit = weights["intercept"] + sum(coef[j] * v / norm for j, v in vals.items())
    return 1.0 / (1.0 + math.exp(-logit))


def detect_ml_names(text: str, *, weights_path: Path = WEIGHTS_PATH) -> list[PiiMatch]:
    """사전 학습된 가중치 파일로 무표지 자유 텍스트의 이름 후보를 탐지한다.

    후보를 ``[CAND]``로 치환해 주변 조사·서술어 문맥(긴 문장은 문장 끝 서술어 포함)으로 분류하며
    표준 라이브러리만 사용한다. 불용어·접미사 외 미등록 기업명·직업명·동물명은 오탐될 수 있다.

    Args:
        text (str): 탐지할 문서 텍스트.
        weights_path (Path): 로드할 가중치 파일(``.json.gz``) 경로.

    Returns:
        list[PiiMatch]: 양성 확률 ``0.70`` 이상인 이름 탐지 목록 (category=``NAME``).

    Raises:
        TypeError: ``text``가 문자열이 아닌 경우.
        FileNotFoundError: ``weights_path``에 가중치 파일이 없는 경우.

    Examples:
        >>> [m.value for m in detect_ml_names("민수랑 회의했다")]
        ['민수']
    """
    if not isinstance(text, str):
        raise TypeError("text must be a str")
    weights = _load_weights(Path(weights_path))
    blocked = LABEL_STOPWORDS | HONORIFIC_STOPWORDS | _GENERIC_STOPWORDS
    results: list[PiiMatch] = []
    for m in _CAND_RE.finditer(text):
        cand, particle = m.group(1), m.group(2)
        if cand in blocked or cand.endswith(_NON_NAME_ENDINGS):
            continue
        s, e = m.start(1), m.end(1)
        left = text[max(0, s - _WINDOW) : s].rsplit("\n", 1)[-1].rsplit("\r", 1)[-1]
        clause = text[m.end(2) : m.end(2) + _MAX_CLAUSE]
        tail_part = _SENT_END_RE.split(clause, maxsplit=1)[0]
        if particle in _SUBJECT_PARTICLES:
            if len(tail_part) > _HEAD_KEEP + _TAIL_WINDOW:
                right = f"{tail_part[:_HEAD_KEEP]} {tail_part[-_TAIL_WINDOW:]}"
            else:
                right = tail_part
        else:
            right = tail_part[:_WINDOW]
        if _predict_proba(f"{left}[CAND]{particle}{right}", weights) >= _THRESHOLD:
            results.append(PiiMatch(s, e, PiiCategory.NAME, cand))
    return results
