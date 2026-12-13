"""순수 파이썬 이름 문맥 분류기 추론, 파이프라인 연동 및 오탐 방어 테스트."""

import pytest

from good_pi_filter import anonymize_file, detect_names, detect_names_and_resolve
from good_pi_filter.detect_name_ml import _predict_proba, detect_ml_names
from good_pi_filter.models import FilterConfig, PiiCategory


def test_invalid_inputs_and_missing_weights(tmp_path):
    with pytest.raises(TypeError):
        detect_ml_names(123)
    with pytest.raises(TypeError):
        FilterConfig(use_ml="yes")
    with pytest.raises(FileNotFoundError):
        detect_ml_names("민수랑 회의했다", weights_path=tmp_path / "none.json.gz")


def test_pure_python_matches_sklearn_probabilities():
    pytest.importorskip("sklearn")
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression

    train = ["오늘 [CAND]랑 회의했다", "어제 [CAND]가 발표했다", "점심에 [CAND]가 맛있었다"]
    vec = TfidfVectorizer(analyzer="char", ngram_range=(2, 5), sublinear_tf=True)
    clf = LogisticRegression(C=6.0, random_state=42).fit(
        vec.fit_transform(train), [1, 1, 0]
    )
    weights = {
        "ngram_range": [2, 5], "vocab": vec.vocabulary_,
        "idf": list(vec.idf_), "coef": list(clf.coef_[0]),
        "intercept": float(clf.intercept_[0]),
    }
    samples = ["오늘  [CAND]랑\t회의했다", "점심에 [CAND]가 맛있었다"]
    expected = clf.predict_proba(vec.transform(samples))[:, 1]
    assert [_predict_proba(s, weights) for s in samples] == pytest.approx(expected)


def test_ml_detects_unseen_sentences_and_anonymize_file(tmp_path):
    text = "회의 막바지에 김도현이 배포 일정을 다시 확인했다. 오후에 민수랑 회의했다. 지훈이랑 점심을 먹었다."
    assert detect_names(text) == []
    res = detect_names(text, use_ml=True)
    assert [m.value for m in res] == ["김도현", "민수", "지훈"]
    assert all(m.category == PiiCategory.NAME for m in res)
    src = tmp_path / "memo.txt"
    src.write_text(text, encoding="utf-8")
    _, stats = anonymize_file(src, tmp_path / "out.txt", FilterConfig(use_ml=True))
    assert stats["NAME"] == 3


@pytest.mark.parametrize("text", [
    "어제 보고서를 보냈다\n김밥이", "어제 보고서를 보냈다\r\n김밥이",
    "지하철에서 책을 읽다가 내릴 역을 지나쳤습니다.", "점심에 커피를 마시다가 동료에게 연락했다.",
    "이번 업데이트는 사용자의 편의를 위해 여러 화면 구성을 새롭게 개선했습니다.",
    "오랜만에 맑게 갠 가을 하늘 아래서 산책로는 시민들을 위해 쾌적하게 조성되었습니다.",
    "고양이가 먼저 퇴근했다", "강아지가 회의에 늦었다",
    "회사가 신제품을 발표했다", "정부가 대책을 발표했다",
    "학생이 질문을 남겼다", "고객이 문의를 남겼다", "팀원이 보고서를 보냈다",
    "삼성이 신제품을 발표했다", "의사가 진단서를 작성했다", "누나가 먼저 퇴근했다",
])
def test_ml_blocks_animals_orgs_roles_and_respects_whitelist(text):
    assert detect_names(text, use_ml=True) == []
    cfg = FilterConfig(whitelist=["민수"], use_ml=True)
    assert detect_names_and_resolve("민수랑 회의했다.", config=cfg) == []


def test_ml_long_sentence_tail_and_topic_particle():
    prose = (
        "오랜만에 맑게 갠 가을 하늘 아래서 김민준은 바쁜 일상 속에서 잠시 잊고 지냈던 "
        "어린 시절의 추억과 대화를 떠올리며 천천히 공원 산책로를 걸어갔습니다."
    )
    assert [m.value for m in detect_names(prose, use_ml=True)] == ["김민준"]
    mid = "아미에르가 이번 프로젝트 최종 발표를 성공적으로 마쳤다."
    assert [m.value for m in detect_names(mid, use_ml=True)] == ["아미에르"]
    mixed = "이번 기획안은 바쁜 일정 속에서도 a@b.com 확인을 거쳐 어제 정해인이 최종 발표했습니다."
    assert [m.value for m in detect_names(mixed, use_ml=True)] == ["정해인"]
    study = "민준은 오늘도 도서관에서 늦게까지 공부하다가 집으로 돌아갔습니다."
    assert [m.value for m in detect_names(study, use_ml=True)] == ["민준"]
