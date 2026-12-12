"""사전 학습된 가중치 파일을 로드해 자유 텍스트 이름 문맥을 분류하는 모듈."""

from functools import lru_cache
import gzip
import json
from pathlib import Path
import re

from good_pi_filter.detect_name import HONORIFIC_STOPWORDS, LABEL_STOPWORDS, ORG_ROLE_SUFFIXES, TITLE_ENDINGS
from good_pi_filter.models import PiiCategory, PiiMatch

WEIGHTS_PATH = Path(__file__).with_name("name_context_weights.json.gz")
_WINDOW, _THRESHOLD = 18, 0.70
_CAND_RE = re.compile(
    r"(?<![가-힣])([가-힣]{2,6}?)"
    r"(께서는|께서|에게는|한테는|에게서|한테서|에게|한테|께|은|는|이|가|을|를|의|과|와|도|만)(?![가-힣])"
)
_GENERIC_STOPWORDS = frozenset({
    "본인", "자신", "저희", "우리", "누군가", "모두", "전원", "개인", "사람", "직원", "팀원", "동료", "친구", "가족", "누나", "언니", "오빠", "동생", "엄마", "아빠",
    "어머니", "아버지", "남편", "아내", "아들", "할머니", "할아버지", "아저씨", "아가씨", "대표", "위원", "회장", "원장", "국장", "실장", "매니저", "디자이너", "엔지니어",
    "개발자", "실무자", "책임자", "검토자", "질문자", "발언자", "승인자", "의사", "간호사", "약사", "기자", "교사", "판사", "검사", "경찰", "작가", "감독", "배우", "가수",
    "기사", "승객", "주민", "시민", "전문가", "정부", "국회", "법원", "검찰", "삼성", "현대", "엘지", "네이버", "카카오", "구글", "애플", "버스", "열차", "지하철", "택시",
    "오늘", "어제", "내일", "이번", "다음", "회의", "세미나", "발표", "보고서", "문서", "자료", "일정", "업무", "안건", "결과", "계획", "기능", "모듈", "코드", "시스템",
    "서비스", "데이터", "프로젝트", "프로그램", "패키지",
})
_NON_NAME_ENDINGS = (
    *ORG_ROLE_SUFFIXES, *TITLE_ENDINGS, "님", "찌개", "볶음", "덮밥", "국밥", "라면", "식당", "카페",
    "물관", "서관", "학교", "대학", "병원", "은행", "회사", "기업", "전자", "그룹", "재단", "본부", "학회", "협회", "보고서", "기획서", "회의록", "시스템",
)


@lru_cache(maxsize=2)
def _load_model(weights_path: Path = WEIGHTS_PATH):
    try:
        import numpy as np
        from sklearn.feature_extraction.text import CountVectorizer
        from sklearn.linear_model import LogisticRegression
        from sklearn.preprocessing import normalize
    except ImportError as exc:
        raise ImportError("scikit-learn이 필요합니다: pip install 'good_pi_filter[ml]'") from exc
    with gzip.open(weights_path, "rt", encoding="utf-8") as f:
        data = json.load(f)
    vec = CountVectorizer(analyzer="char", ngram_range=tuple(data["ngram_range"]), vocabulary=data["vocab"])
    clf = LogisticRegression()
    clf.classes_, clf.coef_, clf.intercept_ = np.array([0, 1]), np.asarray([data["coef"]], dtype=np.float64), np.asarray([data["intercept"]], dtype=np.float64)
    return vec, np.asarray(data["idf"], dtype=np.float64), clf, np, normalize


def detect_ml_names(text: str, *, weights_path: Path = WEIGHTS_PATH) -> list[PiiMatch]:
    """사전 학습된 scikit-learn 가중치 파일로 자유 텍스트의 이름 후보를 탐지한다.

    후보를 ``[CAND]``로 치환해 주변 조사·서술어 문맥만으로 분류하므로 불용어 외 기업명·직업명·친족어가 인물 동사 주어로 쓰이면 오탐될 수 있고 학습 외 문맥은 놓칠 수 있다.

    Args:
        text (str): 탐지할 문서 텍스트.
        weights_path (Path): 로드할 가중치 파일(``.json.gz``) 경로.

    Returns:
        list[PiiMatch]: 양성 확률 임계값 이상인 이름 탐지 목록 (category=``NAME``).

    Raises:
        TypeError: ``text``가 문자열이 아닌 경우.
        ImportError: ``scikit-learn``이 설치되어 있지 않은 경우.
        FileNotFoundError: ``weights_path``에 가중치 파일이 없는 경우.

    Examples:
        >>> [m.value for m in detect_ml_names("민수가 회의에 늦었다")]
        ['민수']
    """
    if not isinstance(text, str):
        raise TypeError("text must be a str")
    vec, idf, clf, np, normalize = _load_model(Path(weights_path))
    blocked = LABEL_STOPWORDS | HONORIFIC_STOPWORDS | _GENERIC_STOPWORDS
    spans, contexts = [], []
    for m in _CAND_RE.finditer(text):
        cand, particle = m.group(1), m.group(2)
        if cand in blocked or cand.endswith(_NON_NAME_ENDINGS):
            continue
        s, e = m.start(1), m.end(1)
        left = text[max(0, s - _WINDOW) : s].splitlines()[-1] if s > 0 else ""
        right = (text[m.end(2) : min(len(text), m.end(2) + _WINDOW)].splitlines() or [""])[0]
        spans.append((s, e, cand))
        contexts.append(f"{left}[CAND]{particle}{right}")
    if not contexts:
        return []
    mat = vec.transform(contexts).astype(np.float64)
    mat.data = 1.0 + np.log(mat.data)
    probs = clf.predict_proba(normalize(mat.multiply(idf), norm="l2", copy=False))[:, 1]
    return [PiiMatch(s, e, PiiCategory.NAME, cand) for (s, e, cand), p in zip(spans, probs) if p >= _THRESHOLD]
