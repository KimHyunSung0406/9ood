"""이름 문맥 분류기(scikit-learn)를 학습해 가중치 파일(.json.gz)을 생성한다."""

import gzip
import json
from pathlib import Path

DEFAULT_WEIGHTS_PATH = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "good_pi_filter"
    / "name_context_weights.json.gz"
)

_AGENT_VERBS = (
    "맡았다", "보냈다", "발표했다", "작성했다", "전달했다", "공유했다",
    "논의했다", "구현했다", "개발했다", "검토했다", "수정했다", "리뷰했다",
    "참석했다", "연락했다", "답변했다", "제안했다", "질문했다", "설명했다",
    "말했다", "도와줬다", "출근했다", "퇴근했다", "결석했다", "지각했다",
    "약속에 늦었다", "모임에 늦었다", "수업에 늦었다", "일정에 빠졌다",
    "보고서를 보냈다", "초안을 작성했다", "자료를 정리했다", "코드를 구현했다",
    "문서를 검토했다", "일정을 조율했다", "회의를 진행했다", "문의를 남겼다",
    "메일을 보냈다", "발표를 맡았다", "전화를 받았다",
)
_POS_EXTRA = (
    "자료를 [CAND]에게 전달했다", "일정을 [CAND]한테 공유했다",
    "요청을 [CAND]에게 보냈다", "파일을 [CAND]한테 받았다",
    "결과를 [CAND]께 보고드렸다", "피드백을 [CAND]에게 요청했다",
    "결재를 [CAND]에게 부탁했다", "업무를 [CAND]에게 인계했다",
    "행사에 [CAND]께서 참석하셨다", "[CAND]께서 의견을 주셨다",
    "[CAND]께서 승인하셨다", "안건을 [CAND]과 논의했다",
    "일정을 [CAND]와 조율했다", "검토를 [CAND]과 진행했다",
    "오늘 [CAND]랑 회의했다", "점심을 [CAND]이랑 먹었다",
    "자료를 [CAND]랑 검토했다", "프로젝트를 [CAND]이랑 준비했다",
    "[CAND]랑 점심을 먹었다", "[CAND]이랑 점심을 먹었다",
    "[CAND]랑 상의했다", "[CAND]이랑 상의했다",
    "[CAND]랑 동행했다", "[CAND]이랑 일정을 맞췄다",
    "초안 검토에 [CAND]도 참여했다", "회의에 [CAND]도 참석했다",
    "행사에 [CAND]만 불참했다", "[CAND]의 연락처를 확인했다",
    "[CAND]의 이메일로 발송했다", "발표자로 [CAND]을 추천했다",
    "담당자로 [CAND]를 지정했다", "갑자기 [CAND]가 발표에 늦었다",
)
_INANIMATE_PREDS = (
    "맛있었다", "매웠다", "식었다", "열렸다", "생겼다", "깨졌다",
    "발생했다", "실패했다", "지연됐다", "취소됐다", "연기됐다", "승인됐다",
    "출시됐다", "공개됐다", "삭제됐다", "변경됐다", "중단됐다", "초과됐다",
    "부족하다", "비싸다", "도착했다", "놓여있다", "품절되었다", "매진되었다",
    "인상됐다", "개선됐다", "적용됐다", "시행됐다", "통과됐다",
)
_NEG_EXTRA = (
    "식당에서 [CAND]을 먹었다", "점심으로 [CAND]를 주문했다",
    "오전에 [CAND]을 방문했다", "패키지 [CAND]을 설치했다",
    "라이브러리 [CAND]를 업데이트했다", "문서에서 [CAND]을 삭제했다",
    "가방에서 [CAND]을 꺼냈다", "매장에서 [CAND]를 구매했다",
    "설정에서 [CAND]을 변경했다", "이번 [CAND]은 담당자가 맡았다",
    "새로운 [CAND]은 실무자가 구현했다", "최종 [CAND]는 팀원이 작성했다",
    "회의 [CAND]을 직원에게 전달했다", "작성한 [CAND]를 동료에게 보냈다",
    "발표 [CAND]는 홍길동이 맡았다", "핵심 [CAND]은 정해인이 개발했다",
    "급한 [CAND]을 김민지가 공유했다", "검토할 [CAND]를 박서준과 논의했다",
    "마당에서 [CAND]가 짖었다", "거실에서 [CAND]가 잠들었다",
    "[CAND]의 가격이 비싸다", "[CAND]의 위치가 멀다",
    "[CAND]의 크기가 작다", "[CAND]의 성능이 좋다",
)


def _build_corpus() -> tuple[list[str], list[int]]:
    pos = [
        *(f"오늘 [CAND]가 {v}" for v in _AGENT_VERBS),
        *(f"새로운 안건은 [CAND]이 {v}" for v in _AGENT_VERBS),
        *(f"이번 발표는 [CAND]가 {v}" for v in _AGENT_VERBS[:14]),
        *_POS_EXTRA,
    ]
    neg = [
        *(f"오늘 [CAND]가 {p}" for p in _INANIMATE_PREDS),
        *(f"주말에 [CAND]이 {p}" for p in _INANIMATE_PREDS),
        *(f"새로운 [CAND]은 {p}" for p in _INANIMATE_PREDS[:16]),
        *_NEG_EXTRA,
    ]
    return [*pos, *neg], [1] * len(pos) + [0] * len(neg)


def train_and_save_weights(output_path: Path = DEFAULT_WEIGHTS_PATH) -> Path:
    """이름 문맥 분류기를 학습해 압축 JSON 가중치 파일로 저장한다.

    Args:
        output_path (Path): 가중치 파일(``.json.gz``)을 저장할 경로.

    Returns:
        Path: 저장이 완료된 가중치 파일 경로.

    Raises:
        ImportError: ``scikit-learn``이 설치되어 있지 않은 경우.
        OSError: 출력 경로에 파일을 쓸 수 없는 경우.

    Examples:
        >>> import tempfile
        >>> out = Path(tempfile.mkdtemp()) / "weights.json.gz"
        >>> train_and_save_weights(out).is_file()
        True
    """
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression

    texts, labels = _build_corpus()
    vec = TfidfVectorizer(analyzer="char", ngram_range=(2, 5), sublinear_tf=True)
    features = vec.fit_transform(texts)
    clf = LogisticRegression(C=6.0, random_state=42).fit(features, labels)
    payload = {
        "ngram_range": list(vec.ngram_range),
        "vocab": {k: int(v) for k, v in vec.vocabulary_.items()},
        "idf": [round(float(x), 6) for x in vec.idf_],
        "coef": [round(float(x), 6) for x in clf.coef_[0]],
        "intercept": round(float(clf.intercept_[0]), 6),
    }
    target = Path(output_path)
    with gzip.open(target, "wt", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    return target


if __name__ == "__main__":
    print(f"Saved weights to {train_and_save_weights()}")
